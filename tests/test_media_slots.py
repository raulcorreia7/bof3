import hashlib
import os
import tempfile
import unittest
from pathlib import Path

from tools.media_slots import catalog, slot_lbas, verify_bin


class MediaSlotsTests(unittest.TestCase):
    def setUp(self):
        self.lbas = slot_lbas("DiscLba g_EmiSlotLbas[N+1] = {0x14, 30, 50, 201, /* track 2 */};")
        self.files = [
            {"path": "SYSTEM.CNF", "lba": 50, "size": 1, "sha1": "c" * 40},
            {"path": "BIN/A.EMI", "lba": 20, "size": 2049, "sha1": "a" * 40},
            {"path": "BIN/B.STR", "lba": 30, "size": 23360, "sha1": "b" * 40},
        ]
        self.manifest = {
            "iso": {"files": self.files},
            "disc": {
                "tracks": [
                    {"type": "MODE2/2352", "size": 51 * 2352, "sha1": "d" * 40},
                    {"type": "AUDIO", "size": 151 * 2352},
                ]
            },
        }
        self.rows = [
            {
                "source_path": "out/bin\\b.str;1",
                "lba": 30,
                "bytes": 20480,
                "length": 10,
                "row_type": "XA",
            },
            {
                "source_path": "out/SYSTEM.CNF",
                "lba": 50,
                "bytes": 1,
                "length": 1,
                "row_type": "File",
            },
            {
                "source_path": "out/BIN/A.EMI",
                "lba": 20,
                "bytes": 2049,
                "length": 2,
                "row_type": "File",
            },
        ]

    def build(self):
        return catalog(self.manifest, self.lbas, self.rows, "out")

    def test_orders_by_slot_and_ignores_unrelated_files(self):
        self.rows.insert(0, {"source_path": "out/unrelated.bin", "lba": 23})
        result = self.build()
        self.assertEqual(result["revision_sha1"], "d" * 40)
        self.assertEqual(result["audio_lba"], 201)
        self.assertEqual(
            [(s["slot"], s["path"]) for s in result["slots"]],
            [(0, "BIN/A.EMI"), (1, "BIN/B.STR"), (2, "SYSTEM.CNF")],
        )
        self.assertEqual(
            result["slots"][1],
            {
                "slot": 1,
                "path": "BIN/B.STR",
                "lba": 30,
                "size": 23360,
                "sha1": "b" * 40,
                "row_type": "XA",
                "length": 10,
            },
        )

    def test_missing_middle_slot_fails_even_with_extra_file(self):
        self.rows[0] = {"source_path": "out/unrelated.bin", "lba": 25}
        with self.assertRaisesRegex(ValueError, "slot 1: missing BIN/B.STR at LBA 30"):
            self.build()

    def test_rejects_normalized_aliases_in_either_source(self):
        for rows, alias in (
            (self.rows, {"source_path": "out/BIN/B.STR", "lba": 45}),
            (self.files, {"path": "bin\\b.str;1", "lba": 45}),
        ):
            with self.subTest(alias=alias):
                rows.append(alias)
                with self.assertRaisesRegex(ValueError, "duplicate path BIN/B.STR"):
                    self.build()
                rows.pop()

    def test_rejects_wrong_path_duplicate_lba_or_audio_as_file(self):
        original = self.rows[0]
        for row, message in (
            ({"source_path": "out/wrong.bin"}, "slot 1: expected"),
            ({"lba": 20}, "duplicate LBA 20"),
            ({"lba": 201}, "invalid audio boundary"),
            ({"length": 9}, "slot 1: BIN/B.STR"),
            ({"bytes": 23360}, "slot 1: BIN/B.STR"),
            ({"row_type": "File"}, "slot 1: BIN/B.STR"),
        ):
            with self.subTest(row=row), self.assertRaisesRegex(ValueError, message):
                self.rows[0] = original | row
                self.build()

    def test_audio_boundary_matches_track_size_and_pregap(self):
        for boundary in (51, 200, 202):
            with (
                self.subTest(boundary=boundary),
                self.assertRaisesRegex(ValueError, "audio boundary"),
            ):
                self.lbas[-1] = boundary
                self.build()

    def test_rejects_malformed_tracks(self):
        tracks = self.manifest["disc"]["tracks"]
        for index, field, value in (
            (0, "size", 51 * 2352 + 1),
            (0, "size", 51.0 * 2352),
            (0, "type", "MODE1/2048"),
            (1, "type", "MODE2/2352"),
            (1, "size", 150 * 2352),
        ):
            with self.subTest(index=index, field=field, value=value):
                original = tracks[index][field]
                tracks[index][field] = value
                with self.assertRaisesRegex(ValueError, "track"):
                    self.build()
                tracks[index][field] = original

    def test_file_cannot_extend_into_audio_pregap(self):
        self.files[0]["size"] = 2049
        self.rows[1].update(bytes=2049, length=2)
        with self.assertRaisesRegex(ValueError, "slot 2: .*data track"):
            self.build()

    def test_rejects_negative_file_size_even_when_rows_agree(self):
        self.files[0]["size"] = -1
        self.rows[1].update(bytes=-1, length=0)
        with self.assertRaisesRegex(ValueError, "slot 2: invalid size"):
            self.build()


class VerifyBinTests(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name) / "BIN"
        (self.root / "etc").mkdir(parents=True)
        self.file = self.root / "etc" / "mix.emi;1"
        self.file.write_bytes(b"abc")
        (self.root / "VOICE.STR").write_bytes(b"xyz")
        files = [("BIN/VOICE.STR", b"xyz"), ("BIN/ETC/MIX.EMI", b"abc"), ("SYSTEM.CNF", b"a")]
        self.slots = [
            {"slot": i, "path": name, "size": len(data), "sha1": hashlib.sha1(data).hexdigest()}
            for i, (name, data) in enumerate(files)
        ]

    def test_only_bin_slots_required(self):
        (self.root / "über.emi").touch()
        (self.root / "extra.bin").touch()
        verify_bin(self.root, self.slots)
        if os.name == "posix":
            self.file.rename(self.root / "Etc\\mix.emi;1")
            verify_bin(self.root, self.slots)

    def test_missing_truncated_or_changed_bytes(self):
        self.file.unlink()
        with self.assertRaisesRegex(ValueError, "slot 1: missing BIN/ETC/MIX.EMI"):
            verify_bin(self.root, self.slots)
        for data, error in ((b"ab", "size"), (b"abd", "SHA-1")):
            with self.subTest(data=data), self.assertRaisesRegex(ValueError, f"slot 1: .*{error}"):
                self.file.write_bytes(data)
                verify_bin(self.root, self.slots)

    def test_even_identical_aliases_are_ambiguous(self):
        self.file.with_name("MIX.EMI").write_bytes(b"abc")
        with self.assertRaisesRegex(ValueError, "duplicate path BIN/ETC/MIX.EMI"):
            verify_bin(self.root, self.slots)

    def test_requires_a_directory_and_bin_slots(self):
        with self.assertRaisesRegex(ValueError, "expected a BIN directory"):
            verify_bin(self.file, self.slots)
        with self.assertRaisesRegex(ValueError, "no BIN slots"):
            verify_bin(self.root, self.slots[-1:])

    def test_symlink_cannot_supply_a_slot_from_outside_bin(self):
        outside = self.file.rename(self.root.parent / "outside")
        self.file.symlink_to(outside)
        with self.assertRaisesRegex(ValueError, "slot 1: .*outside"):
            verify_bin(self.root, self.slots)
        self.file.unlink()
        self.file.parent.rmdir()
        self.file.parent.symlink_to(self.root.parent, target_is_directory=True)
        outside.rename(self.root.parent / "mix.emi;1")
        with self.assertRaisesRegex(ValueError, "slot 1: missing"):
            verify_bin(self.root, self.slots)
