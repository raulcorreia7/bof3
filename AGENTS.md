# Agent guide

Each member (`decomp/`, `decomp/tools/bof3-tools/`, `port/`, `player/`, `status/`, `wiki/`) is a submodule with its own `AGENTS.md`, gate, and commits. Work in the member that owns the change (`make init-<name>` checks it out).

- Preserve unrelated work and existing submodule pins.
- Never publish a decomp release if `tools/verify-release.sh` (`make verify`) fails.
