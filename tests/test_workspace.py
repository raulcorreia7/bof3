"""Tests for tools/workspace.py zero-submodule workspace management."""

import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "tools"))
import workspace


def _git(repo: Path, *args: str) -> str:
    return subprocess.check_output(["git", "-C", str(repo), *args], text=True).strip()


def _make_bare_repo(root: Path, name: str, marker: str) -> Path:
    work = root / f"_src_{name}"
    work.mkdir(parents=True)
    subprocess.run(
        ["git", "init", "-b", "main", str(work)], check=True, capture_output=True
    )
    subprocess.run(["git", "-C", str(work), "config", "user.name", "Test"], check=True)
    subprocess.run(
        ["git", "-C", str(work), "config", "user.email", "t@example.com"], check=True
    )
    (work / marker).write_text("ok\n", encoding="utf-8")
    subprocess.run(["git", "-C", str(work), "add", marker], check=True)
    subprocess.run(
        ["git", "-C", str(work), "commit", "-m", "init"],
        check=True,
        capture_output=True,
    )
    bare = root / f"{name}.git"
    subprocess.run(
        ["git", "clone", "--bare", str(work), str(bare)],
        check=True,
        capture_output=True,
    )
    return bare


class WorkspaceTests(unittest.TestCase):
    def test_resolve_members_handles_aliases_and_deduplication(self):
        resolved = workspace.resolve_members(["game", "decomp", "tools"])
        self.assertEqual([m.name for m in resolved], ["decomp", "tools"])
        with self.assertRaises(ValueError):
            workspace.resolve_members(["unknown"])

    def test_port_cmake_args_and_cargo_target_dir(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            self.assertEqual(workspace.cargo_target_dir(root), root / "build" / "cargo")
            self.assertEqual(workspace.port_cmake_args(root), [])
            native_cmake = root / "decomp" / "cmake" / "native.cmake"
            native_cmake.parent.mkdir(parents=True)
            native_cmake.write_text("# ok\n", encoding="utf-8")
            self.assertEqual(
                workspace.port_cmake_args(root),
                [f"-DBOF3_DECOMP_DIR={(root / 'decomp').resolve()}"],
            )

    def test_init_status_and_sync_with_dirty_guard(self):
        with tempfile.TemporaryDirectory() as tmp:
            tmp_path = Path(tmp)
            ws = tmp_path / "ws"
            ws.mkdir()
            bare = _make_bare_repo(tmp_path, "bof3-wiki", "package.json")
            orig = workspace.MEMBERS
            try:
                workspace.MEMBERS = (
                    workspace.Member("wiki", "wiki", str(bare), "package.json"),
                )
                created = workspace.init_members(ws, ["wiki"])
                self.assertEqual(created, [ws / "wiki"])
                self.assertTrue(workspace.is_checked_out(ws, workspace.MEMBERS[0]))

                rows = workspace.member_status_rows(ws)
                self.assertEqual(len(rows), 1)
                self.assertEqual(rows[0][0], "wiki")
                self.assertEqual(rows[0][2], "main")
                self.assertEqual(rows[0][4], "clean")

                # Second init is a no-op.
                self.assertEqual(workspace.init_members(ws, ["wiki"]), [])

                # Dirty repo is skipped safely on sync instead of clobbering.
                (ws / "wiki" / "package.json").write_text("dirty\n", encoding="utf-8")
                updated, skipped = workspace.sync_members(ws, ["wiki"])
                self.assertEqual(updated, [])
                self.assertEqual(skipped, ["wiki: dirty working tree"])
            finally:
                workspace.MEMBERS = orig


if __name__ == "__main__":
    unittest.main()
