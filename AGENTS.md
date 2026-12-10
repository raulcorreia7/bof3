# Agent guide

Each member (`decomp/`, `port/`, `bof3-tools/`, `player/`, `status/`, `wiki/`) is a standalone
Git repository checked out into this workspace on its own branch (`make init-<name>` or
`python3 tools/workspace.py init`). Work in the repository that owns the change.

- Preserve unrelated work and uncommitted local changes (`make sync` skips dirty checkouts).
- Never publish a decomp release if `tools/verify-release.sh` (`make verify`) fails.
