#!/bin/sh
# Print the host tools each make target needs and which of them are missing.
set -eu
cd "$(dirname "$0")/.."

missing=0

need() { # target tool...
    target=$1
    shift
    for tool in "$@"; do
        if command -v "$tool" >/dev/null 2>&1; then
            printf '  ok       %-12s %s\n' "$tool" "$target"
        else
            printf '  MISSING  %-12s %s\n' "$tool" "$target"
            missing=1
        fi
    done
}

need 'all targets' git make
need 'check, format' dprint
need 'setup, build-game, check-game' cmake ninja
need 'build-tools, check-tools, build-player, check-player' cargo
need 'check-tools, check-player' cargo-deny
need 'check, check-status' node npm

# The game's own host tools (curl, 7z, uv, a C compiler) are listed by decomp.
if [ -f decomp/tools/setup.sh ]; then
    sh decomp/tools/setup.sh --dev --check || missing=1
else
    echo '  decomp is not checked out: run make init-game, then make doctor again.'
fi

if [ "$missing" -eq 1 ]; then
    echo 'Install missing tools from each project README #requirements; cargo install cargo-deny --locked.'
    echo 'Full list: https://github.com/raulcorreia7/bof3-decomp/blob/main/docs/toolchain.md#host-tools'
    exit 1
fi
