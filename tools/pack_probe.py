"""Build and verify a bounded deterministic PK4 conformance profile."""

from __future__ import annotations

import hashlib
import os
from pathlib import Path
import stat
import sys
import tempfile
import zipfile
from dataclasses import dataclass

TIMESTAMP = (1980, 1, 1, 0, 0, 0)
CHUNK_SIZE = 1024 * 1024
MAX_FILES = 100_000
MAX_FILE_SIZE = 128 * 1024 * 1024
MAX_TOTAL_SIZE = 1024 * 1024 * 1024
MAX_MANIFEST_SIZE = 16 * 1024 * 1024
MAX_PATH_SIZE = 4096
EXECUTABLE_SUFFIXES = {
    ".exe",
    ".dll",
    ".so",
    ".dylib",
    ".bat",
    ".cmd",
    ".com",
    ".scr",
    ".msi",
    ".sh",
}
WINDOWS_NAMES = {
    "con",
    "prn",
    "aux",
    "nul",
    *(f"com{i}" for i in range(1, 10)),
    *(f"lpt{i}" for i in range(1, 10)),
}
INVALID_CHARS = set('\\:*?"<>|')


@dataclass(frozen=True)
class SourceFile:
    path: Path
    name: str
    size: int
    digest: str


def _absolute(path: Path) -> Path:
    return Path(os.path.abspath(path))


def _check_path_components(path: Path) -> None:
    for component in (path, *path.parents):
        if component.is_symlink():
            raise ValueError(f"symlink is forbidden: {component}")


def _validate_name(name: str) -> None:
    if not name or not name.isascii() or name != name.lower():
        raise ValueError(f"path is not lowercase ASCII: {name!r}")
    if len(name) > MAX_PATH_SIZE:
        raise ValueError("path exceeds size limit")
    if any(ord(char) < 32 or ord(char) == 127 for char in name):
        raise ValueError(f"control character in path: {name!r}")
    if name.startswith("/") or any(char in INVALID_CHARS for char in name):
        raise ValueError(f"invalid path: {name!r}")
    parts = name.split("/")
    if any(part in ("", ".", "..") or part.endswith((".", " ")) for part in parts):
        raise ValueError(f"invalid path component: {name!r}")
    if any(part.split(".", 1)[0] in WINDOWS_NAMES for part in parts):
        raise ValueError(f"forbidden path name: {name!r}")
    suffix = Path(name).suffix
    if suffix == ".emi" or suffix in EXECUTABLE_SUFFIXES:
        raise ValueError(f"forbidden file type: {name!r}")


def _open_regular(path: Path):
    if path.is_symlink():
        raise ValueError(f"symlink is forbidden: {path}")
    flags = os.O_RDONLY | getattr(os, "O_BINARY", 0) | getattr(os, "O_NOFOLLOW", 0)
    fd = os.open(path, flags)
    if not stat.S_ISREG(os.fstat(fd).st_mode):
        os.close(fd)
        raise ValueError(f"non-regular file is forbidden: {path}")
    return os.fdopen(fd, "rb")


def _hash_source(path: Path, limit: int) -> tuple[int, str]:
    digest = hashlib.sha256()
    size = 0
    with _open_regular(path) as stream:
        while chunk := stream.read(CHUNK_SIZE):
            size += len(chunk)
            if size > limit:
                raise ValueError(f"file exceeds size limit: {path}")
            digest.update(chunk)
    return size, digest.hexdigest()


def _source_files(source: Path, output: Path) -> list[SourceFile]:
    source, output = _absolute(source), _absolute(output)
    _check_path_components(source)
    _check_path_components(output)
    source = source.resolve(strict=True)
    output = output.resolve()
    if not source.is_dir():
        raise ValueError("input must be a directory")
    if output == source or source in output.parents:
        raise ValueError("output must be outside input directory")
    files = []
    total = 0

    def walk_error(error: OSError) -> None:
        raise error

    for current, dirs, names in os.walk(source, topdown=True, onerror=walk_error):
        current_path = Path(current)
        dirs.sort()
        names.sort()
        for directory in dirs:
            if (current_path / directory).is_symlink():
                raise ValueError(f"symlink is forbidden: {current_path / directory}")
        for filename in names:
            path = current_path / filename
            name = path.relative_to(source).as_posix()
            _validate_name(name)
            if name == "manifest.json":
                raise ValueError("manifest.json is reserved")
            if path.is_symlink():
                raise ValueError(f"symlink is forbidden: {path}")
            info = path.lstat()
            if not stat.S_ISREG(info.st_mode):
                raise ValueError(f"non-regular file is forbidden: {path}")
            if info.st_mode & 0o111:
                raise ValueError(f"executable file is forbidden: {name}")
            if info.st_size > MAX_FILE_SIZE:
                raise ValueError(f"file exceeds size limit: {name}")
            size, digest = _hash_source(path, MAX_FILE_SIZE)
            if size != info.st_size:
                raise ValueError(f"file changed while reading: {name}")
            total += size
            if total > MAX_TOTAL_SIZE:
                raise ValueError("input exceeds total size limit")
            files.append(SourceFile(path, name, size, digest))
            if len(files) > MAX_FILES:
                raise ValueError("input exceeds file count limit")
    return files


def _manifest(files: list[tuple[str, int, str]]) -> bytes:
    output = bytearray(b'{"version":1,"files":[')
    for index, (name, size, digest) in enumerate(files):
        if index:
            output.extend(b",")
        output.extend(
            f'{{"path":"{name}","size":{size},"sha256":"{digest}"}}'.encode("ascii")
        )
        if len(output) > MAX_MANIFEST_SIZE:
            raise ValueError("manifest exceeds size limit")
    output.extend(b"]}")
    if len(output) > MAX_MANIFEST_SIZE:
        raise ValueError("manifest exceeds size limit")
    return bytes(output)


def _zip_info(name: str, size: int = 0) -> zipfile.ZipInfo:
    info = zipfile.ZipInfo(name, TIMESTAMP)
    info.compress_type = zipfile.ZIP_STORED
    info.create_system = 3
    info.external_attr = (stat.S_IFREG | 0o644) << 16
    info.file_size = size
    return info


def build(source: Path, output: Path) -> None:
    output = _absolute(Path(output))
    files = _source_files(Path(source), output)
    manifest = _manifest([(item.name, item.size, item.digest) for item in files])
    temp_name = None
    try:
        with tempfile.NamedTemporaryFile(
            dir=output.parent, prefix=f".{output.name}.", delete=False
        ) as temp:
            temp_name = temp.name
        with zipfile.ZipFile(temp_name, "w", compression=zipfile.ZIP_STORED) as archive:
            archive.writestr(_zip_info("manifest.json", len(manifest)), manifest)
            for item in files:
                digest = hashlib.sha256()
                size = 0
                with (
                    _open_regular(item.path) as source_file,
                    archive.open(_zip_info(item.name, item.size), "w") as entry,
                ):
                    while chunk := source_file.read(CHUNK_SIZE):
                        size += len(chunk)
                        if size > MAX_FILE_SIZE:
                            raise ValueError(f"file exceeds size limit: {item.name}")
                        digest.update(chunk)
                        entry.write(chunk)
                if size != item.size or digest.hexdigest() != item.digest:
                    raise ValueError(f"file changed while writing: {item.name}")
        verify(Path(temp_name))
        os.replace(temp_name, output)
        temp_name = None
    finally:
        if temp_name is not None:
            try:
                os.unlink(temp_name)
            except FileNotFoundError:
                pass


def verify(path: Path) -> None:
    with zipfile.ZipFile(path, "r") as archive:
        infos = archive.infolist()
        names = [info.filename for info in infos]
        if archive.comment:
            raise ValueError("archive comment is forbidden")
        if len(names) != len(set(names)):
            raise ValueError("duplicate archive entry")
        if not infos or names[0] != "manifest.json":
            raise ValueError("manifest.json must be the first entry")
        if len(infos) - 1 > MAX_FILES:
            raise ValueError("archive exceeds file count limit")
        manifest_info = infos[0]
        for info in infos:
            if info.is_dir() or info.compress_type != zipfile.ZIP_STORED:
                raise ValueError(f"unsupported archive entry: {info.filename}")
            if (
                info.date_time != TIMESTAMP
                or info.create_system != 3
                or info.flag_bits != 0
                or info.extra
                or info.comment
                or info.external_attr >> 16 != (stat.S_IFREG | 0o644)
            ):
                raise ValueError(f"noncanonical archive metadata: {info.filename}")
            limit = (
                MAX_MANIFEST_SIZE if info.filename == "manifest.json" else MAX_FILE_SIZE
            )
            if info.file_size > limit:
                raise ValueError(f"entry exceeds size limit: {info.filename}")
        with archive.open(manifest_info) as stream:
            manifest = stream.read(MAX_MANIFEST_SIZE + 1)
        if len(manifest) != manifest_info.file_size:
            raise ValueError("invalid manifest size")

        records = []
        total = 0
        for info in infos[1:]:
            _validate_name(info.filename)
            if info.filename == "manifest.json" or info.is_dir():
                raise ValueError(f"invalid archive path: {info.filename}")
            total += info.file_size
            if total > MAX_TOTAL_SIZE:
                raise ValueError("archive exceeds total size limit")
            digest = hashlib.sha256()
            size = 0
            with archive.open(info) as stream:
                while chunk := stream.read(CHUNK_SIZE):
                    size += len(chunk)
                    if size > MAX_FILE_SIZE:
                        raise ValueError(f"entry exceeds size limit: {info.filename}")
                    digest.update(chunk)
            if size != info.file_size:
                raise ValueError(f"invalid entry size: {info.filename}")
            records.append((info.filename, size, digest.hexdigest()))
        if [item[0] for item in records] != sorted(item[0] for item in records):
            raise ValueError("archive entries are not sorted")
        if _manifest(records) != manifest:
            raise ValueError("manifest does not match canonical payload records")


def main(argv: list[str] | None = None) -> int:
    args = sys.argv[1:] if argv is None else argv
    if len(args) != 2:
        print("usage: pack_probe.py DIR OUT.pk4", file=sys.stderr)
        return 2
    try:
        build(Path(args[0]), Path(args[1]))
    except (OSError, ValueError, zipfile.BadZipFile) as error:
        print(f"pack_probe: {error}", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
