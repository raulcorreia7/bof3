"""Offline release checks: a throwaway Git worktree; no disc, network or publishing."""
import os
from pathlib import Path
import shutil
import subprocess
import tempfile
import unittest

ROOT = Path(__file__).resolve().parents[1]
DECOMP_TOOLS = ROOT / 'decomp/tools'
HELPER = Path(os.environ.get('RELEASE_HELPER', ROOT / 'tools/verify-release.sh'))
IMAGE = 'check: 428 images match'
DISC = 'disc: all 887 files and both tracks match'


class ReleaseProof(unittest.TestCase):
    def run_case(self, *, good=False, fail='', image=IMAGE, disc=DISC, ref='HEAD^', source=None):
        with tempfile.TemporaryDirectory() as name:
            # The helper runs from the workspace tools/ inside a decomp worktree.
            root = Path(name)
            work = root / 'decomp'
            shutil.copyfile(ROOT / 'Makefile', root / 'Makefile')
            (root / 'tools').mkdir(parents=True)
            (root / 'tools/verify-release.sh').write_bytes(HELPER.read_bytes())
            (work / 'build/cmake').mkdir(parents=True)
            (work / 'tools/checks').mkdir(parents=True)
            (work / 'bin').mkdir()
            git = ['git', '-C', str(work), '-c', 'core.hooksPath=/dev/null', '-c', 'user.name=t', '-c', 'user.email=t@t']
            subprocess.run(['git', 'init', '-q', '-b', 'main', str(work)], check=True)
            (work / '.gitignore').write_text('build/\nbin/\ntools/\ncalls\n')
            if source is not None:
                shutil.copytree(DECOMP_TOOLS / 'bof3', work / 'tools/bof3', ignore=shutil.ignore_patterns('__pycache__'))
                shutil.copyfile(DECOMP_TOOLS / 'checks/matches.py', work / 'tools/checks/matches.py')
                symbols = work / 'config/symbols/exe+slus_004_22.toml'
                symbols.parent.mkdir(parents=True)
                symbols.write_text('["exe/slus_004_22"]\nOld = { addr = 0x80010000 }\nNew = { addr = 0x80010000 }\n')
                unit = work / 'src/engine/slus/unit.c'
                unit.parent.mkdir(parents=True)
                unit.write_text('MATCH void Old(void) {}\n')
            subprocess.run([*git, 'add', '.'], check=True)
            subprocess.run([*git, 'commit', '-qm', 'pin'], check=True)
            pin = subprocess.check_output([*git, 'rev-parse', 'HEAD'], text=True).strip()
            if source is not None:
                unit.write_text(source)
                # Leave the candidate's last commit neutral. HEAD^ would miss a lost match.
                subprocess.run([*git, 'commit', '-qa', '--allow-empty', '-m', 'change'], check=True)
            subprocess.run([*git, 'commit', '-q', '--allow-empty', '-m', 'main'], check=True)
            head = subprocess.check_output([*git, 'rev-parse', 'HEAD'], text=True).strip()
            cmake = work / 'bin/cmake'
            cmake.write_text('''#!/bin/sh
case "$*" in
 '--build build/cmake --target check') test "$BOF3_CC_CACHE" = 0 || exit 98; step=images; echo "$IMAGE";;
 '--build build/cmake --target disc') step=disc; echo "$DISC";;
 *) exit 99;;
esac
echo "$step" >> calls
test "$step" != "$FAIL"
''')
            cmake.chmod(0o755)
            for step, args in [('markers', []), ('matches', [pin, head])]:
                if source is not None and step == 'matches':
                    continue
                script = work / 'tools/checks' / f'{step}.py'
                script.write_text('#!/usr/bin/env python3\nimport os,sys\n'
                                  f'assert sys.argv[1:] == {args!r}\n'
                                  f'with open("calls", "a") as f: print({step!r},file=f)\n'
                                  f'print({step!r}); sys.exit(os.environ["FAIL"] == {step!r})\n')
                script.chmod(0o755)
            env = {**os.environ, 'PATH': str(work / 'bin') + ':' + os.defpath,
                   'IMAGE': image, 'DISC': disc, 'FAIL': fail}
            env.pop('PREVIOUS_PIN', None)
            env.pop('PR_BODY', None)
            # Only the recursive tools build is stubbed out of the Make recipe.
            cmd = ['make', 'verify', 'MAKE=true']
            if ref is not None:
                cmd.append(f'PREVIOUS_PIN={pin if source is not None else ref}')
            proc = subprocess.run(cmd, cwd=root, capture_output=True, timeout=10, text=True, env=env)
            if ref != 'HEAD^':
                self.assertNotEqual(proc.returncode, 0)
                self.assertIn('PREVIOUS_PIN', proc.stderr)
                self.assertFalse((work / 'calls').exists())
                return
            self.assertIn(f'comparing {pin} to {head}', proc.stdout)
            if good:
                self.assertEqual(proc.returncode, 0, proc.stderr)
                calls = ['images', 'markers', 'disc'] if source is not None else ['images', 'markers', 'matches', 'disc']
                self.assertEqual((work / 'calls').read_text().splitlines(), calls)
                matches = '1 at ' + head if source is not None else 'matches'
                for key, evidence in [('check', IMAGE), ('disc', DISC), ('markers', 'markers'), ('matches', matches)]:
                    self.assertIn(evidence, (work / 'build' / f'verify-{key}.log').read_text())
            else:
                self.assertNotEqual(proc.returncode, 0)
                if source is not None:
                    self.assertIn('exe/slus_004_22@0x80010000 Old', proc.stderr)
                    self.assertNotIn('disc', (work / 'calls').read_text())
            return pin, head

    def test_invalid_base_stops_before_images(self):
        for ref in (None, '', 'not-a-revision', 'HEAD', 'HEAD^{tree}'):
            with self.subTest(ref=ref):
                self.run_case(ref=ref)

    @unittest.skipUnless((DECOMP_TOOLS / 'checks/matches.py').exists(), 'requires the Decomp checkout')
    def test_retained_matches(self):
        for name in ('Old', 'New'):
            with self.subTest(name=name):
                self.run_case(good=True, source=f'MATCH void {name}(void) {{}}\n')
        self.run_case(source='INCLUDE_ASM("x", Old);\n')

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
