# bof3

[![CI](https://github.com/raulcorreia7/bof3/actions/workflows/docs.yml/badge.svg?branch=main)](https://github.com/raulcorreia7/bof3/actions/workflows/docs.yml)
[![License: MIT](https://img.shields.io/badge/license-MIT-blue.svg)](LICENSE)

The workspace of the *Breath of Fire III* (US, PlayStation) projects: a matching decompilation, Rust
tools for discs, archives and assets, an audio player, a progress site and a specification wiki. Each
project is its own repository, pinned here as a Git submodule. This repository holds the `make`
entry point and the pins.

**No game data is included.** Dump your own US disc (Redump-verified CUE sheet and BIN tracks). This
is a fan project, not affiliated with or endorsed by Capcom. *Breath of Fire* is Capcom's trademark.

## Requirements

The workspace needs `git` and `make`. `make check` also needs
[dprint](https://github.com/dprint/dprint/releases/latest) and Node.js 24 (`wiki/.node-version`).
On Linux x86-64, `bash tools/install/dprint.sh` installs the pinned dprint into `~/.local/bin`; put
that folder on `PATH`.

`make doctor` lists the host tools each target needs and reports the missing ones. Each project's
`#requirements` section (linked below) is the full list.

## Set up

```sh
git clone https://github.com/raulcorreia7/bof3.git
cd bof3
make help
```

Clone without `--recurse-submodules`: a project's folder is empty until you initialize it.
`make init-<name>` checks out one project at its pinned commit, with `<name>` one of `game`, `tools`,
`player`, `status` or `wiki`. `make init-tools` also initializes `decomp`, because the tools live
inside it. `git submodule update --init -- PATH` does the same for a top-level member but not for
`decomp/tools/bof3-tools`. Every build and check target runs the `init` it needs.

## Choose a goal

Start in the project that owns the goal. Its README holds the requirements, set-up, build and run
steps.

- Decompile a function: [bof3-decomp](https://github.com/raulcorreia7/bof3-decomp), `decomp/`, `make init-game`; needs a disc.
- Extract or view game assets: [bof3-tools](https://github.com/raulcorreia7/bof3-tools), `decomp/tools/bof3-tools/`, `make init-tools`; needs a disc.
- Play the music and sound: [bof3-player](https://github.com/raulcorreia7/bof3-player), `player/`, `make init-player`; needs a disc.
- Read or edit the specs: [bof3-wiki](https://raulcorreia7.github.io/bof3-wiki/), `wiki/`, `make init-wiki`.
- Work on the progress site: [bof3-status](https://github.com/raulcorreia7/bof3-status), `status/`, `make init-status`.

The disc is your own US copy: the Redump CUE sheet and its two BIN tracks. Each project that needs
it says where the files go.

## Build and check

`make help` lists every target. `make build-all` builds the game, tools, players and status site (not the wiki); `make check` checks the shared docs and config and builds the wiki, and pull requests run it. `make check-<project>` checks one project; `make verify` proves the disc rebuild against your dump.

`make build-tools` and the player targets stage native binaries in `bin/`; run those, not `cargo run`. The root `Makefile` forwards to each project's build and owns no build graph. `make clean` keeps the extracted disc, `decomp/.venv`, `build/rust`, `build/audio` and the `bin/` links; `make distclean` removes the caches too, so run `make setup` afterwards.

## Next

- [CONTRIBUTING.md](CONTRIBUTING.md): branch, gate, commit and pull request flow. Also the
  [code of conduct](CODE_OF_CONDUCT.md) and [security policy](SECURITY.md).
- [AGENTS.md](AGENTS.md): the rules a coding agent follows that no check enforces.
- [Project standard](docs/standard.md): the bar every project meets and the writing rules.
- [Wiki](https://raulcorreia7.github.io/bof3-wiki/): game and file-format specifications.

## Where to ask

Ask in [GitHub Discussions](https://github.com/raulcorreia7/bof3/discussions). Report bugs as issues
in the repository that owns the code. Report a security or conduct problem privately
([SECURITY.md](SECURITY.md)).

## License

MIT, except bof3-decomp, which uses CC0 1.0. See [LICENSE](LICENSE) and [NOTICE](NOTICE). Each project
and third-party dependency keeps its own license and notices.
