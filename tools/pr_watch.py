"""Read-only monitor for open BOF3 pull requests."""
import argparse
import json
import subprocess
import sys
import time

DEFAULT_REPOS = ("raulcorreia7/bof3-decomp", "raulcorreia7/bof3-decomp-port")
QUERY = """query($owner:String!, $name:String!, $after:String) {
  repository(owner:$owner, name:$name) {
    pullRequests(states:OPEN, first:100, after:$after) {
      nodes { number title url isDraft baseRefOid headRefOid mergeable mergeStateStatus
        reviewDecision commits(last:1) { nodes { commit { oid statusCheckRollup { state } } } } }
      pageInfo { hasNextPage endCursor }
    }
  }
}"""


def classify(pr):
    mergeable = pr.get("mergeable")
    merge_state = pr.get("mergeStateStatus")
    commits = pr.get("commits") or {}
    nodes = commits.get("nodes") or []
    commit = nodes[0].get("commit") if nodes and isinstance(nodes[0], dict) else None
    checks = commit.get("statusCheckRollup") if isinstance(commit, dict) else None
    ci = checks.get("state") if isinstance(checks, dict) else None
    review = pr.get("reviewDecision")
    if mergeable == "CONFLICTING" or merge_state == "DIRTY":
        return "CONFLICT"
    if ci in ("FAILURE", "ERROR"):
        return "FAILED"
    if not pr.get("baseRefOid") or not pr.get("headRefOid") or not isinstance(commit, dict):
        return "UNKNOWN"
    if commit.get("oid") != pr["headRefOid"]:
        return "UNKNOWN"
    if pr.get("isDraft") is True:
        return "DRAFT"
    if merge_state == "BEHIND":
        return "BEHIND"
    if review == "CHANGES_REQUESTED":
        return "REVIEW"
    if ci in ("PENDING", "EXPECTED"):
        return "PENDING"
    if review == "REVIEW_REQUIRED":
        return "REVIEW"
    if merge_state in ("BLOCKED", "UNSTABLE"):
        return "BLOCKED"
    if ci != "SUCCESS" or mergeable != "MERGEABLE" or merge_state not in ("CLEAN", "HAS_HOOKS"):
        return "UNKNOWN"
    if review in ("APPROVED", None):
        return "READY"
    return "UNKNOWN"


def fetch(repo):
    owner, name = repo.split("/", 1)
    cursor = None
    result = []
    while True:
        args = ["gh", "api", "graphql", "-f", "query=" + QUERY,
                "-F", "owner=" + owner, "-F", "name=" + name]
        if cursor:
            args.extend(("-f", "after=" + cursor))
        response = subprocess.run(args, check=True, capture_output=True, text=True, timeout=30)
        data = json.loads(response.stdout)
        if data.get("errors"):
            raise RuntimeError("; ".join(error.get("message", "GraphQL error") for error in data["errors"]))
        connection = (data.get("data") or {}).get("repository", {}).get("pullRequests")
        if not isinstance(connection, dict):
            raise RuntimeError("GitHub returned no pull request data")
        result.extend(connection.get("nodes") or [])
        page = connection.get("pageInfo") or {}
        if not page.get("hasNextPage"):
            return result
        cursor = page.get("endCursor")
        if not cursor:
            raise RuntimeError("GitHub pagination omitted its cursor")


def describe(repo, pr):
    state = classify(pr)
    commits = pr.get("commits") or {}
    nodes = commits.get("nodes") or []
    commit = nodes[0].get("commit") if nodes and isinstance(nodes[0], dict) else None
    checks = commit.get("statusCheckRollup") if isinstance(commit, dict) else None
    ci = checks.get("state", "UNKNOWN") if isinstance(checks, dict) else "UNKNOWN"
    return (f"{repo}#{pr.get('number')} {state} CI={ci} "
            f"base={pr.get('baseRefOid', '?')} head={pr.get('headRefOid', '?')} "
            f"{'draft ' if pr.get('isDraft') else ''}{pr.get('title', '')} {pr.get('url', '')}")


def snapshot(repos):
    items = {}
    errors = {}
    for repo in repos:
        try:
            for pr in fetch(repo):
                key = f"{repo}#{pr['number']}"
                items[key] = (describe(repo, pr), classify(pr))
        except (OSError, ValueError, KeyError, RuntimeError, subprocess.SubprocessError) as error:
            errors[repo] = f"{repo} ERROR: {error}"
    return items, errors


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--repo", action="append", dest="repos", help="repository owner/name; repeatable")
    parser.add_argument("--watch", type=float, metavar="SECONDS", help="poll repeatedly at this interval")
    args = parser.parse_args(argv)
    if args.watch is not None and args.watch < 1:
        parser.error("--watch must be at least one second")
    repos = args.repos or list(DEFAULT_REPOS)
    previous = None
    latest = ({}, {})
    try:
        while True:
            current = snapshot(repos)
            items, errors = current
            if previous:
                old_items, _ = previous
                for key, value in old_items.items():
                    if key.split("#", 1)[0] in errors:
                        items.setdefault(key, value)
            if previous is None:
                for line, _state in items.values():
                    print(line, flush=True)
                for line in errors.values():
                    print(line, file=sys.stderr, flush=True)
            else:
                old_items, old_errors = previous
                for key in old_items.keys() - items.keys():
                    print(f"REMOVED {key}", flush=True)
                for key, line in items.items():
                    if old_items.get(key) != line:
                        print(line[0], flush=True)
                for key in errors.keys() - old_errors.keys():
                    print(errors[key], file=sys.stderr, flush=True)
                for key in old_errors.keys() - errors.keys():
                    print(f"{key} recovered", flush=True)
                for key, line in errors.items():
                    if old_errors.get(key) != line:
                        print(line, file=sys.stderr, flush=True)
            previous = latest = current
            if args.watch is None:
                break
            time.sleep(args.watch)
    except KeyboardInterrupt:
        pass
    items, errors = latest
    if errors:
        return 2
    return 1 if any(state != "READY" for _line, state in items.values()) else 0


if __name__ == "__main__":
    sys.exit(main())
