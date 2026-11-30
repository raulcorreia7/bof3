#!/bin/sh
# verify-pr.sh <number> [worktree]: verify a decomp PR on its exact head merged with main; squash-merge it when all pass.
set -u
# shellcheck source=lib.sh
. "$(dirname "$0")/lib.sh"
n=${1:?usage: verify-pr.sh <number> [worktree]}
enter_worktree "${2:-}"
git fetch -q "$REMOTE" && git fetch -q "$REMOTE" "pull/$n/head:pr-$n" -f || exit 1
head=$(git rev-parse "pr-$n")
git checkout -q --detach "pr-$n"
git merge -q --no-edit "$REMOTE/main" >/dev/null 2>&1
conflicts=$(git diff --name-only --diff-filter=U)
if [ -n "$conflicts" ]; then
	echo "#$n: conflicts with main"
	echo "$conflicts" | head -8
	git merge --abort
	exit 0
fi
verified=0
verify_tree && verified=1
python3 tools/check_markers.py >/dev/null 2>&1
m=$?
python3 tools/check_matches.py "$REMOTE/main" >/dev/null 2>&1
mm=$?
python3 tools/quality.py --diff "$REMOTE/main" >/dev/null 2>&1
q=$?
echo "#$n | $CHECK | markers=$m matches=$mm quality=$q | $GATE | $(scorecard)"
[ "$verified" = 1 ] || exit 0
[ "$(gh pr view "$n" -R "$REPO" --json headRefOid -q .headRefOid)" = "$head" ] || {
	echo "#$n: head moved since verification; not merged"
	exit 0
}
gh pr merge "$n" -R "$REPO" --squash 2>&1 | grep -v -e '^hint' -e '^  -' -e 'gh event' | tail -1
sleep 4
echo "#$n: $(gh pr view "$n" -R "$REPO" --json state -q .state)"
