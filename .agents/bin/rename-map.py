#!/usr/bin/env python3
"""rename-map.py MAP [FILE...]: whole-word rename from a map of `OLD NEW` lines, run at a decomp checkout's root.

Without FILE: symbol rows go through tools/symbol.py rename, files named for an old name move, then every
tracked and untracked text file is rewritten. With FILE (after a merge conflict: take main's file, run this
on it): only those files. Idempotent. Skips config/attempts*, symlinks and third_party.
"""
import glob
import os
import re
import subprocess
import sys
import tomllib


def git_files(*args):
    return [f for f in subprocess.check_output(["git", *args, "-z"], text=True).split("\0") if f]


def skipped(path):
    return path.startswith(("config/attempts", "third_party/")) or "/config/attempts" in path


def main(mapfile, files):
    with open(mapfile, encoding="utf-8") as lines:
        pairs = [line.split() for line in lines if line.strip() and not line.startswith("#")]
    new_of = dict(pairs)
    word = "|".join(sorted(map(re.escape, new_of), key=len, reverse=True))
    pattern = re.compile(rf"(?<![A-Za-z0-9_])({word})(?![A-Za-z0-9_])")
    if not files:
        rows = set()
        for path in glob.glob("config/symbols/*.toml"):
            with open(path, "rb") as toml:
                for table in tomllib.load(toml).values():
                    rows |= set(table)
        for old, new in pairs:
            if old in rows:
                run = subprocess.run(["python3", "tools/symbol.py", "rename", old, new], capture_output=True, text=True)
                if run.returncode:
                    print(f"symbol.py rename {old} {new} failed, text rename instead: {run.stderr.strip()}")
        for path in git_files("ls-files"):
            base, _, ext = os.path.basename(path).partition(".")
            if base in new_of and not skipped(path):
                subprocess.check_call(["git", "mv", path, os.path.join(os.path.dirname(path), new_of[base] + ("." + ext if ext else ""))])
        files = git_files("ls-files", "--cached", "--others", "--exclude-standard")
    changed = 0
    for path in files:
        if skipped(path) or path == mapfile or os.path.islink(path) or not os.path.isfile(path):
            continue
        try:
            with open(path, encoding="utf-8") as src:
                text = src.read()
        except (UnicodeDecodeError, OSError):
            continue
        new = pattern.sub(lambda m: new_of[m.group(1)], text)
        if new != text:
            with open(path, "w", encoding="utf-8") as out:
                out.write(new)
            changed += 1
    print(f"{changed} files changed")


if __name__ == "__main__":
    if len(sys.argv) < 2:
        raise SystemExit(__doc__)
    main(sys.argv[1], sys.argv[2:])
