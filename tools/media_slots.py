"""Join a bof3 disc lba-json table to Decomp's manifest and compiled slot order."""

import argparse
import hashlib
import json
import re
import sys
import tomllib
from pathlib import Path, PurePosixPath

# The verified NTSC-U CUE places track 2 INDEX 01 at 00:02:00.
AUDIO_PREGAP_SECTORS = 150


def slot_lbas(source: str) -> list[int]:
    source = re.sub(r"/\*.*?\*/|//[^\n]*", "", source, flags=re.DOTALL)
    table = re.search(r"\bg_EmiSlotLbas\s*\[[^]]*\]\s*=\s*\{([^}]*)\}", source)
    if not table:
        raise ValueError("missing g_EmiSlotLbas initializer")
    return [int(value, 0) for value in table[1].strip().removesuffix(",").split(",")]


def normalized(path: str) -> str:
    name = path.replace("\\", "/").removesuffix(";1")
    if not name.isascii() or any(part in ("", ".", "..") for part in name.split("/")):
        raise ValueError(f"invalid disc path {path!r}")
    return name.upper()


def index_rows(rows, root=None):
    by_lba = {}
    paths = set()
    for row in rows:
        lba = row["lba"]
        if type(lba) is not int or lba < 0:
            raise ValueError(f"invalid LBA {lba!r}")
        if root is None:
            path = normalized(row["path"])
        else:
            source = PurePosixPath(row["source_path"].replace("\\", "/"))
            path = normalized(source.relative_to(root).as_posix())
        if path in paths:
            raise ValueError(f"duplicate path {path}")
        if lba in by_lba:
            raise ValueError(f"duplicate LBA {lba}")
        paths.add(path)
        by_lba[lba] = (path, row)
    return by_lba


def data_track_sectors(tracks):
    if [track["type"] for track in tracks] != ["MODE2/2352", "AUDIO"]:
        raise ValueError("expected a MODE2/2352 track followed by an audio track")
    for track in tracks:
        size = track["size"]
        if type(size) is not int or size <= 0 or size % 2352:
            raise ValueError(f"invalid {track['type']} track size {size!r}")
    if tracks[1]["size"] // 2352 <= AUDIO_PREGAP_SECTORS:
        raise ValueError("audio track has no sectors after its pregap")
    return tracks[0]["size"] // 2352


def catalog(manifest, lbas, entries, extract):
    expected = index_rows(manifest["iso"]["files"])
    actual = index_rows(entries, PurePosixPath(str(extract).replace("\\", "/")))
    if not expected or len(lbas) != len(expected) + 1 or len(set(lbas)) != len(lbas):
        raise ValueError("expected one unique LBA per file and one audio boundary")
    *files, audio = lbas
    data_sectors = data_track_sectors(manifest["disc"]["tracks"])
    expected_audio = data_sectors + AUDIO_PREGAP_SECTORS
    if audio != expected_audio:
        raise ValueError(f"invalid audio boundary {audio}, expected {expected_audio}")
    if audio in actual:
        raise ValueError(f"invalid audio boundary {audio} used as a file LBA")

    slots = []
    for slot, lba in enumerate(files):
        if lba not in expected:
            raise ValueError(f"slot {slot}: no manifest entry for LBA {lba}")
        path, file = expected[lba]
        if lba not in actual:
            raise ValueError(f"slot {slot}: missing {path} at LBA {lba}")
        name, row = actual[lba]
        if name != path:
            raise ValueError(f"slot {slot}: expected {path}, got {name} at LBA {lba}")
        xa = path.endswith(".STR")
        size = file["size"]
        if type(size) is not int or size < 0:
            raise ValueError(f"slot {slot}: invalid size {size!r} for {path}")
        sectors = size // 2336 if xa else (size + 2047) // 2048
        if xa and size % 2336:
            raise ValueError(f"slot {slot}: partial XA sector in {path}")
        if lba >= data_sectors or lba + sectors > data_sectors:
            raise ValueError(f"slot {slot}: {path} extends beyond the data track")
        want = ("XA" if xa else "File", sectors, sectors * 2048 if xa else size)
        got = (row["row_type"], row["length"], row["bytes"])
        if got != want or type(row["length"]) is not int or type(row["bytes"]) is not int:
            raise ValueError(
                f"slot {slot}: {path} expected type, sectors and ISO bytes {want}, got {got}"
            )
        slots.append(
            {
                "slot": slot,
                "path": path,
                "lba": lba,
                "size": size,
                "sha1": file["sha1"],
                "row_type": row["row_type"],
                "length": sectors,
            }
        )
    return {
        "revision_sha1": manifest["disc"]["tracks"][0]["sha1"],
        "audio_lba": audio,
        "slots": slots,
    }


def verify_bin(directory: Path, slots):
    root = directory.resolve(strict=True)
    if not root.is_dir():
        raise ValueError(f"expected a BIN directory: {directory}")
    expected = {s["path"]: s for s in slots if s["path"].startswith("BIN/")}
    if not expected:
        raise ValueError("catalog has no BIN slots")

    found = {}
    for path in root.rglob("*"):
        try:
            name = normalized("BIN/" + path.relative_to(root).as_posix())
        except ValueError:
            continue  # Unrelated names cannot match an ASCII disc path.
        if name not in expected:
            continue
        if name in found:
            raise ValueError(f"duplicate path {name}")
        found[name] = path

    for name, slot in expected.items():
        prefix = f"slot {slot['slot']}:"
        if name not in found:
            raise ValueError(f"{prefix} missing {name}")
        path = found[name].resolve(strict=True)
        if not path.is_relative_to(root):
            raise ValueError(f"{prefix} {name} resolves outside BIN")
        if not path.is_file() or path.stat().st_size != slot["size"]:
            raise ValueError(f"{prefix} {name} has the wrong type or size")
        with path.open("rb") as stream:
            if hashlib.file_digest(stream, "sha1").hexdigest() != slot["sha1"]:
                raise ValueError(f"{prefix} {name} SHA-1 mismatch")


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("table", type=Path, help="JSON emitted by bof3 disc lba-json")
    parser.add_argument("--extract", required=True, help="same extraction prefix as lba-json -x")
    parser.add_argument("--decomp", type=Path, default=Path("decomp"))
    parser.add_argument("--verify-bin", type=Path, metavar="DIR", help="verify extracted BIN files")
    args = parser.parse_args(argv)
    try:
        manifest = tomllib.loads((args.decomp / "config/disc.toml").read_text())
        source = (args.decomp / "src/engine/slus/vab_program_offsets.c").read_text()
        entries = json.loads(args.table.read_text())["entries"]
        result = catalog(manifest, slot_lbas(source), entries, args.extract)
        if args.verify_bin is not None:
            verify_bin(args.verify_bin, result["slots"])
    except (OSError, ValueError, KeyError, TypeError, IndexError, AttributeError) as error:
        print(f"media_slots: {error}", file=sys.stderr)
        return 1
    print(json.dumps(result, indent=2))
    return 0


if __name__ == "__main__":
    sys.exit(main())
