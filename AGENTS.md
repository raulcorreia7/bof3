# Agent guidance

Each member (`decomp/`, `decomp/tools/bof3-tools/`, `player/`, `status/`, `wiki/`) is a submodule with
its own `AGENTS.md`, gate and commits. Work in the member that owns the change; `make init-<name>`
checks it out.

- Preserve unrelated work and the existing pins. CI rejects a pin that is not on its member's `main`.
- A decomp release needs an uncached image check, consistent markers, every `MATCH` of the parent pin
  kept and a disc rebuild that matches every file and both tracks. `tools/verify-release.sh` proves
  it; nothing publishes after a failed gate.
- `tools/consolidate.sh` verifies decomp `main`, publishes its report and opens the pin pull request.
