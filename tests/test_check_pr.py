"""Tests for tools/check_pr.py over a title and body."""
from pathlib import Path
import sys
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'tools'))
import check_pr  # noqa: E402

BODY = '## What\n\nAdds the check.\n\n## Why\n\nThe rule had no gate.\n\n## Checks\n\n- `make check` passes.\n'


class CheckPr(unittest.TestCase):
    def test_accepts_a_template_body(self):
        for title in ('fix: reject a short header', 'match(emi/etc/shop/00): match Shop_BuyChooseCount',
                      'refactor(sys): SYS_DISPATCH_TASK takes the member'):
            self.assertEqual(check_pr.problems(title, BODY), [], title)

    def test_rejects_a_bad_title(self):
        for title in ('Add the check', 'fix: add the check.', 'fix:add', 'fix(): add'):
            self.assertTrue(check_pr.problems(title, BODY), title)

    def test_rejects_missing_empty_or_reordered_sections(self):
        for body in ('', '## Summary\n\ntext\n', BODY.replace('## Why\n\nThe rule had no gate.', '## Why\n\n<!-- one -->'),
                     '## Why\n\nx\n## What\n\ny\n## Checks\n\nz\n'):
            self.assertTrue(check_pr.problems('fix: x', body), body)

    def test_rejects_attribution(self):
        for tail in ('Co-authored-by: A <a@b>', '🤖 Generated with a tool', 'https://claude.ai/code/session_1',
                     'Written by the DeepSeek lanes.', 'Codex ran it.'):
            self.assertTrue(check_pr.problems('fix: x', BODY + tail), tail)

    def test_allows_file_names_and_ordinary_words(self):
        self.assertEqual(check_pr.problems('docs: x', BODY + 'Edits CLAUDE.md; header regenerated with cbindgen.'), [])


if __name__ == '__main__':
    unittest.main()
