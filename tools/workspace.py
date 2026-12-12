"""Manage standalone member checkouts in a zero-submodule bof3 workspace."""

from __future__ import annotations

import argparse
import os
import subprocess
import sys
from dataclasses import dataclass
from pathlib import Path
from urllib.parse import urlsplit


@dataclass(frozen=True)
class Member:
    name: str
    dir_name: str
    url: str
    marker: str
    submodules: bool = False


MEMBERS: tuple[Member, ...] = (
    Member(
        name="decomp",
        dir_name="decomp",
        url="https://github.com/raulcorreia7/bof3-decomp.git",
        marker="CMakeLists.txt",
        submodules=True,
    ),
    Member(
        name="port",
        dir_name="port",
        url="https://github.com/raulcorreia7/bof3-decomp-port.git",
        marker="CMakeLists.txt",
        submodules=True,
    ),
    Member(
        name="tools",
        dir_name="bof3-tools",
        url="https://github.com/raulcorreia7/bof3-tools.git",
        marker="Cargo.toml",
    ),
    Member(
        name="player",
        dir_name="player",
        url="https://github.com/raulcorreia7/bof3-player.git",
        marker="Cargo.toml",
    ),
    Member(
        name="status",
        dir_name="status",
        url="https://github.com/raulcorreia7/bof3-status.git",
        marker="package.json",
    ),
    Member(
        name="wiki",
        dir_name="wiki",
        url="https://github.com/raulcorreia7/bof3-wiki.git",
        marker="package.json",
    ),
)

ALIASES: dict[str, str] = {"game": "decomp"}


def resolve_members(names: list[str]) -> list[Member]:
    by_name = {m.name: m for m in MEMBERS}
    if not names or "all" in names:
        return list(MEMBERS)
    resolved: list[Member] = []
    seen: set[str] = set()
    for raw in names:
        canonical = ALIASES.get(raw, raw)
        member = by_name.get(canonical)
        if member is None:
            valid = ", ".join([*(m.name for m in MEMBERS), *ALIASES, "all"])
            raise ValueError(
                f"unknown workspace member {raw!r} (expected one of: {valid})"
            )
        if member.name not in seen:
            seen.add(member.name)
            resolved.append(member)
    return resolved


def member_path(root: Path, member: Member) -> Path:
    return root / member.dir_name


def is_checked_out(root: Path, member: Member) -> bool:
    path = member_path(root, member)
    return (path / ".git").exists() and (path / member.marker).is_file()


def cargo_target_dir(root: Path) -> Path:
    return root / "build" / "cargo"


def port_cmake_args(root: Path) -> list[str]:
    decomp = root / "decomp"
    if (decomp / "cmake" / "native.cmake").is_file():
        return [f"-DBOF3_DECOMP_DIR={decomp.resolve()}"]
    return []


def _git_out(repo: Path, *args: str) -> str:
    return subprocess.check_output(["git", "-C", str(repo), *args], text=True).strip()


def _main_upstream_remote(repo: Path) -> str | None:
    remote = _git_out(repo, "config", "--get", "branch.main.remote")
    merge_refs = _git_out(repo, "config", "--get-all", "branch.main.merge").splitlines()
    upstream = _git_out(repo, "rev-parse", "--symbolic-full-name", "@{upstream}")
    if merge_refs != ["refs/heads/main"] or upstream != f"refs/remotes/{remote}/main":
        return None
    return remote


def _remote_identity(url: str) -> tuple[str, str]:
    if url.startswith("git@") and ":" in url:
        host, path = url.split("@", 1)[1].split(":", 1)
    elif "://" in url:
        parsed = urlsplit(url)
        if parsed.scheme == "file":
            return ("path", str(Path(parsed.path).resolve()))
        host, path = parsed.hostname or "", parsed.path
    else:
        return ("path", str(Path(url).expanduser().resolve()))
    return (host.lower(), path.removesuffix(".git").rstrip("/").lower())


def _allowed_symlink(root: Path, member: Member, dest: Path, remote: str) -> bool:
    if member.name != "port":
        return False
    expected = (root.resolve().parent / "bof3-decomp-port").resolve()
    if dest.resolve() != expected:
        return False
    try:
        remote_url = _git_out(dest, "remote", "get-url", remote)
    except subprocess.CalledProcessError:
        return False
    return _remote_identity(remote_url) == _remote_identity(member.url)


def init_members(
    root: Path,
    names: list[str],
    *,
    recursive: bool = False,
    runner=subprocess.run,
) -> list[Path]:
    created: list[Path] = []
    for member in resolve_members(names):
        dest = member_path(root, member)
        if is_checked_out(root, member):
            continue
        if dest.exists() and any(dest.iterdir()):
            raise RuntimeError(f"{dest} exists and is not a {member.name} checkout")
        cmd = ["git", "clone"]
        if recursive or member.submodules:
            cmd.append("--recurse-submodules")
        cmd.extend([member.url, str(dest)])
        runner(cmd, check=True)
        created.append(dest)
    return created


def sync_members(
    root: Path,
    names: list[str],
    *,
    runner=subprocess.run,
) -> tuple[list[str], list[str]]:
    updated: list[str] = []
    skipped: list[str] = []
    synced_paths: dict[Path, str] = {}
    for member in resolve_members(names):
        dest = member_path(root, member)
        if not is_checked_out(root, member):
            skipped.append(f"{member.name}: not cloned")
            continue
        dirty = _git_out(dest, "status", "--porcelain")
        if dirty:
            skipped.append(f"{member.name}: dirty working tree")
            continue
        branch = _git_out(dest, "rev-parse", "--abbrev-ref", "HEAD")
        if branch == "HEAD":
            skipped.append(f"{member.name}: detached HEAD")
            continue
        if branch != "main":
            skipped.append(f"{member.name}: on branch {branch}")
            continue
        try:
            remote = _main_upstream_remote(dest)
        except subprocess.CalledProcessError:
            skipped.append(f"{member.name}: no upstream")
            continue
        if remote is None:
            skipped.append(f"{member.name}: upstream does not target refs/heads/main")
            continue
        if dest.is_symlink() and not _allowed_symlink(root, member, dest, remote):
            skipped.append(
                f"{member.name}: checkout symlink is not the expected repository"
            )
            continue
        resolved_dest = dest.resolve()
        if resolved_dest in synced_paths:
            skipped.append(
                f"{member.name}: same checkout as {synced_paths[resolved_dest]}"
            )
            continue
        try:
            counts = _git_out(
                dest, "rev-list", "--left-right", "--count", "HEAD...@{upstream}"
            ).split()
        except subprocess.CalledProcessError:
            skipped.append(f"{member.name}: upstream commit is unavailable")
            continue
        if len(counts) != 2 or not all(value.isdecimal() for value in counts):
            skipped.append(f"{member.name}: could not compare upstream history")
            continue
        if int(counts[0]) > 0:
            skipped.append(
                f"{member.name}: local history is not a fast-forward of upstream"
            )
            continue
        synced_paths[resolved_dest] = member.name
        runner(["git", "-C", str(dest), "pull", "--ff-only"], check=True)
        if member.submodules:
            runner(
                [
                    "git",
                    "-C",
                    str(dest),
                    "submodule",
                    "update",
                    "--init",
                    "--recursive",
                ],
                check=True,
            )
        updated.append(member.name)
    return updated, skipped


def member_status_rows(root: Path) -> list[tuple[str, str, str, str, str]]:
    rows: list[tuple[str, str, str, str, str]] = []
    for member in MEMBERS:
        dest = member_path(root, member)
        if not is_checked_out(root, member):
            rows.append((member.name, member.dir_name, "-", "-", "missing"))
            continue
        branch = _git_out(dest, "rev-parse", "--abbrev-ref", "HEAD")
        sha = _git_out(dest, "rev-parse", "--short", "HEAD")
        state = "dirty" if _git_out(dest, "status", "--porcelain") else "clean"
        rows.append((member.name, member.dir_name, branch, sha, state))
    return rows


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--root", type=Path, default=Path(__file__).resolve().parents[1]
    )
    sub = parser.add_subparsers(dest="cmd", required=True)

    p_init = sub.add_parser("init", help="Clone missing member repositories onto main.")
    p_init.add_argument("members", nargs="*", default=["all"])
    p_init.add_argument("--recursive", action="store_true")

    p_sync = sub.add_parser("sync", help="Fast-forward clean member repositories.")
    p_sync.add_argument("members", nargs="*", default=["all"])

    sub.add_parser("status", help="Show branch, SHA, and cleanliness of each member.")
    sub.add_parser("env", help="Print shared CARGO_TARGET_DIR and port CMake wiring.")

    args = parser.parse_args(argv)
    root = args.root.resolve()
    try:
        if args.cmd == "init":
            created = init_members(root, args.members, recursive=args.recursive)
            for path in created:
                print(f"cloned {path}")
        elif args.cmd == "sync":
            updated, skipped = sync_members(root, args.members)
            if updated:
                print(f"updated: {', '.join(updated)}")
            for msg in skipped:
                print(f"skipped: {msg}")
        elif args.cmd == "status":
            for name, dir_name, branch, sha, state in member_status_rows(root):
                print(f"{name:<8} {dir_name:<12} {branch:<12} {sha:<10} {state}")
        elif args.cmd == "env":
            print(f"CARGO_TARGET_DIR={cargo_target_dir(root)}")
            cmake_args = port_cmake_args(root)
            if cmake_args:
                print(f"PORT_CMAKE_ARGS={' '.join(cmake_args)}")
    except (ValueError, RuntimeError, subprocess.CalledProcessError) as exc:
        print(f"workspace: {exc}", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    os.environ.setdefault("GIT_TERMINAL_PROMPT", "0")
    sys.exit(main())
