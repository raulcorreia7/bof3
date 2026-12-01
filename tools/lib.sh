# Prelude of the workspace coordinator scripts: `. "$(dirname "$0")/lib.sh"`. Sets ROOT, REPO and REMOTE.
# shellcheck shell=sh
# shellcheck disable=SC2034
ROOT=$(cd "$(dirname "$0")/.." && pwd)
REPO=raulcorreia7/bof3-decomp
REMOTE=public

die() {
	echo "$(basename "$0"): $*" >&2
	exit 1
}

# enter_worktree [dir]: cd into the decomp worktree: the argument, else $VERIFY_WT, else .worktrees/verify.
enter_worktree() {
	cd "${1:-${VERIFY_WT:-$ROOT/.worktrees/verify}}" || die "no worktree"
	[ -d build/meson ] || die "$PWD has no build/meson"
}

git_as() {
	git -c user.name='Raúl Correia' -c user.email=19838093+raulcorreia7@users.noreply.github.com "$@"
}

# verify_tree: header probes, the uncached image check and the gate on the current tree.
# Sets CHECK and GATE to their last lines; returns 0 when both passed.
verify_tree() {
	BOF3_CC_CACHE=0 meson compile -C build/meson check-headers >/dev/null 2>&1 || echo "header probes FAIL"
	BOF3_CC_CACHE=0 meson compile -C build/meson check >|build/pr-check.log 2>&1
	CHECK=$(grep -E '^check:' build/pr-check.log | tail -1)
	meson compile -C build/meson pre-push >|build/gate.log 2>&1
	GATE=$(grep -E '^pre-push' build/gate.log | tail -1)
	grep -E '^FAIL' build/gate.log | cut -c1-170
	case $CHECK in "check: "*" images match") ;; *) return 1 ;; esac
	case $GATE in *"all checks passed"*) ;; *) return 1 ;; esac
}

# scorecard: open drafts and helper lines in the tree.
scorecard() {
	echo "drafts $(git grep -c '^NON_MATCHING ' -- src | awk -F: '{s+=$NF} END{print s+0}') | helper lines $(git grep -c 'FAKE_' -- src include | awk -F: '{s+=$NF} END{print s+0}')"
}
