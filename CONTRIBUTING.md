# Contributing

All contributions follow the [code of conduct](CODE_OF_CONDUCT.md). Ask questions in
[GitHub Discussions](https://github.com/raulcorreia7/bof3/discussions). Report a security problem
privately ([SECURITY.md](SECURITY.md)).

## Choose the repository

Each project owns its source, docs and checks; this workspace owns the `make` entry points,
workspace sync scripts and shared GitHub Actions workflows. The README
[goal router](README.md#where-to-start) names the project for a change; its `CONTRIBUTING.md` says
how to contribute.

## Make a change

1. Clone the project (`make init-game`, `make init-port`, `make init-player` and so on).
2. Create a branch in that project:

   ```sh
   git -C decomp switch -c my-change
   ```

3. Keep the change focused.
4. Run the gate before you push.
5. Open the pull request against that project's `main`. A squash merge lands its title and body, so
   CI ([`tools/check_pr.py`](tools/check_pr.py)) holds them to `type(scope): subject` and the template.

## Gate

A workspace change runs `make check`; a member change runs that member's gate, listed in that
project's CONTRIBUTING.md (see the [goal router](README.md#where-to-start)). `make format` formats
the shared Markdown, JSON and TOML; `make format CHECK=1` verifies it. Both use the pinned dprint
that `tools/install/dprint.sh` installs.

## What never lands

Disc tracks, extracted game data, compiled game images, PsyQ objects, build output and local work
stay outside Git. Commit source and synthetic fixtures only. Change generated files through their
generator. Do not submit code you did not write or cannot license.

## Syncing checkouts

Each member repository stays on its own `main` branch with zero submodule pins. `make status` shows
every checkout's branch, commit and cleanliness; `make sync` fast-forwards clean checkouts.

## License

A contribution is under the license of the repository you change (see the README).

In agent files, "maintainer" is the repository owner, who reviews and merges pull requests.
