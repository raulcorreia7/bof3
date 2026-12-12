"""Compare edition refs against one local base commit without moving branches."""

import argparse
import math
import subprocess
import sys
from dataclasses import dataclass
import time

DEFAULT_REPO = "port"
DEFAULT_REFS = ("origin/bof3-classic", "origin/bof3-enhanced", "origin/bof3-reborn")


@dataclass(frozen=True)
class Comparison:
    ref: str
    tip: str
    missing: int
    unique: int
    files: int
    status: str


@dataclass(frozen=True)
class Snapshot:
    lines: dict[str, str]
    statuses: dict[str, str]
    errors: dict[str, str]


def git(repo, *args, allow_conflict=False):
    result = subprocess.run(
        ["git", *args],
        cwd=repo,
        capture_output=True,
        text=True,
        errors="surrogateescape",
        check=False,
    )
    if result.returncode and not (allow_conflict and result.returncode == 1):
        detail = (
            result.stderr.strip()
            or result.stdout.strip()
            or f"exit {result.returncode}"
        )
        raise RuntimeError(f"git {' '.join(args)}: {detail}")
    return result


def resolve(repo, ref):
    try:
        result = git(
            repo, "rev-parse", "--verify", "--end-of-options", f"{ref}^{{commit}}"
        )
    except RuntimeError as error:
        raise RuntimeError(f"cannot resolve {ref!r} to a commit: {error}") from error
    return result.stdout.strip()


def compare(repo, base, ref):
    tip = resolve(repo, ref)
    merge_base = git(repo, "merge-base", base, tip).stdout.strip()
    counts = git(
        repo, "rev-list", "--left-right", "--count", f"{base}...{tip}"
    ).stdout.split()
    if len(counts) != 2 or not all(value.isdecimal() for value in counts):
        raise RuntimeError(f"could not parse commit counts for {ref}")
    missing, unique = map(int, counts)
    paths = git(repo, "diff", "--name-only", "-z", merge_base, tip, "--").stdout
    files = paths.count("\0")
    merge = git(
        repo,
        "merge-tree",
        "--write-tree",
        "--name-only",
        base,
        tip,
        allow_conflict=True,
    )
    status = (
        "conflict" if merge.returncode == 1 else "needs-sync" if missing else "clean"
    )
    return Comparison(ref, tip, missing, unique, files, status)


def snapshot(repo, base_ref, refs, fetch=False):
    errors = {}
    lines = {}
    statuses = {}
    if fetch:
        try:
            git(repo, "fetch", "--no-tags", "--no-recurse-submodules", "origin")
        except (OSError, RuntimeError) as error:
            return Snapshot({}, {}, {"fetch": str(error)})
    try:
        base = resolve(repo, base_ref)
    except (OSError, RuntimeError) as error:
        return Snapshot({}, {}, {"base": str(error)})

    lines["base"] = f"base {base_ref} {base}"
    for ref in refs:
        try:
            result = compare(repo, base, ref)
        except (OSError, RuntimeError) as error:
            errors[ref] = str(error)
            continue
        lines[ref] = (
            f"{result.ref} tip={result.tip} missing={result.missing} "
            f"unique={result.unique} files={result.files} status={result.status}"
        )
        statuses[ref] = result.status
    return Snapshot(lines, statuses, errors)


def report_code(report):
    if report.errors:
        return 2
    return 1 if any(status != "clean" for status in report.statuses.values()) else 0


def watch_interval(value):
    try:
        seconds = float(value)
    except ValueError as error:
        raise argparse.ArgumentTypeError(
            "watch interval must be a finite number of at least 10 seconds"
        ) from error
    if not math.isfinite(seconds) or seconds < 10:
        raise argparse.ArgumentTypeError(
            "watch interval must be a finite number of at least 10 seconds"
        )
    return seconds


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--repo", default=DEFAULT_REPO, help="local Git repository")
    parser.add_argument("--base", default="origin/main", help="base ref")
    parser.add_argument(
        "--watch",
        type=watch_interval,
        metavar="SECONDS",
        help="repeat and print changes only",
    )
    parser.add_argument(
        "--fetch", action="store_true", help="fetch origin refs before each report"
    )
    parser.add_argument(
        "refs", nargs="*", default=DEFAULT_REFS, help="edition refs to compare"
    )
    args = parser.parse_args(argv)
    if args.watch is None:
        report = snapshot(args.repo, args.base, args.refs, args.fetch)
        if report.errors:
            for key, error in report.errors.items():
                print(f"edition_drift: {key}: {error}", file=sys.stderr)
            return 2
        for line in report.lines.values():
            print(line)
        return report_code(report)

    previous_lines = {}
    previous_errors = {}
    code = 0
    try:
        while True:
            report = snapshot(args.repo, args.base, args.refs, args.fetch)
            for key, line in report.lines.items():
                if previous_lines.get(key) != line:
                    print(line, flush=True)
                previous_lines[key] = line
            for key, error in report.errors.items():
                if previous_errors.get(key) != error:
                    print(f"edition_drift: {key}: {error}", file=sys.stderr, flush=True)
            previous_errors = report.errors
            code = report_code(report)
            time.sleep(args.watch)
    except KeyboardInterrupt:
        return code


if __name__ == "__main__":
    sys.exit(main())
