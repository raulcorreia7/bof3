#!/bin/sh
# Stage stable workspace executables after their member build completes.
set -eu
cd "$(dirname "$0")/.."

case "${1:-}" in
    tools)
        [ "$#" -eq 1 ] || exit 2
        mkdir -p bin
        ln -sfn ../build/rust/release/bof3 bin/bof3
        ln -sfn ../build/rust/release/bof3-edit bin/bof3-edit
        ;;
    player)
        [ "$#" -eq 1 ] || exit 2
        mkdir -p bin build
        cp player/data/bof3-names.json build/bof3-names.json
        ln -sfn ../build/audio/release/bof3player bin/bof3player
        ln -sfn ../build/audio/release/bof3player-tui bin/bof3player-tui
        ;;
    *)
        echo 'usage: sh tools/stage.sh tools|player' >&2
        exit 2
        ;;
esac
