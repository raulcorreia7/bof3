#!/bin/sh
# verify-push.sh <pr> <branch> [worktree]: verify the worktree's HEAD (uncached build, header probes, report, gate) and push it to the PR branch.
set -u
# shellcheck source=lib.sh
. "$(dirname "$0")/lib.sh"
n=${1:?usage: verify-push.sh <pr> <branch> [worktree]}
branch=${2:?usage: verify-push.sh <pr> <branch> [worktree]}
enter_worktree "${3:-}"
if git grep -qE "^(<<<<<<<|>>>>>>>) " -- src include tools config; then
	echo "conflict markers present"
	exit 1
fi
verified=0
verify_tree && verified=1
report=$(meson compile -C build/meson report 2>&1 | grep -E '^report:' | tail -1)
echo "#$n | $CHECK | $report | $GATE"
[ "$verified" = 1 ] || exit 0
git push -q "$REMOTE" "HEAD:$branch" && echo "#$n pushed"
