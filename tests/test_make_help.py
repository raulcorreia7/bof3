"""The README Commands table names exactly the targets `make help` lists."""
from pathlib import Path
import re
import subprocess
import unittest

ROOT = Path(__file__).resolve().parents[1]


class MakeHelp(unittest.TestCase):
    def test_readme_commands_match_make_help(self):
        out = subprocess.run(['make', '-s', 'help'], cwd=ROOT, capture_output=True, text=True, check=True).stdout
        listed = set(re.findall(r'^  ([a-z][\w-]*) ', out, re.M))
        table = (ROOT / 'README.md').read_text().split('## Commands')[1].split('\n## ')[0]
        self.assertEqual(listed, set(re.findall(r'^\| `make ([\w-]+)', table, re.M)))


if __name__ == '__main__':
    unittest.main()
