"""Repo checks: tests pass, no secrets, machine paths or banned words. Exit 1 on any failure.

    python tools/check.py                                    everything, on this machine
    python tools/check.py --part 2/8 --report part.json      one part of the main tests (part 1 also does all the other checks): one GitHub machine
    python tools/check.py --joined <folder of reports>       every part together: each test ran on one of the machines and none failed (ADR-376)
"""
import argparse
import os
import re
import subprocess
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SKIP_DIRS = {'.git', '__pycache__', '.pytest_cache', '.venv'}
BAD = [
    (re.compile(r'[A-Za-z]:\\\\?Users\\\\?[A-Za-z]', re.I), 'Windows home path'),
    (re.compile(r'/home/[a-z]'), 'Linux home path'),
    (re.compile(r'gh[pousr]_[A-Za-z0-9]{20,}'), 'GitHub token'),
    (re.compile(r'AKIA[0-9A-Z]{16}'), 'AWS key'),
    (re.compile(r'-----BEGIN [A-Z ]*PRIVATE KEY-----'), 'private key'),
    (re.compile('head' + 'less', re.I), 'banned word'),
]
ADDIN_TESTS = ('srexport', 'srbom', 'srfastener')
BAD_EXT = ('.step', '.stp', '.f3d', '.sldprt', '.iges', '.igs', '.x_t', '.sat')


def scan():
    errors = []
    for root, dirs, files in os.walk(ROOT):
        dirs[:] = [d for d in dirs if d not in SKIP_DIRS]
        for name in files:
            path = os.path.join(root, name)
            rel = os.path.relpath(path, ROOT)
            if name.lower().endswith(BAD_EXT):
                errors.append('%s: vendor/CAD file type is not allowed in this public repo' % rel)
                continue
            if name.endswith(('.png', '.ico', '.svg')):
                continue
            try:
                text = open(path, encoding='utf-8').read()
            except UnicodeDecodeError:
                continue
            for rx, what in BAD:
                if rel == os.path.join('tools', 'check.py') and what == 'banned word':
                    continue
                if rx.search(text):
                    errors.append('%s: %s' % (rel, what))
    return errors


def catalog_check():
    """SR Fastener's catalog, its list of sources and SR Drawing's press-in list must match build_catalog.py."""
    sys.path.insert(0, os.path.join(ROOT, 'tools', 'srfastener'))
    import build_catalog
    errors = []
    for path, text in build_catalog.written().items():
        with open(path, encoding='utf-8') as f:
            if f.read() != text:
                errors.append('%s is stale: run python tools/srfastener/build_catalog.py' % os.path.relpath(path, ROOT))
    return errors


def decisions_check():
    """No decision is lost, and the short list says what the entries say (ADR-321)."""
    sys.path.insert(0, os.path.join(ROOT, 'tools', 'decisions'))
    import decisions
    return decisions.check(ROOT)


def rules_check():
    """Rules stay short, stand once and are held by a check (ADR-349)."""
    sys.path.insert(0, os.path.join(ROOT, 'tools', 'rules'))
    import rules_check as rules
    return rules.check(ROOT)


def main_tests(part=None, report=None):
    call = [sys.executable, '-m', 'pytest', '-q', os.path.join(ROOT, 'tests')]
    env = dict(os.environ)
    if part:
        call += ['-p', 'split_tests', '--part', part, '--part-report', report]
        env['PYTHONPATH'] = os.pathsep.join(filter(None, [os.path.join(ROOT, 'tools'), env.get('PYTHONPATH')]))
    return ['pytest failed'] if subprocess.call(call, env=env) else []


def other_checks():
    """Everything but the main tests."""
    errors = scan()
    # Bundled add-ins (ADR-138): each test folder runs in its own process (same module names in each).
    for addin in ADDIN_TESTS:
        folder = os.path.join(ROOT, 'tests', 'addins', addin)
        if subprocess.call([sys.executable, '-m', 'pytest', '-q', '-p', 'no:cacheprovider', folder], cwd=folder):
            errors.append('pytest failed in tests/addins/%s' % addin)
    return errors + catalog_check() + decisions_check() + rules_check()


def joined_check(folder):
    import split_tests
    reports = split_tests.read(folder)
    for line in split_tests.summary(reports):
        print(line)
    return split_tests.joined(reports)


def main():
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument('--part')
    parser.add_argument('--report')
    parser.add_argument('--joined')
    args = parser.parse_args()
    if bool(args.part) != bool(args.report) or (args.part and args.joined):
        parser.error('--part and --report go together, without --joined')
    if args.joined:
        errors = joined_check(args.joined)
    else:
        errors = main_tests(args.part, args.report)
        if not args.part or args.part.startswith('1/'):
            errors += other_checks()
    for e in errors:
        print('FAIL', e)
    print('checks: %s' % ('FAIL' if errors else 'PASS'))
    return 1 if errors else 0


if __name__ == '__main__':
    sys.exit(main())
