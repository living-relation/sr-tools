"""An exploded view moves the rows of the parts list, never what is inside one (Daniel 2026-12-26, ADR-348): the check that
finds a view that does, on the automatic views and the engineer's own, what it stops, and how such a view is put right."""
import json

import pytest

from sheet2d.bompieces import in_one, inside_of, pieces, split
from test_sub_assembly_rows import _exploded, _older, _parts_plan, tree_step  # noqa: F401 - a fixture

# A gantry of three parts on a frame of two, both one row, and a loose cover of two bodies
TREE = [[['g', 'Gantry:1'], ['g%d' % i, 'Beam %d:1' % i]] for i in range(3)] + [[['f', 'Frame:1'], ['f%d' % i, 'Leg %d:1' % i]] for i in range(2)] + \
    [[['c', 'Cover:1']], [['c', 'Cover:1']]]
BOM = [{'names': ['Gantry'], 'sub': True, 'item': 1}, {'names': ['Frame'], 'sub': True, 'item': 2}, {'names': ['Cover'], 'item': 3, 'qty': 1}]


def _ex(**moves):
    """A view's record: {'s1': up} moves solid 1 up that far."""
    paths = {k[1:]: [[0.0, 0.0, float(v)]] for k, v in moves.items() if v}
    return {'variant': 'all', 'shown': None, 'hidden': [], 'edited': {}, 'picks': {}, 'pick_names': {}, 'paths': paths,
            'moves': {k: list(v[0]) for k, v in paths.items()}}


def _items(ex):
    return [p['item'] for p in split(ex, pieces(BOM, TREE))]


def test_the_check_names_every_row_a_view_takes_apart():
    assert _items(_ex()) == [] and _items(_ex(s0=90, s1=90, s2=90, s5=40, s6=40)) == []
    assert _items(_ex(s0=90, s1=90)) == [1]                                 # one beam stays behind
    assert _items(_ex(s0=90, s1=90, s2=90, s4=20, s6=1)) == [2, 3]
    ex = _ex(s0=90, s1=90)
    ex['hidden'] = [2]
    assert _items(ex) == []                                                 # not drawn, so not apart
    ex = dict(_ex(s1=10, s2=20), shown=[0, 1, 2])
    assert _items(ex) == [1] and inside_of(ex, pieces(BOM, TREE))['item'] == 1      # the gantry's own view on its parent's drawing
    assert inside_of(_ex(), pieces(BOM, TREE)) is None and inside_of(dict(ex, shown=[0, 3]), pieces(BOM, TREE)) is None


def test_a_row_taken_apart_goes_where_the_part_the_engineer_moved_went():
    whole, sizes = pieces(BOM, TREE), [5.0, 9.0, 1.0, 3.0, 3.0, 2.0, 1.0]
    ex = _ex(s0=10, s1=20, s2=30, s4=20)
    ex['edited'], ex['picks'], ex['pick_names'] = {'2': 'Beam 2'}, {'2': False}, {'2': 'Beam 2'}
    assert in_one(ex, whole, sizes) and split(ex, whole) == []
    assert [ex['moves'][str(i)][2] for i in range(3)] == [30.0] * 3 and ex['picks'] == {'0': False, '1': False, '2': False}
    assert sorted(ex['edited']) == ['0', '1', '2']
    assert '3' not in ex['moves'] and '4' not in ex['moves']                 # the frame: its first part's, of two as large
    assert not in_one(ex, whole, sizes)                                      # nothing left to do
    ex = _ex(s0=10, s1=10, s2=10)
    ex['hidden'], ex['hidden_names'] = [1, 5, 6], {'1': 'Beam 1', '5': 'Cover', '6': 'Cover'}
    assert in_one(ex, whole, sizes) and ex['hidden'] == [5, 6] and sorted(ex['hidden_names']) == ['5', '6']


@pytest.fixture
def ses(tree_step, tmp_path, monkeypatch):  # noqa: F811
    """The machine's drawing with its frame as one row, its exploded view on the sheet."""
    planner = tmp_path / 'explode-planner.js'
    planner.write_text('// test stand-in\n')
    monkeypatch.setenv('SRDP_EXPLODE_PLANNER', str(planner))
    monkeypatch.setenv('SRDP_CACHE', str(tmp_path / 'cache'))
    made = _older(tree_step, tmp_path, monkeypatch)
    made.command('take_bom')
    made.doc['properties']['first_explode'] = True
    made.explode.start(wait=True)
    made.command('explode_plan', _parts_plan(made))
    return made


def _apart(ses):
    """The view as an older version left it: the frame's leg pulled out."""
    ex = _exploded(ses)[0]['explode']
    ex['moves']['1'], ex['paths']['1'] = [0, 0, 40.0], [[0, 0, 40.0]]


def _said(ses):
    return [c for c in ses.scene()['sheet_checks'] if 'takes apart' in c['text'] or 'shows the inside' in c['text']]


def test_a_view_that_takes_a_row_apart_is_in_checks_stops_the_vault_and_rebuild_puts_it_right(ses):
    assert _said(ses) == [] and ses.explode.stops(ses.doc) == []
    _apart(ses)
    before = json.dumps(ses.doc, sort_keys=True)
    line, = _said(ses)
    assert line['id'] == _exploded(ses)[0]['id'] and line['rebuild'] and line['text'].endswith('one row of the parts list: click Rebuild')
    with pytest.raises(ValueError, match='Not saved to the vault: .*takes apart'):
        ses._save_to_vault({})
    assert any('takes apart' in t for t in ses.vault_panel()['blocked'])
    ses.explode.start(wait=True)
    ses.command('explode_plan', _parts_plan(ses))                   # opened again: no update changes a saved drawing (ADR-330)
    assert ses.scene()['explode']['stale'] == [] and json.dumps(ses.doc, sort_keys=True) == before
    steps = len(ses.undo_stack)
    assert ses.catch_up()                                           # Rebuild with nothing new in the model
    assert _said(ses) == [] and _exploded(ses)[0]['explode']['moves']['1'] == [0, 0, 0] and len(ses.undo_stack) == steps + 1
    assert ses.catch_up() == ''
    ses.command('undo')
    assert json.dumps(ses.doc, sort_keys=True) == before


def test_the_engineers_own_steps_cannot_take_a_row_apart(ses):
    view = _exploded(ses)[0]
    data = ses.command('explode_editor_data', {'id': view['id']})
    frame, = data['rows']                                           # what the 3D window picks, lists and moves as one
    assert frame['parts'] == ['p0', 'p1', 'p2', 'p3'] and frame['name'].split(' ', 1)[0].isdigit()
    paths = dict(data['paths'], **{'1': [[0, 55.0, 0]]})
    for more in ({'id': view['id']}, {'id': view['id'], 'new_state': 'Mine'}):      # on the view, and as a saved explode state
        ses.command('set_explode_steps', dict(more, paths=paths, edited={'1': 'Leg'}, lines={'simple': [], 'all': []}))
        ex = _exploded(ses)[0]['explode']
        assert [ex['moves'][str(i)] for i in range(4)] == [[0, 55.0, 0]] * 4 and _said(ses) == []
    assert ses.doc['properties']['explode_states'][0]['explode']['moves']['0'] == [0, 55.0, 0]


def test_the_inside_of_a_row_is_not_for_this_drawing(ses):
    _apart(ses)
    view = _exploded(ses)[0]
    view['explode'].update(shown=[0, 1, 2, 3], variant='g:frame')
    line, = _said(ses)
    assert "own drawing" in line['text'] and not line['rebuild']
    with pytest.raises(ValueError, match='own drawing'):
        ses.command('explode_editor_data', {'id': view['id']})
    ses.command('delete_view', {'id': view['id']})
    assert _said(ses) == [] and ses.explode.stops(ses.doc) == []
