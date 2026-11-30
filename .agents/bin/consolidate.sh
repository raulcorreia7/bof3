#!/bin/sh
# consolidate.sh [worktree]: verify decomp main end to end, publish its report, then pin the root repo to it.
# The worktree needs the extracted disc (the same one publish.sh uses); BOF3_CLI overrides the `bof3` command.
set -u
# shellcheck source=lib.sh
. "$(dirname "$0")/lib.sh"
enter_worktree "${1:-${VERIFY_WT:-$ROOT/.worktrees/status-publish}}"
wt=$PWD
echo "open decomp PRs: $(gh pr list -R "$REPO" --json number -q 'length')"
gh pr list -R "$REPO" --json number,headRefName,mergeStateStatus,mergeable -q '.[]|"#\(.number) \(.headRefName) \(.mergeStateStatus) \(.mergeable)"'
git -C "$ROOT" fetch -q origin
pinned=$(git -C "$ROOT" rev-parse origin/main:decomp)
git fetch -q "$REMOTE" && git checkout -q --detach "$REMOTE/main" || exit 1
sha=$(git rev-parse HEAD)
short=$(echo "$sha" | cut -c1-7)
echo "verifying $short"
[ -n "${BOF3_CLI:-}" ] || ! [ -x "$ROOT/build/rust/release/bof3" ] || BOF3_CLI=$ROOT/build/rust/release/bof3
export BOF3_CLI
BOF3_CC_CACHE=0 meson compile -C build/meson check >|build/verify-check.log 2>&1
grep -E '^check:' build/verify-check.log | tail -1
python3 tools/check_markers.py >|build/verify-markers.log 2>&1
echo "markers=$?"
python3 tools/check_matches.py "$pinned" HEAD >|build/verify-matches.log 2>&1
echo "matches=$?"
meson compile -C build/meson disc >|build/verify-disc.log 2>&1
grep 'disc: all' build/verify-disc.log
grep -qE '^check: [0-9]+ images match' build/verify-check.log || exit 0
grep -qE 'disc: all [0-9]+ files and both tracks match' build/verify-disc.log || exit 0
sh "$ROOT/.agents/bin/publish.sh" "$wt" 2>&1 | tail -2
echo "$(scorecard) | c files $(git ls-files 'src/**/*.c' | wc -l)"
python3 tools/quality.py 2>/dev/null | tail -1

tmp=$(mktemp -d)
trap 'git -C "$ROOT" worktree remove --force "$tmp/pin" 2>/dev/null; rm -rf "$tmp"' 0 1 2 15
branch=build/pin-decomp-$short
git -C "$ROOT" worktree add -q -b "$branch" "$tmp/pin" origin/main || exit 0
cd "$tmp/pin" || exit 1
git update-index --cacheinfo "160000,$sha,decomp"
git_as commit -q -m "build: pin decomp to its main ($short)"
git push -q origin HEAD
cat >|"$tmp/pin.md" <<BODY
## What

Pin \`decomp\` to its main ($short).

## Why

The pin follows decomp main after a verified landing.

## Checks

- Uncached build: $(grep -E '^check:' "$wt/build/verify-check.log" | tail -1)
- Disc rebuild: $(grep -E 'disc: all' "$wt/build/verify-disc.log" | tail -1)
BODY
gh pr create --title "build: pin decomp to its main ($short)" --body-file "$tmp/pin.md" 2>&1 | tail -1
gh pr merge --squash --auto --delete-branch 2>&1 | grep -v -e hint -e '^  -' -e 'gh event' | tail -1
