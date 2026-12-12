"""Synthetic offline tests for the PK4 conformance probe."""

import json
from pathlib import Path
import stat
import sys
import tempfile
import unittest
from unittest.mock import patch
import warnings
import zipfile

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "tools"))
import pack_probe


class PackProbeTests(unittest.TestCase):
    def test_build_is_stable_across_creation_order_and_has_fixed_profile(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            first, second = root / "first", root / "second"
            (first / "z").mkdir(parents=True)
            (first / "a").mkdir()
            (second / "a").mkdir(parents=True)
            (second / "z").mkdir()
            (first / "z" / "item.dat").write_bytes(b"zeta")
            (first / "a" / "item.dat").write_bytes(b"alpha")
            (second / "a" / "item.dat").write_bytes(b"alpha")
            (second / "z" / "item.dat").write_bytes(b"zeta")
            out1, out2 = root / "one.pk4", root / "two.pk4"

            pack_probe.build(first, out1)
            pack_probe.build(second, out2)

            self.assertEqual(out1.read_bytes(), out2.read_bytes())
            with zipfile.ZipFile(out1) as archive:
                self.assertEqual(
                    archive.namelist(), ["manifest.json", "a/item.dat", "z/item.dat"]
                )
                self.assertEqual(
                    archive.getinfo("a/item.dat").date_time, pack_probe.TIMESTAMP
                )
                self.assertEqual(
                    archive.getinfo("a/item.dat").compress_type, zipfile.ZIP_STORED
                )
                self.assertEqual(
                    archive.getinfo("a/item.dat").external_attr >> 16,
                    stat.S_IFREG | 0o644,
                )
                self.assertEqual(
                    json.loads(archive.read("manifest.json")),
                    {
                        "version": 1,
                        "files": [
                            {
                                "path": "a/item.dat",
                                "size": 5,
                                "sha256": "8ed3f6ad685b959ead7022518e1af76cd816f8e8ec7ccdda1ed4018e8f2223f8",
                            },
                            {
                                "path": "z/item.dat",
                                "size": 4,
                                "sha256": "5cc10d9143b2cff082cf5fb373073b13d02d12c9a4d24a97d822d701404fb421",
                            },
                        ],
                    },
                )
            pack_probe.verify(out1)

    def test_verify_rejects_payload_tampering(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            source = root / "src"
            source.mkdir()
            (source / "asset.bin").write_bytes(b"original")
            output = root / "pack.pk4"
            pack_probe.build(source, output)
            with zipfile.ZipFile(output) as archive:
                manifest = archive.read("manifest.json")
                info = archive.getinfo("asset.bin")
                changed = b"modified"
            tampered = root / "tampered.pk4"
            with zipfile.ZipFile(
                tampered, "w", compression=zipfile.ZIP_STORED
            ) as archive:
                archive.writestr(
                    pack_probe._zip_info("manifest.json", len(manifest)), manifest
                )
                archive.writestr(
                    pack_probe._zip_info("asset.bin", len(changed)), changed
                )
            with self.assertRaisesRegex(ValueError, "manifest does not match"):
                pack_probe.verify(tampered)

            crc_broken = bytearray(output.read_bytes())
            data_offset = (
                info.header_offset + 30 + len(info.filename.encode()) + len(info.extra)
            )
            crc_broken[data_offset] ^= 1
            damaged = root / "crc.pk4"
            damaged.write_bytes(crc_broken)
            with self.assertRaises((ValueError, zipfile.BadZipFile)):
                pack_probe.verify(damaged)

            noncanonical = root / "noncanonical.pk4"
            with zipfile.ZipFile(
                noncanonical, "w", compression=zipfile.ZIP_STORED
            ) as archive:
                bad_manifest = manifest.replace(b'{"version"', b'{ "version"')
                archive.writestr(
                    pack_probe._zip_info("manifest.json", len(bad_manifest)),
                    bad_manifest,
                )
                archive.writestr(pack_probe._zip_info("asset.bin", 8), b"original")
            with self.assertRaisesRegex(ValueError, "manifest does not match"):
                pack_probe.verify(noncanonical)

    def test_rejects_forbidden_sources_and_preserves_previous_output(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            source = root / "src"
            source.mkdir()
            (source / "ok.txt").write_text("ok", encoding="ascii")
            output = root / "existing.pk4"
            output.write_bytes(b"previous-good-output")
            cases = [
                "Upper.txt",
                "bad name.exe",
                "disc.emi",
                "CON.txt",
                "bad\\name.txt",
            ]
            for name in cases:
                with self.subTest(name=name):
                    bad = source / name
                    bad.write_bytes(b"bad")
                    with self.assertRaises(ValueError):
                        pack_probe.build(source, output)
                    self.assertEqual(output.read_bytes(), b"previous-good-output")
                    bad.unlink()
            executable = source / "run.sh"
            executable.write_text("echo nope", encoding="ascii")
            executable.chmod(0o755)
            with self.assertRaisesRegex(ValueError, "forbidden file type|executable"):
                pack_probe.build(source, output)
            self.assertEqual(output.read_bytes(), b"previous-good-output")

            executable.unlink()
            with patch.object(
                pack_probe, "verify", side_effect=ValueError("probe failure")
            ):
                with self.assertRaisesRegex(ValueError, "probe failure"):
                    pack_probe.build(source, output)
            self.assertEqual(output.read_bytes(), b"previous-good-output")

    def test_rejects_symlinks_output_inside_input_and_duplicate_entries(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            source = root / "src"
            source.mkdir()
            (source / "asset.bin").write_bytes(b"x")
            output = root / "pack.pk4"
            pack_probe.build(source, output)
            with self.assertRaisesRegex(ValueError, "outside input"):
                pack_probe.build(source, source / "inside.pk4")
            link = source / "link.bin"
            try:
                link.symlink_to(source / "asset.bin")
            except (OSError, NotImplementedError):
                self.skipTest("symlinks are unavailable")
            with self.assertRaisesRegex(ValueError, "symlink"):
                pack_probe.build(source, output)
            link.unlink()

            duplicate = root / "duplicate.pk4"
            with warnings.catch_warnings():
                warnings.simplefilter("ignore", UserWarning)
                with zipfile.ZipFile(duplicate, "w") as archive:
                    archive.writestr("manifest.json", b"{}")
                    archive.writestr("asset.bin", b"x")
                    archive.writestr("asset.bin", b"x")
            with self.assertRaisesRegex(ValueError, "duplicate archive entry"):
                pack_probe.verify(duplicate)

    def test_rejects_symlink_roots_outputs_and_control_names(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            source = root / "src"
            source.mkdir()
            (source / "asset.bin").write_bytes(b"asset")
            output = root / "old.pk4"
            output.write_bytes(b"preserve")

            linked_root = root / "src-link"
            linked_root.symlink_to(source, target_is_directory=True)
            with self.assertRaisesRegex(ValueError, "symlink"):
                pack_probe.build(linked_root, output)

            target = source / "target.pk4"
            target.write_bytes(b"target")
            linked_output = root / "linked.pk4"
            linked_output.symlink_to(target)
            with self.assertRaisesRegex(ValueError, "symlink"):
                pack_probe.build(source, linked_output)
            self.assertEqual(target.read_bytes(), b"target")

            linked_dir = root / "outside"
            linked_dir.mkdir()
            (source / "linked-dir").symlink_to(linked_dir, target_is_directory=True)
            with self.assertRaisesRegex(ValueError, "symlink"):
                pack_probe.build(source, output)
            (source / "linked-dir").unlink()

            control_name = source / "bad\x01name.bin"
            control_name.write_bytes(b"bad")
            with self.assertRaisesRegex(ValueError, "control character"):
                pack_probe.build(source, output)
            self.assertEqual(output.read_bytes(), b"preserve")

    def test_walk_errors_preserve_existing_output_and_reads_are_chunked(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            source = root / "src"
            source.mkdir()
            (source / "asset.bin").write_bytes(b"x" * (2 * pack_probe.CHUNK_SIZE + 17))
            output = root / "old.pk4"
            output.write_bytes(b"preserve")
            real_walk = pack_probe.os.walk

            def failing_walk(*args, onerror=None, **kwargs):
                assert onerror is not None
                onerror(PermissionError("fixture unreadable directory"))
                yield from real_walk(*args, onerror=onerror, **kwargs)

            with patch.object(pack_probe.os, "walk", side_effect=failing_walk):
                with self.assertRaisesRegex(PermissionError, "unreadable"):
                    pack_probe.build(source, output)
            self.assertEqual(output.read_bytes(), b"preserve")

            with patch.object(
                Path, "read_bytes", side_effect=AssertionError("unbounded read")
            ):
                pack_probe.build(source, output)
                pack_probe.verify(output)


if __name__ == "__main__":
    unittest.main()
