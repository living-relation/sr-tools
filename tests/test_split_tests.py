"""The main tests on several machines (ADR-376): none is lost, none runs twice, and one miss anywhere turns the required check red."""
import copy
import json
import os
import re
import subprocess
import sys

import pytest

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, 'tools'))
import split_tests as sp  # noqa: E402

TESTS = ['tests/test_%s.py::test_%d' % (f, i) for f in 'abcdefgh' for i in range(9)]


@pytest.mark.parametrize('n', [1, 3, 8, 100])
@pytest.mark.parametrize('seconds', [{}, {TESTS[4]: 300.0, TESTS[5]: 40.0, TESTS[40]: 7.0, 'tests/test_gone.py::test_x': 90.0}])
def test_every_test_is_in_exactly_one_part(n, seconds):
    parts = sp.share(TESTS, seconds, n)
    assert len(parts) == n
    assert sorted(t for p in parts for t in p) == sorted(TESTS)
    assert parts == sp.share(TESTS, seconds, n)


def test_slow_tests_of_one_file_go_to_different_machines_and_quick_ones_stay_together():
    parts = sp.share(TESTS, {t: 50.0 for t in TESTS[:4]}, 4)
    assert [sum(t in TESTS[:4] for t in p) for p in parts] == [1, 1, 1, 1]
    assert len([p for p in parts if set(TESTS[4:9]) & set(p)]) == 1


def _reports(n=3):
    return [{'part': k + 1, 'of': n, 'exit': 0, 'tests': list(TESTS), 'ran': {t: ['passed', 0.1] for t in mine}}
            for k, mine in enumerate(sp.share(TESTS, {}, n))]


def test_all_parts_green_is_green():
    assert sp.joined(_reports()) == []


def _part_gone(r):
    del r[1]


def _part_twice(r):
    r[1] = copy.deepcopy(r[0])


def _test_not_run(r):
    r[2]['ran'].popitem()


def _test_failed(r):
    r[0]['ran'][next(iter(r[0]['ran']))][0] = 'failed'


def _pytest_broke(r):
    r[0]['exit'] = 3


def _other_list(r):
    r[1]['tests'].append('tests/test_new.py::test_only_here')


def _nothing_found(r):
    for one in r:
        one['tests'], one['ran'] = [], {}


@pytest.mark.parametrize('spoil, says', [
    (_part_gone, 'reports of parts [1, 3]'), (_part_twice, 'reports of parts [1, 1, 3]'), (_test_not_run, 'no machine ran tests/'),
    (_test_failed, 'failed: tests/'), (_pytest_broke, 'pytest ended with 3'), (_other_list, 'did not find the same tests'),
    (_nothing_found, 'no tests found'), (list.clear, 'nothing was tested')])
def test_one_miss_is_red(spoil, says):
    reports = _reports()
    spoil(reports)
    assert any(says in e for e in sp.joined(reports))


def _run(folder, part, report):
    env = dict(os.environ, PYTHONPATH=os.path.join(ROOT, 'tools'))
    return subprocess.run([sys.executable, '-m', 'pytest', '-q', '-p', 'no:cacheprovider', '-p', 'split_tests', '--part', part, '--part-report',
                           str(report), str(folder)], cwd=str(folder), env=env, capture_output=True, text=True).returncode


def test_real_runs_joined(tmp_path):
    """Two real pytest runs: a skip and a pass are fine; a failing test, or one that broke off, is red."""
    tests, reports = tmp_path / 't', tmp_path / 'r'
    tests.mkdir()
    reports.mkdir()
    (tests / 'test_one.py').write_text('import pytest\ndef test_a(): pass\n@pytest.mark.skip\ndef test_b(): pass\n')
    (tests / 'test_two.py').write_text('def test_c(): pass\n')
    assert [_run(tests, '%d/2' % k, reports / ('%d.json' % k)) for k in (1, 2)] == [0, 0]
    got = sp.read(str(reports))
    assert sp.joined(got) == []
    assert sorted(len(r['ran']) for r in got) == [1, 2]
    assert sp.summary(got)[-1] == 'together: 2 passed, 1 skipped, 0 failed'
    (tests / 'test_two.py').write_text('import os\ndef test_c(): assert 0\ndef test_d(): os._exit(0)\n')
    (reports / '2.json').unlink()
    (reports / '1.json').unlink()
    codes = [_run(tests, '%d/2' % k, reports / ('%d.json' % k)) for k in (1, 2)]
    assert sp.joined(sp.read(str(reports)))         # that machine ended with 0, and is still seen
    assert 0 in codes


def test_the_required_job_waits_for_every_part_and_always_runs():
    with open(os.path.join(ROOT, '.github', 'workflows', 'checks.yml'), encoding='utf-8') as f:
        text = f.read()
    jobs = dict(re.findall(r'(?ms)^  ([\w-]+):\n(.*?)(?=^  \S|\Z)', text.split('\njobs:\n')[1]))
    assert re.search(r'^    needs: part$', jobs['checks'], re.M) and re.search(r'^    if: always\(\)$', jobs['checks'], re.M)
    assert '[ "$RESULT" = "success" ]' in jobs['checks'] and 'tools/check.py --joined parts' in jobs['checks']
    assert '/${{ strategy.job-total }} ' in jobs['part'] and 'fail-fast: false' in jobs['part']
    numbers = json.loads(re.search(r'part: (\[.*\])', jobs['part']).group(1))
    assert numbers == list(range(1, len(numbers) + 1))
    assert 'continue-on-error' not in text


def test_every_slow_test_on_the_list_has_a_time():
    assert all(s >= sp.KEPT for s in sp.load().values())
