#!/bin/sh
# fix-conflicts.sh <pr> <branch> <rename|theirs> [worktree]: re-merge main into a conflicting own PR, verify, push.
#   rename: conflicted files take main's version, then the PR's own `Renamed: old -> new` lines are reapplied
#   theirs: conflicting hunks take main's side (for comment-only PRs: main's code wins, the trim is lost there)
set -u
# shellcheck source=lib.sh
. "$(dirname "$0")/lib.sh"
n=${1:?usage: fix-conflicts.sh <pr> <branch> <rename|theirs> [worktree]}
branch=${2:?}
mode=${3:?}
enter_worktree "${4:-}"
git fetch -q "$REMOTE"
git checkout -q -B "$branch" "$REMOTE/$branch" || exit 1
if [ "$mode" = theirs ]; then
	git merge --no-edit -X theirs "$REMOTE/main" >/dev/null 2>&1
else
	git log --format=%B "$REMOTE/main..$REMOTE/$branch" | sed -n 's/^Renamed: *\([A-Za-z_0-9]*\) *-> *\([A-Za-z_0-9]*\).*/\1 \2/p' | sort -u >|build/renames.map
	echo "#$n rename pairs: $(wc -l <build/renames.map)"
	git merge --no-edit "$REMOTE/main" >/dev/null 2>&1
	git diff --name-only --diff-filter=U >|build/conf.txt
	echo "#$n conflicted files: $(wc -l <build/conf.txt)"
	while read -r f; do
		[ -n "$f" ] || continue
		if git cat-file -e "$REMOTE/main:$f" 2>/dev/null; then
			git checkout --theirs -- "$f"
		else
			git rm -q -- "$f" 2>/dev/null
			continue
		fi
		python3 "$ROOT/.agents/bin/rename-map.py" build/renames.map "$f" >/dev/null 2>&1
		git add -- "$f"
	done <build/conf.txt
fi
left=$(git diff --name-only --diff-filter=U)
if [ -n "$left" ]; then
	echo "#$n: still conflicted"
	echo "$left" | head -5
	git merge --abort
	exit 0
fi
meson compile -C build/meson format >/dev/null 2>&1
git add -A
git_as commit -q -m "Merge main" 2>/dev/null
echo "#$n diff vs main: $(git diff --stat "$REMOTE/main" | tail -1)"
verify_tree || {
	echo "#$n | $CHECK | $GATE"
	exit 0
}
echo "#$n | $CHECK | $GATE"
git push -q "$REMOTE" "HEAD:$branch" && echo "#$n pushed"
