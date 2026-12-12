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

    def test_sync_only_pulls_clean_main_tracking_main(self):
        with tempfile.TemporaryDirectory() as tmp:
            tmp_path = Path(tmp)
            ws = tmp_path / "ws"
            ws.mkdir()
            bare = _make_bare_repo(tmp_path, "bof3-wiki", "package.json")
            source = tmp_path / "_src_bof3-wiki"
            _git(source, "switch", "-c", "feature")
            (source / "feature.txt").write_text("feature\n", encoding="utf-8")
            _git(source, "add", "feature.txt")
            _git(source, "commit", "-m", "feature")
            subprocess.run(
                ["git", "-C", str(source), "push", str(bare), "feature"],
                check=True,
                capture_output=True,
            )
            subprocess.run(
                ["git", "-C", str(source), "push", str(bare), "feature:feat/main"],
                check=True,
                capture_output=True,
            )

            for name in ("main", "dirty", "detached", "feature", "target"):
                subprocess.run(
                    ["git", "clone", "--quiet", str(bare), str(ws / name)],
                    check=True,
                    capture_output=True,
                )
            (ws / "dirty" / "package.json").write_text("dirty\n", encoding="utf-8")
            _git(ws / "detached", "checkout", "--detach", "HEAD")
            _git(ws / "feature", "switch", "--track", "origin/feature")
            _git(ws / "target", "fetch", "origin")
            _git(ws / "target", "branch", "--set-upstream-to=origin/feat/main", "main")
            (ws / "alias").symlink_to(ws / "main", target_is_directory=True)

            original = workspace.MEMBERS
            names = (
                "main",
                "dirty",
                "detached",
                "feature",
                "target",
                "missing",
                "alias",
            )
            try:
                workspace.MEMBERS = tuple(
                    workspace.Member(name, name, str(bare), "package.json")
                    for name in names
                )
                calls = []

                def runner(command, **_kwargs):
                    calls.append(command)

                updated, skipped = workspace.sync_members(
                    ws, list(names), runner=runner
                )
                self.assertEqual(updated, ["main"])
                self.assertCountEqual(
                    skipped,
                    [
                        "dirty: dirty working tree",
                        "detached: detached HEAD",
                        "feature: on branch feature",
                        "target: upstream does not target refs/heads/main",
                        "missing: not cloned",
                        "alias: checkout symlink is not the expected repository",
                    ],
                )
                self.assertEqual(
                    calls, [["git", "-C", str(ws / "main"), "pull", "--ff-only"]]
                )
            finally:
                workspace.MEMBERS = original

    def test_sync_allows_only_intended_port_symlink_and_deduplicates(self):
        with tempfile.TemporaryDirectory() as tmp:
            parent = Path(tmp)
            ws = parent / "bof3"
            ws.mkdir()
            bare = _make_bare_repo(parent, "port", "CMakeLists.txt")
            checkout = parent / "bof3-decomp-port"
            subprocess.run(
                ["git", "clone", "--quiet", str(bare), str(checkout)],
                check=True,
                capture_output=True,
            )
            (ws / "port").symlink_to(checkout, target_is_directory=True)

            original = workspace.MEMBERS
            try:
                workspace.MEMBERS = (
                    workspace.Member("port", "port", str(bare), "CMakeLists.txt"),
                    workspace.Member(
                        "sibling", "../bof3-decomp-port", str(bare), "CMakeLists.txt"
                    ),
                )
                calls = []

                def runner(command, **_kwargs):
                    calls.append(command)

                updated, skipped = workspace.sync_members(
                    ws, ["port", "sibling"], runner=runner
                )
                self.assertEqual(updated, ["port"])
                self.assertEqual(skipped, ["sibling: same checkout as port"])
                self.assertEqual(
                    calls, [["git", "-C", str(ws / "port"), "pull", "--ff-only"]]
                )

                other = parent / "unrelated"
                subprocess.run(
                    ["git", "clone", "--quiet", str(bare), str(other)],
                    check=True,
                    capture_output=True,
                )
                (ws / "port").unlink()
                (ws / "port").symlink_to(other, target_is_directory=True)
                calls.clear()
                updated, skipped = workspace.sync_members(ws, ["port"], runner=runner)
                self.assertEqual(updated, [])
                self.assertEqual(
                    skipped,
                    ["port: checkout symlink is not the expected repository"],
                )
                self.assertEqual(calls, [])
            finally:
                workspace.MEMBERS = original

    def test_sync_skips_divergent_main(self):
        with tempfile.TemporaryDirectory() as tmp:
            parent = Path(tmp)
            ws = parent / "ws"
            ws.mkdir()
            bare = _make_bare_repo(parent, "repo", "package.json")
            checkout = ws / "repo"
            subprocess.run(
                ["git", "clone", "--quiet", str(bare), str(checkout)],
                check=True,
                capture_output=True,
            )
            (checkout / "local.txt").write_text("local\n", encoding="utf-8")
            _git(checkout, "add", "local.txt")
            _git(
                checkout,
                "-c",
                "user.name=Test",
                "-c",
                "user.email=t@example.com",
                "commit",
                "-m",
                "local",
            )

            remote_work = parent / "remote-work"
            subprocess.run(
                ["git", "clone", "--quiet", str(bare), str(remote_work)],
                check=True,
                capture_output=True,
            )
            (remote_work / "remote.txt").write_text("remote\n", encoding="utf-8")
            _git(remote_work, "add", "remote.txt")
            _git(
                remote_work,
                "-c",
                "user.name=Test",
                "-c",
                "user.email=t@example.com",
                "commit",
                "-m",
                "remote",
            )
            _git(remote_work, "push", "origin", "main")
            _git(checkout, "fetch", "origin")

            original = workspace.MEMBERS
            try:
                workspace.MEMBERS = (
                    workspace.Member("repo", "repo", str(bare), "package.json"),
                )
                calls = []

                def runner(command, **_kwargs):
                    calls.append(command)

                updated, skipped = workspace.sync_members(ws, ["repo"], runner=runner)
                self.assertEqual(updated, [])
                self.assertEqual(
                    skipped,
                    ["repo: local history is not a fast-forward of upstream"],
                )
                self.assertEqual(calls, [])
            finally:
                workspace.MEMBERS = original


if __name__ == "__main__":
    unittest.main()
