"""Rules stay short, stand in one place, and are held by a check (ADR-349). Run by tools/check.py; exit 1 on a miss.

    python tools/rules/rules_check.py [--base <git ref>]

1. `.claude/rules/drawing-style.md`: one line per rule, at most 200 characters, and each names a decision whose test holds it (`covered` in
   tools/decisions/sort.json) or a test file. A rule no test can hold stands in the last section, which every reader checks by eye.
2. No rule stands twice in AGENTS.md and `.claude/rules/`, and no file there grows past its size.
3. Every decision from ADR-349 on names its test, or says why none can hold it, and says where handbuilt-cad stands.
4. A pull request that changes how a drawing is made adds an entry to docs/RENDER-LOG.md (ADR-080). Needs --base or CHECK_BASE; the entry may say
   why no picture is needed.
"""
import argparse
import itertools
import os
import re
import subprocess
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
sys.path.insert(0, os.path.join(ROOT, 'tools', 'decisions'))
import decisions  # noqa: E402

RULES = os.path.join('.claude', 'rules')
DRAWING = 'drawing-style.md'
BY_EYE = 'No test can hold these'
LONGEST = 200                      # characters of one drawing rule, without its bullet and its numbers
MOST = {'AGENTS.md': 14000, DRAWING: 12500}     # bytes; every other rule file: MOST_OTHER
MOST_OTHER = 5000
FIRST = 349                        # decisions before this one were written before the rule
ALIKE = 0.3                        # words two rules share, of all their words, to count as one: ten pairs before ADR-349, none after
RENDER_LOG = 'docs/RENDER-LOG.md'
DRAWS = re.compile(r'SRDrawing/(?:sheet2d|vieweng)/.*\.py$')

ADR = re.compile(r'ADR-(\d+)')
TEST = re.compile(r'tests/[\w/]*test_\w+\.py')
SOURCES = re.compile(r'\s*\((?:[^()]*(?:ADR-\d|tests/|DRAWING-RULES)[^()]*)\)')
PLAIN = set('a an and are as at by for from has have in is it its never no not of on one only or so stays that the then there this to with'.split())


def bullets(text):
    """[(section, rule on one line)] of a Markdown file."""
    section, out = '', []
    for line in text.splitlines():
        if line.startswith('#'):
            section = line.lstrip('# ').strip()
        elif line.startswith('- '):
            out.append([section, line[2:].strip()])
        elif line.startswith('  ') and out and line.strip():
            out[-1][1] += ' ' + line.strip()
    return [tuple(b) for b in out]


def drawing_rules(text, sort, exists):
    """What is wrong with the drawing rules. sort: {number: (kind, value)}; exists: is this test file there?"""
    errors = []
    for section, rule in bullets(text):
        short = rule[:60]
        words = SOURCES.sub('', rule)
        if len(words) > LONGEST:
            errors.append('"%s...": %d characters, at most %d. Put the details in its decision' % (short, len(words), LONGEST))
        numbers = [int(n) for n in ADR.findall(rule)]
        old = [n for n in numbers if sort.get(n, ('',))[0] in ('replaced', 'finished')]
        if old:
            errors.append('"%s...": %s is replaced or finished; name the decision that holds now' % (short, decisions.names(old)))
        gone = [t for t in TEST.findall(rule) if not exists(t)]
        if gone:
            errors.append('"%s...": %s is gone' % (short, ', '.join(gone)))
        held = [n for n in numbers if sort.get(n, ('',))[0] == 'covered'] or (TEST.findall(rule) and not gone)
        if not held and not section.startswith(BY_EYE):
            errors.append('"%s...": no test holds it. Name one, write one, or put the rule under "%s"' % (short, BY_EYE))
    return errors


def _content(rule):
    return {w for w in re.findall(r'[a-z0-9]{2,}', SOURCES.sub('', rule).lower()) if w not in PLAIN}


def twice(files):
    """Rules that stand in more than one place. files: {name: text}."""
    rules = [(name, rule, _content(rule)) for name, text in sorted(files.items()) for section, rule in bullets(text)
             if section != 'Map']                  # what stands where, no rules
    return ['%s "%s..." and %s "%s..." say the same: keep one' % (a, x[:50], b, y[:50])
            for (a, x, p), (b, y, q) in itertools.combinations(rules, 2)
            if min(len(p), len(q)) >= 5 and len(p & q) >= ALIKE * len(p | q)]


def too_long(files):
    return ['%s: %d bytes, at most %d. Cut words, not rules' % (name, size, MOST.get(name, MOST_OTHER))
            for name, size in ((n, len(t.encode('utf-8'))) for n, t in sorted(files.items())) if size > MOST.get(name, MOST_OTHER)]


def new_decisions(entries, exists):
    """entries: [(number, text)]."""
    errors = []
    for number, text in entries:
        if number < FIRST:
            continue
        tests = re.search(r'(?ms)^- Tests:(.*?)(?=^- |\Z)', text)
        why = re.search(r'(?m)^- No test: *\S.{15,}', text)
        named = TEST.findall(tests.group(1)) if tests else []
        if not why and (not named or [t for t in named if not exists(t)]):
            errors.append('ADR-%03d: add "- Tests: `tests/test_x.py`" with a test that is there, or "- No test: <why none can hold it>"' % number)
        if not re.search(r'(?m)^- HB: *(?:.*rule \d+|.*sent \d{4}-\d\d-\d\d|not a drawing rule)', text, re.I):
            errors.append('ADR-%03d: add "- HB: rule <number>", "- HB: sent <YYYY-MM-DD>" or "- HB: not a drawing rule"' % number)
    return errors


def render_log(changed, added):
    """changed: files of the pull request; added: the lines it adds to the render log."""
    drawn = [f for f in changed if DRAWS.match(f)]
    if drawn and not [line for line in added if line.startswith('## ')]:
        return ['%s changes how a drawing is made, but %s has no new entry. Add one: "## <date> · <what>" with the three test models and their pictures, '
                'or one line on why no picture is needed (ADR-080)' % (drawn[0] + (' and %d more' % (len(drawn) - 1) if drawn[1:] else ''), RENDER_LOG)]
    return []


def _git(root, *args):
    out = subprocess.run(['git', *args], cwd=root, capture_output=True, text=True, encoding='utf-8')
    if out.returncode:
        raise RuntimeError(out.stderr.strip())
    return out.stdout.splitlines()


def check(root=ROOT, base=None):
    def exists(test):
        return os.path.exists(os.path.join(root, test))
    files = {'AGENTS.md': decisions.read(root, 'AGENTS.md')}
    for name in sorted(os.listdir(os.path.join(root, RULES))):
        files[name] = decisions.read(root, os.path.join(RULES, name))
    entries = [e for path in (decisions.SHORT, decisions.ARCHIVE) for e in decisions.split(decisions.read(root, path))[1]]
    errors = drawing_rules(files[DRAWING], decisions.load(root), exists) + twice(files) + too_long(files) + new_decisions(entries, exists)
    if 'SRDrawing/**' not in files[DRAWING].split('---')[1]:
        errors.append('%s: its paths must name SRDrawing/**, or nobody who changes the drawing code sees it' % DRAWING)
    base = base or os.environ.get('CHECK_BASE')
    if base:
        try:
            changed = _git(root, 'diff', '--name-only', base + '...HEAD')
            log = _git(root, 'diff', '-U0', base + '...HEAD', '--', RENDER_LOG)
            errors += render_log(changed, [line[1:] for line in log if line.startswith('+') and not line.startswith('+++')])
        except RuntimeError as e:
            errors.append('cannot compare with %s: %s' % (base, e))
    return errors


def main():
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument('--base')
    errors = check(base=parser.parse_args().base)
    for e in errors:
        print('FAIL', e)
    print('rules: %s' % ('FAIL' if errors else 'PASS'))
    return 1 if errors else 0


if __name__ == '__main__':
    sys.exit(main())
