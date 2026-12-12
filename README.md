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

See the [v9 plan](docs/delivery/plan.md), [phase reviews](docs/delivery/phases.md),
[work index](docs/delivery/backlog.md) and [current verification](docs/delivery/progress.md).

## Where to start

Pick the repository that matches what you want to do.

### Gamers

- Play the native PC ports:
  [bof3-decomp-port](https://github.com/raulcorreia7/bof3-decomp-port) (`port/`, `make init-port`)
  builds `bof3-classic` and `bof3-enhanced`. Use your own US disc. Reborn is in development.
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

Run `make verify PREVIOUS_PIN=<revision>` with the previous accepted Decomp commit or tag.
It must resolve locally to a strict ancestor of Decomp `HEAD`. The gate prints both commit IDs,
checks images without the compiler cache (`BOF3_CC_CACHE=0`), checks markers and retained matches,
then rebuilds and compares the disc.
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

## Check branches and pull requests

Run `python3 tools/pr_watch.py` with an authenticated GitHub CLI to check open Port and Decomp pull requests. Add `--watch 60` to print changes once a minute or repeat `--repo OWNER/NAME` to select repositories. The watcher only reads GitHub. Exit code 0 means every listed head is ready or the queue is empty, 1 means at least one needs attention and 2 means the query failed. Verify the current head and review before merging.

Run `python3 tools/edition_drift.py` for local comparisons against `origin/main`. Add `--fetch --watch 300` to refresh remote tracking refs and report changes. See [branch maintenance](docs/delivery/branches.md) for the local edition names and merge procedure.

## License

MIT, except `bof3-decomp`, which uses CC0 1.0. See [LICENSE](LICENSE) and [NOTICE](NOTICE). Each
member repository and third-party dependency keeps its own license and notices.
