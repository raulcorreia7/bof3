"""Offline tests for tools/check_pins.py: a temporary repository and a stubbed GitHub lookup."""
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest
from unittest import mock

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'tools'))
import check_pins  # noqa: E402

OLD, NEW = '1' * 40, '2' * 40
MODULES = '[submodule "player"]\n\tpath = player\n\turl = {url}\n'


def commit(repo, oid, url):
    (repo / '.gitmodules').write_text(MODULES.format(url=url))
    git = ['git', '-C', str(repo)]
    subprocess.run([*git, 'add', '.gitmodules'], check=True)
    subprocess.run([*git, 'update-index', '--add', '--cacheinfo', f'160000,{oid},player'], check=True)
    subprocess.run([*git, '-c', 'user.name=t', '-c', 'user.email=t@t', 'commit', '-qm', 'pin'], check=True)
    return subprocess.check_output([*git, 'rev-parse', 'HEAD'], text=True).strip()


class CheckPins(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.repo = Path(self.tmp.name)
        subprocess.run(['git', 'init', '-q', str(self.repo)], check=True)
        self.base = commit(self.repo, OLD, 'https://github.com/raulcorreia7/bof3-player.git')

    def tearDown(self):
        self.tmp.cleanup()

    def test_unchanged_pin_needs_no_lookup(self):
        with mock.patch.object(check_pins, 'on_main') as lookup:
            check_pins.check(self.repo, self.base, self.base)
        lookup.assert_not_called()

    def test_landed_pin_passes(self):
        head = commit(self.repo, NEW, 'https://github.com/raulcorreia7/bof3-player.git')
        with mock.patch.object(check_pins, 'on_main', return_value=(True, 'ahead')) as lookup:
            check_pins.check(self.repo, self.base, head)
        lookup.assert_called_once_with('raulcorreia7/bof3-player', NEW)

    def test_unlanded_pin_fails(self):
        head = commit(self.repo, NEW, 'https://github.com/raulcorreia7/bof3-player.git')
        for status in ['behind', 'diverged']:
            with self.subTest(status=status), mock.patch.object(check_pins, 'on_main', return_value=(False, status)):
                with self.assertRaisesRegex(ValueError, 'not on raulcorreia7/bof3-player main'):
                    check_pins.check(self.repo, self.base, head)

    def test_foreign_remote_fails_before_lookup(self):
        head = commit(self.repo, NEW, 'https://example.com/raulcorreia7/bof3-player.git')
        with mock.patch.object(check_pins, 'on_main') as lookup, self.assertRaisesRegex(ValueError, 'first-party'):
            check_pins.check(self.repo, self.base, head)
        lookup.assert_not_called()


if __name__ == '__main__':
    unittest.main()
