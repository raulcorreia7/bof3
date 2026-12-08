#!/bin/sh
# Verify the current decomp worktree against a previous workspace pin.
set -eu
[ "$#" -eq 1 ] || { echo 'usage: verify-release.sh PREVIOUS_PIN' >&2; exit 2; }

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
run matches python3 tools/checks/matches.py "$1" HEAD
run disc cmake --build build/cmake --target disc
summary 'disc: all [1-9][0-9]* files and both tracks match'
