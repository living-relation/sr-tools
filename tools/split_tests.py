"""Shares the main tests out over several GitHub machines, and proves afterwards that every test ran (ADR-376).

Each machine finds the whole list of tests, runs only its own part and writes a report: the whole list, and what it ran. `joined` reads the reports
and names every test that no machine ran, or that failed. Used by tools/check.py; pytest loads this file as a plugin (`-p split_tests --part 2/8`).

    python tools/split_tests.py seconds <folder of reports>     how long each slow test takes, written to tools/test_seconds.json

The seconds only make the parts even. A test without a time, new or renamed, still runs.
"""
import json
import os
import sys

import pytest

SECONDS = os.path.join(os.path.dirname(os.path.abspath(__file__)), 'test_seconds.json')
SLOW = 5.0          # a test this slow is shared out by itself; the rest of its file stays together
KEPT = 1.0          # faster tests are not written to the file
QUICK = 0.1         # what a test without a time counts for


def parse(part):
    """'2/8' -> (2, 8)."""
    k, n = (int(x) for x in part.split('/'))
    if not 1 <= k <= n:
        raise ValueError('part %s: must be from 1/%d to %d/%d' % (part, n, n, n))
    return k, n


def share(tests, seconds, n):
    """The tests in n lists, each test in exactly one, about as long as each other. The same input always gives the same lists."""
    pieces = {}
    for test in tests:
        slow = seconds.get(test, 0) >= SLOW
        pieces.setdefault(test if slow else test.split('::')[0], []).append(test)
    sized = sorted(((sum(seconds.get(t, QUICK) for t in group), name) for name, group in pieces.items()), key=lambda p: (-p[0], p[1]))
    parts, full = [set() for _ in range(n)], [0.0] * n
    for size, name in sized:
        i = full.index(min(full))
        full[i] += size
        parts[i].update(pieces[name])
    return [[t for t in tests if t in part] for part in parts]


def load(path=SECONDS):
    with open(path, encoding='utf-8') as f:
        return json.load(f)


def read(folder):
    """Every report in the folder, also in its subfolders."""
    out = []
    for root, _, files in sorted(os.walk(folder)):
        for name in sorted(files):
            if name.endswith('.json'):
                with open(os.path.join(root, name), encoding='utf-8') as f:
                    out.append(json.load(f))
    return out


def joined(reports):
    """What is wrong with the parts together; [] when every test ran and none failed."""
    if not reports:
        return ['no machine sent a report: nothing was tested']
    errors = []
    n = reports[0]['of']
    if sorted(r['part'] for r in reports) != list(range(1, n + 1)) or any(r['of'] != n for r in reports):
        errors.append('reports of parts %s, needed 1 to %d once each' % (sorted(r['part'] for r in reports), n))
    whole = set(reports[0]['tests'])
    if not whole:
        errors.append('no tests found')
    if any(set(r['tests']) != whole for r in reports):
        errors.append('the machines did not find the same tests')
        whole = whole.union(*(r['tests'] for r in reports))
    ran = {}
    for r in reports:
        if r['exit'] != 0:
            errors.append('part %d: pytest ended with %d' % (r['part'], r['exit']))
        for test, (outcome, _) in r['ran'].items():
            if outcome == 'failed' or test not in ran:
                ran[test] = outcome
    errors += ['failed: %s' % t for t in sorted(ran) if ran[t] == 'failed']
    errors += ['no machine ran %s' % t for t in sorted(whole - set(ran))]
    return errors


def summary(reports):
    ran = {t: o for r in reports for t, (o, _) in r['ran'].items()}
    lines = ['part %d: %4d tests, %4.0f s' % (r['part'], len(r['ran']), sum(s for _, s in r['ran'].values()))
             for r in sorted(reports, key=lambda r: r['part'])]
    count = {o: list(ran.values()).count(o) for o in ('passed', 'skipped', 'failed')}
    lines.append('together: %(passed)d passed, %(skipped)d skipped, %(failed)d failed' % count)
    return lines


class Part:
    """The pytest side: keeps this machine's tests and writes its report."""

    def __init__(self, part, report, seconds):
        self.k, self.n = parse(part)
        self.path, self.seconds = report, seconds
        self.tests, self.ran = [], {}

    @pytest.hookimpl(trylast=True)
    def pytest_collection_modifyitems(self, config, items):
        self.tests = [i.nodeid for i in items]
        mine = set(share(self.tests, self.seconds, self.n)[self.k - 1])
        config.hook.pytest_deselected(items=[i for i in items if i.nodeid not in mine])
        items[:] = [i for i in items if i.nodeid in mine]

    def pytest_runtest_logreport(self, report):
        outcome, seconds = self.ran.get(report.nodeid, ('', 0.0))
        if report.failed or outcome == 'failed':
            outcome = 'failed'
        elif report.skipped or outcome == 'skipped':
            outcome = 'skipped'
        elif report.when == 'teardown':     # a test counts as run only when it came to its end
            outcome = 'passed'
        self.ran[report.nodeid] = (outcome, seconds + report.duration)

    def pytest_sessionfinish(self, exitstatus):
        ran = {t: r for t, r in self.ran.items() if r[0]}
        with open(self.path, 'w', encoding='utf-8') as f:
            json.dump({'part': self.k, 'of': self.n, 'exit': int(exitstatus), 'tests': self.tests, 'ran': ran}, f)


def pytest_addoption(parser):
    parser.addoption('--part', help='run one part of the tests, as 2/8')
    parser.addoption('--part-report', help='the file this part writes')


def pytest_configure(config):
    if config.getoption('--part'):
        config.pluginmanager.register(Part(config.getoption('--part'), config.getoption('--part-report'), load()), 'this-part')


def main():
    if len(sys.argv) != 3 or sys.argv[1] != 'seconds':
        print(__doc__)
        return 2
    took = {t: round(s, 1) for r in read(sys.argv[2]) for t, (_, s) in r['ran'].items() if s >= KEPT}
    with open(SECONDS, 'w', encoding='utf-8', newline='\n') as f:
        json.dump(took, f, indent=0, sort_keys=True)
        f.write('\n')
    print('%d tests of %.0f s or more' % (len(took), KEPT))
    return 0


if __name__ == '__main__':
    sys.exit(main())
