# bof3

[![CI](https://github.com/raulcorreia7/bof3/actions/workflows/docs.yml/badge.svg?branch=main)](https://github.com/raulcorreia7/bof3/actions/workflows/docs.yml)
[![License: MIT](https://img.shields.io/badge/license-MIT-blue.svg)](LICENSE)

Welcome to the *Breath of Fire III* (US, PlayStation, `SLUS-00422`) ecosystem portal and workspace.
This repository ties together the matching C decompilation, the native PC ports, the Rust disc and
asset tools, the audio player, the live progress site, and the game specification wiki. Each project
lives in its own standalone repository with **zero submodule pin churn**; `tools/workspace.py` clones
and syncs sibling checkouts onto `main` on demand and gives every tool one shared `make` entry
point.

**No game data is included.** Bring your own dump of the US PlayStation disc (a Redump-verified CUE
sheet and both BIN tracks). This is a fan project, not affiliated with or endorsed by Capcom.
*Breath of Fire* is a Capcom trademark.

## Ecosystem & Doom-Lineage Tiers

| Tier          | Doom Equivalent         | Repository / Binary                                                                            | Contract                                                                                              |
| ------------- | ----------------------- | ---------------------------------------------------------------------------------------------- | ----------------------------------------------------------------------------------------------------- |
| **Vanilla**   | Original DOS `DOOM.EXE` | [bof3-decomp](https://github.com/raulcorreia7/bof3-decomp) (`TARGET_PSX=1`)                    | Retail PS1 `SLUS-00422` 428/428 byte-matching oracle + portable C library (`native_game`)             |
| **Chocolate** | Chocolate Doom          | `bof3-chocolate` (in [bof3-decomp-port](https://github.com/raulcorreia7/bof3-decomp-port))     | Minimal, hardware-faithful frontend (`320x240`, `128/105` PAR, RGB555, `59.826 Hz`, zero extras)      |
| **Crispy**    | Crispy Doom             | `bof3 --tier crispy` (in [bof3-decomp-port](https://github.com/raulcorreia7/bof3-decomp-port)) | Faithful 1x PS1 visuals/audio + minimal host comfort (overlay, save states, rewind, remapping)        |
| **Enhanced**  | Woof! / DSDA-Doom       | `bof3` (in [bof3-decomp-port](https://github.com/raulcorreia7/bof3-decomp-port))               | Full native port (HD res, shaders, widescreen, 24-bit color, boosters, sim suite; `--vanilla` parity) |
| **Revamp**    | GZDoom / OpenMW         | `bof3-revamp` *(planned modern line)*                                                          | C++23 + SDL3 / `SDL_GPU` + EnTT + Luau + `.b3pak` cooker (drops PS1 2 MiB limits)                     |

```mermaid
flowchart TB
    root["bof3 (portal, shared CI & workspace.py)"]
    decomp["bof3-decomp (Vanilla oracle: 428/428 C89 + native_game)"]
    port["bof3-decomp-port (Chocolate + Crispy + Enhanced PC ports)"]
    tools["bof3-tools (Rust disc, archive & asset CLI)"]
    player["bof3-player (PS1 music & sound player)"]
    status["bof3-status (live progress site)"]
    wiki["bof3-wiki (game & format specs)"]

    root -. "clones & syncs" .-> decomp
    root -. "clones & syncs" .-> port
    root -. "clones & syncs" .-> tools
    root -. "clones & syncs" .-> player
    root -. "clones & syncs" .-> status
    root -. "clones & syncs" .-> wiki
    decomp -. "portable C (TARGET_PSX=0)" .-> port
    decomp -. "progress report" .-> status
```

## Where to start

Pick the repository that matches what you want to do.

### Gamers

- Play the native PC ports:
  [bof3-decomp-port](https://github.com/raulcorreia7/bof3-decomp-port) (`port/`, `make init-port`)
  ships `bof3` (Enhanced + `--tier crispy` + `--vanilla`) and `bof3-chocolate` (faithful PS1
  oracle; needs your own US disc).
- Listen to the soundtrack and sound effects:
  [bof3-player](https://github.com/raulcorreia7/bof3-player) (`player/`, `make init-player`) plays
  PlayStation audio straight from your disc.
- Track decompilation progress: [bof3-status](https://raulcorreia7.github.io/bof3-status/) shows
  live match counts across every binary and overlay.

### Modders

- Extract, inspect, and repack discs, EMI archives, sprites, and models:
  [bof3-tools](https://github.com/raulcorreia7/bof3-tools) (`bof3-tools/`, `make init-tools`).
- Look up file formats, memory layouts, battle formulas, and script opcodes:
  [bof3-wiki](https://raulcorreia7.github.io/bof3-wiki/) (`wiki/`, `make init-wiki`).

### Developers

- Work on the matching decompilation:
  [bof3-decomp](https://github.com/raulcorreia7/bof3-decomp) (`decomp/`, `make init-game`). Builds
  all 428 PS1 code images with CMake and Ninja (`TARGET_PSX=1`) and exposes `native_game` /
  `native_slots` for 64-bit hosts (`TARGET_PSX=0`).
- Maintain the progress site: [bof3-status](https://github.com/raulcorreia7/bof3-status)
  (`status/`, `make init-status`).
- Edit the specification wiki: [bof3-wiki](https://github.com/raulcorreia7/bof3-wiki) (`wiki/`,
  `make init-wiki`).

## Requirements

The workspace needs `git`, `python3` (3.11+), and `make`. Running `make check` also needs
[dprint](https://github.com/dprint/dprint/releases/latest), Node.js 26 (`wiki/.node-version`), and
Chrome or Chromium ([bof3-wiki requirements](https://github.com/raulcorreia7/bof3-wiki#requirements)).
On Linux x86-64, `bash tools/install/dprint.sh` installs the pinned dprint binary into
`~/.local/bin`; add that folder to `PATH`.

Building the decompilation needs CMake 3.24+ and Ninja (`make setup` installs pinned Ninja into
`decomp/.venv`). Run `make doctor` to list any missing host tools. Each member README carries its
full requirements list.

## Set up

```sh
git clone https://github.com/raulcorreia7/bof3.git
cd bof3
make help
```

Each member checkout lives directly on its own `main` branch inside this folder (`decomp/`, `port/`,
`bof3-tools/`, `player/`, `status/`, `wiki/`). Run `make init-<name>` (`game`, `port`, `tools`,
`player`, `status`, `wiki`, or `all`) to clone only what you need, `make status` to inspect branch
and cleanliness, and `make sync` to fast-forward clean checkouts. Every Rust build shares
`build/cargo`, and `make build-port` / `make check-port` automatically wire `-DBOF3_DECOMP_DIR` to
`decomp/` when present.

## From a disc to a matching disc

Put your US disc (the CUE sheet and both BIN tracks) in `decomp/inputs/external/`, then run:

```sh
make setup        # install toolchains, extract disc, configure CMake + Ninja
make build-tools  # build bof3 and bof3-edit into build/cargo and link into bin/
make check-game   # build all 428 code images and verify SHA-1 against retail
make archives     # repack every EMI archive with the built images in place
make disc         # rebuild the disc and verify all 887 files and both tracks
```

`make verify` runs the full release gate in one step: an uncached image check (`BOF3_CC_CACHE=0`),
marker checks, match-regression checks against the previous commit, and the full disc rebuild.
`make verify-disc` checks your disc dump against the manifest first.

## CMake and Ninja directly

The workspace `Makefile` only forwards to each member. Inside `decomp/`, CMake and Ninja drive the
build graph directly without `make`:

```sh
cmake -G Ninja -B decomp/build/cmake -S decomp
cmake --build decomp/build/cmake --target check
cmake --build decomp/build/cmake --target disc
ctest --test-dir decomp/build/cmake --output-on-failure
```

## Workspace commands

Run `make help` for the full target list. Every member shares the same verbs (`help`, `setup`,
`build`, `check`, `test`, `format`, `clean`, `distclean`, `doctor`, where they apply) and works
standalone when cloned by itself.

- `make check` verifies shared Markdown/JSON formatting (`dprint`), workspace Python tests, and the
  wiki.
- `make check-all` checks the workspace and every project (falling back to the disc-free decomp gate
  if no disc is extracted).
- `make format CHECK=1` checks formatting without editing files.
- `make clean` removes build outputs while keeping the extracted disc, `decomp/.venv`, and Rust
  builds.
- `make distclean` also removes CMake build trees, `decomp/.venv`, `node_modules`, and Rust builds,
  while keeping the extracted disc and toolchains. `make setup` restores them.

## Next

- [CONTRIBUTING.md](CONTRIBUTING.md): branch, gate, and pull request flow. Ask questions in
  [GitHub Discussions](https://github.com/raulcorreia7/bof3/discussions) and file bugs in the
  repository that owns the code. See also the [code of conduct](CODE_OF_CONDUCT.md) and
  [security policy](SECURITY.md).
- [AGENTS.md](AGENTS.md): rules for coding agents.
- [Project standard](docs/standard.md): the bar every repository meets and the writing rules.
- [Wiki](https://raulcorreia7.github.io/bof3-wiki/): game and file-format specifications.

## License

MIT, except `bof3-decomp`, which uses CC0 1.0. See [LICENSE](LICENSE) and [NOTICE](NOTICE). Each
member repository and third-party dependency keeps its own license and notices.
