"""Fail when a pull request's title or body would land a commit that breaks the commit rules.

A squash merge lands the title as the commit header and the body as its message, so the check reads
PR_TITLE and PR_BODY: a `type(scope): subject` title, non-empty summary and verification sections
(``## What`` / ``## Summary`` and ``## Checks`` / ``## Testing``), and no AI/co-author trailers.
"""
import os
import re
import sys

TITLE = re.compile(r'[a-z]+(\([^()\s][^()]*\))?!?: \S(.*[^.\s])?')
SUMMARY_HEADS = frozenset({'What', 'Summary', 'Overview'})
CHECKS_HEADS = frozenset({'Checks', 'Testing', 'Test Plan', 'Verification'})
ATTRIBUTION = re.compile(
    r'co-authored-by:|\b(?:generated|written)\s+(?:with|by)\b[^\n]*\b'
    r'(?:Claude|Anthropic|OpenAI|ChatGPT|Codex|Copilot|Gemini|Qwen|DeepSeek|GLM|Sonnet|Opus|Haiku|AI)\b'
    r'|\b(?:generated with|claude\.ai/|chatgpt\.com/)|\U0001F916'
    r'|\b(?:Claude|Anthropic|OpenAI|ChatGPT|Codex|Copilot|Gemini|Qwen|DeepSeek|GLM|Sonnet|Opus|Haiku)\s+(?:ran|wrote|authored|generated)\b',
    re.IGNORECASE,
)
COMMENT = re.compile(r'<!--.*?-->', re.DOTALL)


def problems(title, body):
    found = []
    if not TITLE.fullmatch(title):
        found.append(f'title {title!r} is not `type(scope): subject` with no final period')
    text = COMMENT.sub('', body.replace('\r\n', '\n'))
    parts = re.split(r'^## +(\S.*?)\s*$', text, flags=re.MULTILINE)
    heads = list(parts[1::2])
    sections = {h: content.strip() for h, content in zip(parts[1::2], parts[2::2])}
    if not any(h in SUMMARY_HEADS for h in heads) or not any(h in CHECKS_HEADS for h in heads):
        found.append(
            f'body sections {heads} need a summary section ({sorted(SUMMARY_HEADS)}) '
            f'and a checks section ({sorted(CHECKS_HEADS)})'
        )
    for h in heads:
        if (h in SUMMARY_HEADS or h in CHECKS_HEADS or h == 'Why') and not sections.get(h):
            found.append(f'body section {h} is empty')
    for field, value in (('title', title), ('body', text)):
        for match in ATTRIBUTION.finditer(value):
            found.append(f'{field} names {match[0]!r}: no attribution to a tool, model or co-author')
    return found


def main():
    found = problems(os.environ.get('PR_TITLE', ''), os.environ.get('PR_BODY', ''))
    for line in found:
        print(f'check_pr: {line}', file=sys.stderr)
    return 1 if found else 0


if __name__ == '__main__':
    sys.exit(main())
