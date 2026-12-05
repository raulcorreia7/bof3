"""Fail when a changed workspace gitlink names a commit that is not on its member's main."""
import argparse
import os
from pathlib import Path
import re
import subprocess

REMOTE = re.compile(r'https://github\.com/(raulcorreia7/[A-Za-z0-9_.-]+?)(?:\.git)?')


def git(repo, *args):
    return subprocess.check_output(['git', '-C', str(repo), *args], text=True)


def links(repo, rev):
    result = {}
    for record in git(repo, 'ls-tree', '-rz', rev).split('\0'):
        if record.startswith('160000 '):
            info, path = record.split('\t', 1)
            result[path] = info.split()[2]
    return result


def on_main(slug, oid):
    # compare/<pin>...main: "ahead" or "identical" means main contains the pin.
    status = subprocess.check_output(['gh', 'api', f'repos/{slug}/compare/{oid}...main', '--jq', '.status'],
                                     text=True).strip()
    return status in {'ahead', 'identical'}, status


def check(repo, base, head):
    before = links(repo, base)
    for path, oid in links(repo, head).items():
        if before.get(path) == oid:
            continue
        url = git(repo, 'config', '--blob', f'{head}:.gitmodules', '--get', f'submodule.{path}.url').strip()
        remote = REMOTE.fullmatch(url)
        if not remote:
            raise ValueError(f'{path}: {url} is not a first-party GitHub HTTPS remote')
        landed, status = on_main(remote[1], oid)
        if not landed:
            raise ValueError(f'{path}: {oid[:10]} is not on {remote[1]} main ({status})')
        print(f'check-pins: {path} {oid[:10]} is on main')


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('base', help='revision the pins are compared against, such as origin/main')
    parser.add_argument('head', nargs='?', default='HEAD')
    args = parser.parse_args()
    try:
        check(Path.cwd(), args.base, args.head)
    except (ValueError, subprocess.CalledProcessError) as error:
        parser.exit(1, f'check-pins: {error}\n')
