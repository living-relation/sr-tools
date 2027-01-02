"""The check on the rules themselves (ADR-349): each kind of miss is seen, and the repo as it stands has none."""
import json
import os
import subprocess
import sys

import pytest

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, 'tools', 'rules'))
import rules_check as rc  # noqa: E402

SORT = {25: ('replaced', [74]), 34: ('stays', 'no test'), 74: ('covered', {'tests': ['test_display_modes.py']})}


def _there(test):
    return test == 'tests/test_script.py'


def test_the_repo_passes():
    assert rc.check(ROOT) == []


@pytest.mark.parametrize('rule, says', [
    ('Hidden lines are off (ADR-074).', None),
    ('One button (`tests/test_script.py`).', None),
    ('A sub-assembly is one item (ADR-034).', 'no test holds it'),
    ('A sub-assembly is one item.', 'no test holds it'),
    ('Only visible edges (ADR-025, ADR-074).', 'ADR-025 is replaced'),
    ('One button (`tests/test_gone.py`).', 'test_gone.py is gone'),
    ('word ' * 41 + '(ADR-074).', 'at most 200'),
])
def test_a_drawing_rule_is_short_and_held(rule, says):
    got = rc.drawing_rules('## Views\n- %s\n' % rule, SORT, _there)
    assert got == [] if says is None else any(says in e for e in got)


def test_a_rule_no_test_can_hold_stands_in_the_last_section():
    assert rc.drawing_rules('## No test can hold these: look yourself\n- A sub-assembly is one item (ADR-034).\n', SORT, _there) == []


def test_one_rule_in_two_files_is_seen():
    """The two lines that stood in AGENTS.md and 01-addin-workflow.md until ADR-349."""
    files = {'AGENTS.md': '- Actions the engineer decides on (Save, Save to vault, export, edit) live inside the drawing editor.\n',
             '01.md': '- Engineer-decided actions (Save, Save to vault, export) live inside the drawing editor.\n- Our engine only.\n'}
    assert len(rc.twice(files)) == 1
    files['AGENTS.md'] = '- Never pull a clone while its Fusion is open.\n'
    assert rc.twice(files) == []


def test_a_rule_file_that_grows_is_seen():
    assert rc.too_long({'x.md': 'a' * 5001}) and not rc.too_long({'x.md': 'a' * 5000})


@pytest.mark.parametrize('lines, wrong', [
    (['- Tests: `tests/test_script.py`.', '- HB: rule 102a, PR 254'], 0),
    (['- Tests: `tests/test_script.py`.', '- HB: sent 2026-12-26'], 0),
    (['- No test: only a person can judge how a picture looks', '- HB: not a drawing rule'], 0),
    (['- Tests: `tests/test_gone.py`.', '- HB: not a drawing rule'], 1),
    (['- No test: none', '- HB: not a drawing rule'], 1),
    (['- Tests: `tests/test_script.py`.'], 1),
    ([], 2),
])
def test_a_new_decision_names_its_check_and_says_where_hb_stands(lines, wrong):
    entry = '\n'.join(['## ADR-400: A rule (2026-12-26)', '- Decision: x'] + lines) + '\n'
    assert len(rc.new_decisions([(400, entry)], _there)) == wrong
    assert rc.new_decisions([(348, entry)], _there) == []


def test_a_drawing_change_without_a_render_log_entry_is_seen():
    drawn = ['SRDrawing/sheet2d/canvas.py', 'STATE.md']
    assert rc.render_log(drawn, []) and rc.render_log(drawn, ['one more line under an old entry'])
    assert rc.render_log(drawn, ['## 2026-12-26 · Leaders']) == []
    assert rc.render_log(['SRDrawing/bundle.py', 'tests/test_script.py'], []) == []


def test_the_comparison_with_the_base_reads_git(tmp_path):
    """The whole check, run in a small repo: red without the entry, green with it."""
    def git(*args):
        subprocess.run(['git', '-c', 'user.name=t', '-c', 'user.email=t@example.com', '-c', 'commit.gpgsign=false', '-c', 'core.hooksPath=/dev/null', *args],
                       cwd=tmp_path, check=True, capture_output=True)

    def put(rel, text):
        path = tmp_path / rel
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(text, encoding='utf-8')
    put('AGENTS.md', '# Rules\n')
    put('.claude/rules/drawing-style.md', '---\npaths: ["SRDrawing/**"]\n---\n# Drawing rules\n')
    put('docs/DECISIONS.md', '# Decisions\n')
    put('tools/decisions/sort.json', json.dumps({'covered': {}}))
    put('docs/RENDER-LOG.md', '# Log\n')
    put('SRDrawing/sheet2d/canvas.py', 'A = 1\n')
    git('init', '-q', '-b', 'base')
    git('add', '.')
    git('commit', '-qm', 'base')
    git('checkout', '-qb', 'work')
    put('SRDrawing/sheet2d/canvas.py', 'A = 2\n')
    git('commit', '-qam', 'draw')
    got = rc.check(str(tmp_path), 'base')
    assert len(got) == 1 and 'has no new entry' in got[0]
    put('docs/RENDER-LOG.md', '# Log\n\n## 2026-12-26 · Leaders\n')
    git('commit', '-qam', 'log')
    assert rc.check(str(tmp_path), 'base') == []


def test_no_session_in_this_repo_can_start_a_cloud_fusion():
    """ADR-211: a Fusion session in the cloud, under an engineer's account, wiped that engineer's Fusion settings."""
    with open(os.path.join(ROOT, '.claude', 'settings.json'), encoding='utf-8') as f:
        assert {'mcp__Fusion_Compute__start_fusion', 'mcp__Fusion_Compute__invoke_fusion'} <= set(json.load(f)['permissions']['deny'])
