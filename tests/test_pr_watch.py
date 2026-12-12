import contextlib
import io
import json
import subprocess
import unittest
from unittest.mock import patch

from tools import pr_watch


REPO = "raulcorreia7/bof3-decomp"


def pull(**changes):
    value = {
        "number": 7, "title": "sample", "url": "https://example.test/7",
        "isDraft": False, "baseRefOid": "base", "headRefOid": "head",
        "mergeable": "MERGEABLE", "mergeStateStatus": "CLEAN", "reviewDecision": None,
        "commits": {"nodes": [{"commit": {"oid": "head", "statusCheckRollup": {"state": "SUCCESS"}}}]},
    }
    value.update(changes)
    return value


class ClassifyTests(unittest.TestCase):
    def test_ready_with_null_review(self):
        self.assertEqual(pr_watch.classify(pull()), "READY")

    def test_status_precedence_and_action_states(self):
        cases = (
            (pull(isDraft=True, commits={"nodes": [{"commit": {"statusCheckRollup": {"state": "FAILURE"}}}]}), "FAILED"),
            (pull(mergeable="CONFLICTING"), "CONFLICT"),
            (pull(mergeStateStatus="BEHIND"), "BEHIND"),
            (pull(commits={"nodes": [{"commit": {"oid": "head", "statusCheckRollup": {"state": "PENDING"}}}]}), "PENDING"),
            (pull(isDraft=True), "DRAFT"),
        )
        for value, expected in cases:
            with self.subTest(expected=expected):
                self.assertEqual(pr_watch.classify(value), expected)

    def test_missing_or_stale_head_is_unknown(self):
        missing = pull()
        missing.pop("headRefOid")
        stale = pull(commits={"nodes": [{"commit": {"oid": "old", "statusCheckRollup": {"state": "SUCCESS"}}}]})
        for value in (missing, stale):
            with self.subTest(value=value):
                self.assertEqual(pr_watch.classify(value), "UNKNOWN")


class FetchTests(unittest.TestCase):
    @staticmethod
    def page(nodes, has_next, cursor):
        return {"data": {"repository": {"pullRequests": {
            "nodes": nodes, "pageInfo": {"hasNextPage": has_next, "endCursor": cursor},
        }}}}

    def test_paginates(self):
        responses = [self.page([{"number": 1}], True, "cursor"), self.page([{"number": 2}], False, None)]
        with patch.object(pr_watch.subprocess, "run", side_effect=[
            subprocess.CompletedProcess([], 0, json.dumps(response), "") for response in responses
        ]) as run:
            self.assertEqual(pr_watch.fetch(REPO), [{"number": 1}, {"number": 2}])
        self.assertEqual(run.call_count, 2)
        self.assertIn("after=cursor", run.call_args_list[1].args[0])

    def test_graphql_error_raises(self):
        response = subprocess.CompletedProcess([], 0, json.dumps({"errors": [{"message": "denied"}]}), "")
        with patch.object(pr_watch.subprocess, "run", return_value=response):
            with self.assertRaisesRegex(RuntimeError, "denied"):
                pr_watch.fetch(REPO)


class MainTests(unittest.TestCase):
    def test_one_shot_exit_codes(self):
        ready = {f"{REPO}#7": ("ready line", "READY")}
        pending = {f"{REPO}#7": ("pending line", "PENDING")}
        for snapshot, expected in (((ready, {}), 0), ((pending, {}), 1), (({}, {REPO: "error"}), 2)):
            with self.subTest(expected=expected), patch.object(pr_watch, "snapshot", return_value=snapshot):
                with contextlib.redirect_stdout(io.StringIO()), contextlib.redirect_stderr(io.StringIO()):
                    self.assertEqual(pr_watch.main(["--repo", REPO]), expected)

    def test_api_error_does_not_remove_last_seen_pr(self):
        first = ({f"{REPO}#7": ("known PR", "PENDING")}, {})
        failed = ({}, {REPO: f"{REPO} ERROR: unavailable"})
        with patch.object(pr_watch, "snapshot", side_effect=[first, failed]), \
             patch.object(pr_watch.time, "sleep", side_effect=[None, KeyboardInterrupt]):
            output = io.StringIO()
            errors = io.StringIO()
            with contextlib.redirect_stdout(output), contextlib.redirect_stderr(errors):
                self.assertEqual(pr_watch.main(["--repo", REPO, "--watch", "1"]), 2)
        self.assertNotIn("REMOVED", output.getvalue())
        self.assertIn("ERROR", errors.getvalue())


if __name__ == "__main__":
    unittest.main()
