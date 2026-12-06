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

| Goal                        | Project                                                    | Folder                     | Needs a disc | Initialize         | Start                                                                                                                                  | Status                                                                                                                                                       |
| --------------------------- | ---------------------------------------------------------- | -------------------------- | ------------ | ------------------ | -------------------------------------------------------------------------------------------------------------------------------------- | ------------------------------------------------------------------------------------------------------------------------------------------------------------ |
| Decompile a function        | [bof3-decomp](https://github.com/raulcorreia7/bof3-decomp) | `decomp/`                  | Yes          | `make init-game`   | [Requirements](https://github.com/raulcorreia7/bof3-decomp#requirements), [Set up](https://github.com/raulcorreia7/bof3-decomp#set-up) | [![CI](https://github.com/raulcorreia7/bof3-decomp/actions/workflows/ci.yml/badge.svg?branch=main)](https://github.com/raulcorreia7/bof3-decomp/actions)     |
| Extract or view game assets | [bof3-tools](https://github.com/raulcorreia7/bof3-tools)   | `decomp/tools/bof3-tools/` | Yes          | `make init-tools`  | [Requirements](https://github.com/raulcorreia7/bof3-tools#requirements), [Set up](https://github.com/raulcorreia7/bof3-tools#set-up)   | [![CI](https://github.com/raulcorreia7/bof3-tools/actions/workflows/ci.yml/badge.svg?branch=main)](https://github.com/raulcorreia7/bof3-tools/actions)       |
| Play the music and sound    | [bof3-player](https://github.com/raulcorreia7/bof3-player) | `player/`                  | Yes          | `make init-player` | [Requirements](https://github.com/raulcorreia7/bof3-player#requirements), [Set up](https://github.com/raulcorreia7/bof3-player#set-up) | [![CI](https://github.com/raulcorreia7/bof3-player/actions/workflows/ci.yml/badge.svg?branch=main)](https://github.com/raulcorreia7/bof3-player/actions)     |
| Read or edit the specs      | [bof3-wiki](https://raulcorreia7.github.io/bof3-wiki/)     | `wiki/`                    | No           | `make init-wiki`   | [Requirements](https://github.com/raulcorreia7/bof3-wiki#requirements), [Set up](https://github.com/raulcorreia7/bof3-wiki#set-up)     | [![Pages](https://github.com/raulcorreia7/bof3-wiki/actions/workflows/pages.yml/badge.svg?branch=main)](https://github.com/raulcorreia7/bof3-wiki/actions)   |
| Work on the progress site   | [bof3-status](https://github.com/raulcorreia7/bof3-status) | `status/`                  | No           | `make init-status` | [Requirements](https://github.com/raulcorreia7/bof3-status#requirements), [Set up](https://github.com/raulcorreia7/bof3-status#set-up) | [![CI](https://github.com/raulcorreia7/bof3-status/actions/workflows/deploy.yml/badge.svg?branch=main)](https://github.com/raulcorreia7/bof3-status/actions) |

The disc is your own US copy: the Redump CUE sheet and its two BIN tracks. Each project that needs
it says where the files go.

## From a disc to a matching disc

Put your US disc (the CUE sheet and both BIN tracks) in `decomp/inputs/external/`, then:

```sh
make setup        # toolchain, disc extraction, Meson
make build-tools  # the bof3 command the disc steps use
make check-game   # check: 428 images match
make archives     # repack every EMI archive with the built images
make disc         # disc: all 887 files and both tracks match
```

`make verify` runs the same chain with an uncached image check and the release markers.
`make verify-disc` first checks your dump against the manifest.

## Commands

`make help` lists them. Each runs `make -C <member> <verb>`: every project folder has the same verbs
(`help`, `setup`, `build`, `check`, `test`, `format`, `clean`, `distclean`, `doctor`, where they apply) and works
alone when cloned by itself. `format CHECK=1` only verifies. `clean` keeps the extracted disc, `decomp/.venv`
and the Rust builds; `distclean` removes them and `make setup` restores them.

| Command                 | Does                                                                                   |
| ----------------------- | -------------------------------------------------------------------------------------- |
| `make help`             | List the targets (default).                                                            |
| `make init-game`        | Clone decomp at its pinned commit.                                                     |
| `make init-tools`       | Clone decomp and its nested bof3-tools.                                                |
| `make init-player`      | Clone the player.                                                                      |
| `make init-status`      | Clone the status page.                                                                 |
| `make init-wiki`        | Clone the wiki.                                                                        |
| `make status`           | Show root and nested submodule revisions.                                              |
| `make sync`             | Move all members and nested tools to their pins.                                       |
| `make setup`            | Install the decomp toolchain, extract the disc, configure Meson.                       |
| `make doctor`           | Report the missing host tools.                                                         |
| `make build`            | Build the game, tools, both players and the status page (not the wiki).                |
| `make build-game`       | Build decomp's game images with Meson.                                                 |
| `make build-tools`      | Build bof3 and bof3-edit into build/rust and stage them in bin/.                       |
| `make build-player`     | Build the player CLI and terminal interface.                                           |
| `make build-player-gui` | Build the graphical player.                                                            |
| `make build-status`     | Build the status page.                                                                 |
| `make build-wiki`       | Build the wiki.                                                                        |
| `make test`             | Run the workspace tests (pins, pull-request and release checks).                       |
| `make format`           | Format shared docs and config with dprint; CHECK=1 only verifies.                      |
| `make check`            | The workspace gate: shared docs and config, tests, and the wiki.                       |
| `make check-game`       | Build every game image and compare each with retail (needs the disc).                  |
| `make check-game-free`  | Run the decomp gate that needs no disc.                                                |
| `make check-tools`      | Check bof3-tools.                                                                      |
| `make check-player`     | Check the player.                                                                      |
| `make check-status`     | Check the status page.                                                                 |
| `make check-wiki`       | Check the wiki.                                                                        |
| `make check-all`        | Check the workspace and every project.                                                 |
| `make verify-disc`      | Check your disc dump and its extracted files against the manifest.                     |
| `make archives`         | Repack every EMI archive with the built images in place.                               |
| `make disc`             | Rebuild the disc in decomp/build/disc-rebuild; compare every file and both tracks.     |
| `make verify`           | All of it: uncached image check, markers, kept matches, disc rebuild.                  |
| `make progress`         | Write the progress report, decomp/build/report.json.                                   |
| `make publish`          | Upload the report to the status site and start its deploy.                             |
| `make clean`            | Remove build output of the game, status and wiki; keep the disc, venv and Rust builds. |
| `make distclean`        | Also remove Meson, the venvs, node_modules and the Rust builds.                        |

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
