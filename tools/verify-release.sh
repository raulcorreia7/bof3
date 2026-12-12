#!/bin/sh
# Compare the current Decomp checkout with the previous accepted Decomp revision.
set -eu

invalid() {
    echo "verify-release: $1" >&2
    exit 2
}

if [ "${1-}" = --check-base ]; then
    check_only=yes
    shift
else
    check_only=no
fi
[ "$#" -eq 1 ] && [ -n "$1" ] || invalid 'supply PREVIOUS_PIN=<previous accepted Decomp revision>'
base=$(git rev-parse --verify --quiet --end-of-options "$1^{commit}") || invalid "cannot resolve PREVIOUS_PIN=$1"
head=$(git rev-parse --verify 'HEAD^{commit}') || invalid 'cannot resolve Decomp HEAD'
[ "$base" != "$head" ] || invalid 'PREVIOUS_PIN resolves to Decomp HEAD'
git merge-base --is-ancestor "$base" "$head" || invalid 'PREVIOUS_PIN must be an ancestor of Decomp HEAD'
[ "$check_only" = no ] || exit 0
printf 'verify-release: comparing %s to %s\n' "$base" "$head"

run() {
    log=build/verify-$1.log
    shift
    "$@" >"$log" 2>&1 || { tail -n 20 "$log" >&2; exit 1; }
}

summary() {
    grep -Ex "$1" "$log" || { echo "verify-release: missing retail comparison in $log" >&2; exit 1; }
}

run check env BOF3_CC_CACHE=0 cmake --build build/cmake --target check
summary 'check: [1-9][0-9]* images match'
run markers python3 tools/checks/markers.py
run matches python3 tools/checks/matches.py "$base" "$head"
run disc cmake --build build/cmake --target disc
summary 'disc: all [1-9][0-9]* files and both tracks match'
