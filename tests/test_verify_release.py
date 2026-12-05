"""Offline release checks: a throwaway Git worktree with a local `public` remote; no disc, network or publishing."""
import os
from pathlib import Path
import subprocess
import tempfile
import unittest

HELPER = Path(os.environ.get('RELEASE_HELPER', Path(__file__).resolve().parents[1] / 'tools/verify-release.sh'))
LIB = Path(__file__).resolve().parents[1] / 'tools/lib.sh'
IMAGE = 'check: 428 images match'
DISC = 'disc: all 887 files and both tracks match'


class ReleaseProof(unittest.TestCase):
    def run_case(self, *, good=False, fail='', image=IMAGE, disc=DISC):
        with tempfile.TemporaryDirectory() as name:
            # The helper runs from the workspace tools/ beside lib.sh, inside a decomp worktree.
            root, work = Path(name) / 'root', Path(name) / 'wt'
            (root / 'tools').mkdir(parents=True)
            (root / 'tools/verify-release.sh').write_bytes(HELPER.read_bytes())
            (root / 'tools/lib.sh').write_bytes(LIB.read_bytes())
            (work / 'build/meson').mkdir(parents=True)
            (work / 'tools').mkdir()
            (work / 'bin').mkdir()
            git = ['git', '-C', str(work), '-c', 'user.name=t', '-c', 'user.email=t@t']
            subprocess.run(['git', 'init', '-q', '-b', 'main', str(work)], check=True)
            (work / '.gitignore').write_text('build/\nbin/\ntools/\ncalls\n')
            subprocess.run([*git, 'add', '.gitignore'], check=True)
            subprocess.run([*git, 'commit', '-qm', 'pin'], check=True)
            pin = subprocess.check_output([*git, 'rev-parse', 'HEAD'], text=True).strip()
            subprocess.run([*git, 'commit', '-q', '--allow-empty', '-m', 'main'], check=True)
            subprocess.run(['git', 'clone', '-q', '--bare', str(work), str(Path(name) / 'public.git')], check=True)
            subprocess.run([*git, 'remote', 'add', 'public', str(Path(name) / 'public.git')], check=True)
            subprocess.run([*git, 'fetch', '-q', 'public'], check=True)
            meson = work / 'bin/meson'
            meson.write_text('''#!/bin/sh
case "$*" in
 'compile -C build/meson check') test "$BOF3_CC_CACHE" = 0 || exit 98; step=images; echo "$IMAGE";;
 'compile -C build/meson disc') step=disc; echo "$DISC";;
 *) exit 99;;
esac
echo "$step" >> calls
test "$step" != "$FAIL"
''')
            meson.chmod(0o755)
            for step, args in [('markers', []), ('matches', [pin, 'HEAD'])]:
                script = work / 'tools' / f'check_{step}.py'
                script.write_text('#!/usr/bin/env python3\nimport os,sys\n'
                                  f'assert sys.argv[1:] == {args!r}\n'
                                  f'with open("calls", "a") as f: print({step!r},file=f)\n'
                                  f'print({step!r}); sys.exit(os.environ["FAIL"] == {step!r})\n')
                script.chmod(0o755)
            proc = subprocess.run(['sh', str(root / 'tools/verify-release.sh'), pin], cwd=work, capture_output=True, timeout=10,
                                  env={**os.environ, 'PATH':str(work/'bin')+':'+os.defpath,
                                       'IMAGE':image,'DISC':disc,'FAIL':fail})
            if good:
                self.assertEqual(proc.returncode, 0, proc.stderr)
                self.assertEqual(set((work/'calls').read_text().splitlines()), {'images','markers','matches','disc'})
                for key, evidence in [('check',IMAGE),('disc',DISC),('markers','markers'),('matches','matches')]:
                    self.assertIn(evidence, (work/'build'/f'verify-{key}.log').read_text())
            else:
                self.assertNotEqual(proc.returncode, 0)

    def test_happy_path(self):
        self.run_case(good=True)

    def test_image_status(self):
        self.run_case(fail='images')

    def test_markers_status(self):
        self.run_case(fail='markers')

    def test_matches_status(self):
        self.run_case(fail='matches')

    def test_disc_status(self):
        self.run_case(fail='disc')

    def test_image_count(self):
        for line in ['', 'check: 0 images match']:
            with self.subTest(line=line): self.run_case(image=line)

    def test_disc_count(self):
        for line in ['', 'disc: all 0 files and both tracks match']:
            with self.subTest(line=line): self.run_case(disc=line)

    def test_malformed_summary(self):
        for key, line in [('image',IMAGE+' (NOT verified)'),('disc','old: '+DISC),('disc',DISC+' failed')]:
            with self.subTest(line=line): self.run_case(**{key:line})


if __name__ == '__main__':
    unittest.main()
