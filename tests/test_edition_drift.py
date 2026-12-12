import contextlib
import io
import os
import subprocess
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from tools import edition_drift


class EditionDriftTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.repo = Path(self.temp.name)
        self.git("init", "-b", "main")
        self.git("config", "user.name", "Edition drift test")
        self.git("config", "user.email", "edition-drift@example.invalid")
        (self.repo / "docs").mkdir()
        (self.repo / "shared.txt").write_text("base\n")
        (self.repo / "docs/guide.md").write_text("guide\n")
        self.git("add", ".")
        self.git("commit", "-m", "base")
        self.base_tip = self.git("rev-parse", "HEAD")

        self.git("switch", "-c", "classic")
        filename = (
            os.fsdecode(b"classic-\xff\n.txt") if os.name == "posix" else "classic.txt"
        )
        (self.repo / filename).write_text("classic\n")
        self.git("add", filename)
        self.git("commit", "-m", "classic unique change")
        self.classic_tip = self.git("rev-parse", "HEAD")

        self.git("switch", "-c", "reborn", self.base_tip)
        (self.repo / "shared.txt").write_text("reborn edit\n")
        self.git("add", "shared.txt")
        self.git("commit", "-m", "reborn conflicting change")
        self.reborn_tip = self.git("rev-parse", "HEAD")

        self.git("switch", "main")
        (self.repo / "shared.txt").write_text("main edit\n")
        (self.repo / "main.txt").write_text("main\n")
        self.git("add", "shared.txt", "main.txt")
        self.git("commit", "-m", "advance base")
        self.base = self.git("rev-parse", "HEAD")
        self.git("update-ref", "refs/heads/origin/bof3-classic", self.classic_tip)
        self.git("update-ref", "refs/heads/origin/bof3-enhanced", self.base)
        self.git("update-ref", "refs/heads/origin/bof3-reborn", self.reborn_tip)

    def tearDown(self):
        self.temp.cleanup()

    def git(self, *args):
        result = subprocess.run(
            ["git", *args], cwd=self.repo, capture_output=True, text=True, check=True
        )
        return result.stdout.strip()

    def test_reports_missing_unique_changed_files_and_conflicts(self):
        output = io.StringIO()
        with (
            patch.object(
                edition_drift, "resolve", wraps=edition_drift.resolve
            ) as resolve,
            contextlib.redirect_stdout(output),
        ):
            code = edition_drift.main(["--repo", str(self.repo), "--base", "main"])
        self.assertEqual(
            [call.args[1] for call in resolve.call_args_list],
            ["main", *edition_drift.DEFAULT_REFS],
        )
        lines = output.getvalue().splitlines()
        self.assertEqual(code, 1)
        self.assertIn(f"base main {self.base}", lines[0])
        self.assertIn("missing=1 unique=1 files=1 status=needs-sync", lines[1])
        self.assertIn("missing=0 unique=0 files=0 status=clean", lines[2])
        self.assertIn("missing=1 unique=1 files=1 status=conflict", lines[3])

    def test_clean_comparison_exits_zero_and_unknown_ref_exits_two(self):
        args = ["--repo", str(self.repo), "--base", "main"]
        with contextlib.redirect_stdout(io.StringIO()):
            self.assertEqual(edition_drift.main([*args, "main"]), 0)
        output, error = io.StringIO(), io.StringIO()
        with contextlib.redirect_stdout(output), contextlib.redirect_stderr(error):
            self.assertEqual(edition_drift.main([*args, "missing"]), 2)
        self.assertIn("cannot resolve 'missing' to a commit", error.getvalue())
        self.assertEqual(output.getvalue(), "")

    def test_default_repo_is_port_and_fetch_is_opt_in(self):
        clean = edition_drift.Snapshot({"base": "base main"}, {}, {})
        with patch.object(edition_drift, "snapshot", return_value=clean) as read:
            with contextlib.redirect_stdout(io.StringIO()):
                self.assertEqual(edition_drift.main(["--base", "main", "main"]), 0)
        read.assert_called_once_with("port", "main", ["main"], False)

        with (
            patch.object(edition_drift, "git") as run,
            patch.object(edition_drift, "resolve", return_value="base-oid"),
        ):
            edition_drift.snapshot(self.repo, "main", [], fetch=False)
            run.assert_not_called()
            edition_drift.snapshot(self.repo, "main", [], fetch=True)
        run.assert_called_once_with(
            self.repo, "fetch", "--no-tags", "--no-recurse-submodules", "origin"
        )

    def test_watch_emits_changes_and_errors_once_without_recovery_noise(self):
        first = edition_drift.Snapshot(
            {"base": "base main", "classic": "classic status=clean"},
            {"classic": "clean"},
            {},
        )
        error = edition_drift.Snapshot({}, {}, {"classic": "remote unavailable"})
        changed = edition_drift.Snapshot(
            {"base": "base main", "classic": "classic status=needs-sync"},
            {"classic": "needs-sync"},
            {},
        )
        stdout, stderr = io.StringIO(), io.StringIO()
        with (
            patch.object(
                edition_drift,
                "snapshot",
                side_effect=[first, error, error, first, changed],
            ),
            patch.object(
                edition_drift.time,
                "sleep",
                side_effect=[None, None, None, None, KeyboardInterrupt],
            ),
            contextlib.redirect_stdout(stdout),
            contextlib.redirect_stderr(stderr),
        ):
            code = edition_drift.main(
                ["--repo", str(self.repo), "--base", "main", "classic", "--watch", "10"]
            )
        self.assertEqual(code, 1)
        self.assertEqual(
            stdout.getvalue().splitlines(),
            ["base main", "classic status=clean", "classic status=needs-sync"],
        )
        self.assertEqual(
            stderr.getvalue().splitlines(),
            ["edition_drift: classic: remote unavailable"],
        )

    def test_watch_interval_must_be_finite_and_at_least_ten_seconds(self):
        for value in ("9.99", "nan", "inf", "-inf"):
            with self.subTest(value=value), contextlib.redirect_stderr(io.StringIO()):
                with self.assertRaises(SystemExit) as error:
                    edition_drift.main(["--watch", value])
                self.assertEqual(error.exception.code, 2)


if __name__ == "__main__":
    unittest.main()
