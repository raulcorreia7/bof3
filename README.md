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
[dprint](https://github.com/dprint/dprint/releases/latest), Python 3.11+, Node.js 26
(`wiki/.node-version`), and Chrome or Chromium
([bof3-wiki requirements](https://github.com/raulcorreia7/bof3-wiki#requirements)). On Linux x86-64,
`bash tools/install/dprint.sh` installs the pinned dprint into `~/.local/bin`; put that folder on
`PATH`.

`make doctor` reports the missing host tools. Each project's `#requirements` section is the full list.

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

Start in the project that owns the goal; its README holds the requirements and steps.

- Decompile a function: [bof3-decomp](https://github.com/raulcorreia7/bof3-decomp), `decomp/`, `make init-game`; needs a disc.
- Extract or view game assets: [bof3-tools](https://github.com/raulcorreia7/bof3-tools), `decomp/tools/bof3-tools/`, `make init-tools`; needs a disc.
- Play the music and sound: [bof3-player](https://github.com/raulcorreia7/bof3-player), `player/`, `make init-player`; needs a disc.
- Read or edit the specs: [bof3-wiki](https://raulcorreia7.github.io/bof3-wiki/), `wiki/`, `make init-wiki`.
- Work on the progress site: [bof3-status](https://github.com/raulcorreia7/bof3-status), `status/`, `make init-status`.

## From a disc to a matching disc

Put your US disc (the CUE sheet and both BIN tracks) in `decomp/inputs/external/`, then:

```sh
make setup        # toolchain, disc extraction, Meson
make build-tools  # stage bin/bof3 and bin/bof3-edit for archives and disc
make check-game   # check: 428 images match
make archives     # repack every EMI archive with the built images
make disc         # disc: all 887 files and both tracks match
```

`make verify` runs the same chain with an uncached image check and the release markers.
`make verify-disc` first checks your dump against the manifest.

## Commands

`make help` lists them. Each runs `make -C <member> <verb>`: every project folder has the same verbs
(`help`, `setup`, `build`, `check`, `test`, `format`, `clean`, `distclean`, `doctor`, where they apply) and works
alone when cloned by itself. `format CHECK=1` only verifies. `clean` keeps the extracted disc,
`decomp/.venv` and the Rust builds; `distclean` removes `decomp/.venv`, Meson, `node_modules`, and
Rust builds (keeping the extracted disc and toolchains), and `make setup` restores them.

## Next

- [CONTRIBUTING.md](CONTRIBUTING.md): branch, gate and pull request flow; questions go to
  [GitHub Discussions](https://github.com/raulcorreia7/bof3/discussions), bugs to the repository that owns the code.
  Also the [code of conduct](CODE_OF_CONDUCT.md) and [security policy](SECURITY.md).
- [AGENTS.md](AGENTS.md): rules for coding agents.
- [Project standard](docs/standard.md): the bar every project meets and the writing rules.
- [Wiki](https://raulcorreia7.github.io/bof3-wiki/): game and file-format specifications.

## License

MIT, except bof3-decomp, which uses CC0 1.0. See [LICENSE](LICENSE) and [NOTICE](NOTICE). Each project
and third-party dependency keeps its own license and notices.
