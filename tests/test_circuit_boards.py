"""ADR-383, handbuilt-cad DRAWING-RULES 16f: a circuit board in an assembly drawing is a plain board with its few main parts, never every
component. Only the drawing changes, and every solid keeps its number."""
import os
import sys

import numpy as np
import pytest

pytest.importorskip('OCP')
pytest.importorskip('vtk')
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

import circuit_boards as cb  # noqa: E402
from sheet2d.project import _basis  # noqa: E402
from vieweng import boards, xq  # noqa: E402
from vieweng.explode_copy import solids_of  # noqa: E402

PCB = 'CONTROL PCB, ASSEMBLED'


@pytest.fixture(autouse=True)
def own_cache(tmp_path, monkeypatch):
    monkeypatch.setenv('SRDP_CACHE', str(tmp_path / 'cache'))


def _step(tmp_path, *rows):
    return cb.write(str(tmp_path / 'a.step'), *rows)


def _main(step, k=0):
    return sorted(n for n, _why in boards.report(step)[k]['main'])


def _size(solid):
    lo, hi = boards._box(solid)
    return [round(float(v), 3) for v in hi - lo]


def _drawn(step):
    """{name: size} of the solids that are drawn."""
    solids, names, _tree = solids_of(step)
    return {n.split(':')[0]: _size(s) for s, n in zip(solids, names) if max(_size(s)) > 0.1}


def test_a_plain_board_with_its_main_parts(tmp_path):
    step = _step(tmp_path, (PCB, cb.parts()))
    raw = xq._solid_list(xq._solids(xq._raw_shape(step)[0]))
    row, = boards.report(step)
    assert _main(step) == ['J7', 'K1', 'PLUG'] and row['left_out'] == 41
    assert row['drawn'] == 'rectangle' and row['holes'] == 4                # the via is not a screw hole
    assert _drawn(step) == {'Base': [130, 90, 8], 'Board': [100, 60, 1.6], 'K1': [15, 15, 16], 'PLUG': [9, 10, 6], 'J7': [12, 5, 8]}
    solids = solids_of(step)[0]
    assert len(solids) == len(raw) == 46 and solids[0].IsSame(raw[0]) is False and _size(solids[42]) == _size(raw[42])     # each keeps its number
    assert len(xq._solid_list(xq._read_step(step)[0])) == 46


def test_a_turned_board_reads_the_same_and_the_assembly_keeps_its_size(tmp_path):
    rows = [(n, cb.moved(s, 30, 40, 50, 0.7)) for n, s in cb.parts()]
    step = _step(tmp_path, (PCB, rows))
    assert _main(step) == ['J7', 'K1', 'PLUG'] and boards.report(step)[0]['holes'] == 4
    was, now = boards._box(xq._raw_shape(step)[0]), boards._box(xq.load_shape(step)[0])
    assert max(abs(was[0] - now[0]).max(), abs(was[1] - now[1]).max()) < 1e-3


def test_bodies_with_no_names_go_by_place_and_height(tmp_path):
    from OCP.BRep import BRep_Builder
    from OCP.TopoDS import TopoDS_Compound
    b, c = BRep_Builder(), TopoDS_Compound()
    b.MakeCompound(c)
    for _n, s in cb.parts():
        b.Add(c, s)
    row, = boards.report(_step(tmp_path, (PCB, c)))
    assert sorted(why for _n, why in row['main']) == ["at the board's edge", 'sets the height'] and row['left_out'] == 42


def test_a_part_that_touches_another_part_shows_and_a_pad_does_not_count(tmp_path):
    assert 'U1' in _main(_step(tmp_path, (PCB, cb.parts()), ('HEAT SINK', cb.box(10, 0, 3, 8, 8, 5))))
    chips = [('Q%d' % i, cb.box(20 + 7 * (i % 3), 7 + 7 * (i // 3), 1.6, 6, 6, 1.4)) for i in range(6)]
    other = tmp_path / 'pad'
    other.mkdir()
    assert _main(_step(other, (PCB, cb.parts(extra=chips)), ('GAP PAD', cb.box(27, 10.5, 3, 22, 15, 1)))) == ['J7', 'K1', 'PLUG']


def test_a_board_that_is_no_rectangle_keeps_its_outline(tmp_path):
    step = _step(tmp_path, (PCB, cb.parts(notch=True)))
    assert boards.report(step)[0]['drawn'] == 'own outline'
    solids, names, _t = solids_of(step)
    board = next(s for s, n in zip(solids, names) if n.startswith('Board'))
    assert boards._volume(board) == pytest.approx((100 * 60 - 50.25 * 30.25 - 3 * 3.14159 * 1.6 ** 2) * 1.6, rel=2e-3)
    assert boards._box(board)[0][2] == pytest.approx(0, abs=1e-6)


def test_two_copies_show_the_same_parts(tmp_path):
    up = [(n, cb.moved(s, 0, 0, 40)) for n, s in cb.parts()]
    step = _step(tmp_path, (PCB, cb.parts()), (PCB, up), ('CLIP', cb.box(10, 0, 43, 8, 8, 5)))
    assert _main(step) == ['J7', 'K1', 'PLUG', 'U1']
    solids, names, _t = solids_of(step)
    assert sum(n.startswith('U1') and max(_size(s)) > 1 for s, n in zip(solids, names)) == 2


def test_what_sets_the_overall_size_stays(tmp_path):
    step = _step(tmp_path, (PCB, cb.parts(extra=[('C9', cb.box(0, 45.1, 1.6, 1.6, 0.8, 0.5))])))
    assert 'C9' in _main(step)


@pytest.mark.parametrize('name,shape', [('PCB STANDOFF', cb.box(0, 0, 0, 6, 6, 10)), ('BRACKET', cb.box(0, 0, 0, 60, 60, 2)), ('PCB, BARE', cb.box(0, 0, 0, 100, 60, 1.6))])
def test_other_parts_are_left_alone(tmp_path, name, shape):
    step = _step(tmp_path, (name, shape))
    assert boards.report(step) == [] and xq.drawn_hash(step) == xq._hash(step)


def test_the_boards_own_drawing_shows_every_part(tmp_path):
    from thread_parts import write_tree
    flat, inside = str(tmp_path / 'flat.step'), str(tmp_path / 'in.step')
    write_tree(flat, cb.parts())
    write_tree(inside, [(PCB, cb.parts())])         # the design's own component round all of it
    assert xq.drawn_hash(flat) == xq._hash(flat) and xq.drawn_hash(inside) == xq._hash(inside)


@pytest.mark.parametrize('view', ['top', 'trimetric'])
def test_every_small_part_is_drawn_with_all_its_sides(tmp_path, view):
    """A part of 1.6 x 0.8 mm is drawn as its outline: the two sides on its left and below were taken for lines inside it and left out."""
    from thread_parts import write_tree
    step = str(tmp_path / 'board.step')
    write_tree(step, cb.parts())
    drawn = xq._render(step, [view], 1)[0]
    drawn = drawn.get('views', drawn)[view]
    runs = [np.array(ln['pts'], float) for ln in drawn['lines'] if ln['kind'] == 'poly' and ln['style'] == 'vis']
    a, b = np.concatenate([r[:-1] for r in runs]), np.concatenate([r[1:] for r in runs])
    _toward, right, up = _basis(view)
    missing = []
    for i in range(40):
        x, y = -38 + 4 * (i % 20), -14 - 4 * (i // 20)
        box = np.array([(x + dx, y + dy, z) for dx in (-.8, .8) for dy in (-.4, .4) for z in (1.6, 2.1)])
        flat = np.c_[box @ right, box @ up]
        for p, q in ((flat[j], flat[k]) for j in range(8) for k in range(j) if (abs(box[j] - box[k]) > 1e-6).sum() == 1):
            side = (q - p)[0] * (flat - p)[:, 1] - (q - p)[1] * (flat - p)[:, 0]
            if np.hypot(*(q - p)) < 1e-6 or side.min() < -1e-6 < 1e-6 < side.max():
                continue            # seen end on, or inside the outline
            mid, d = (p + q) / 2, b - a
            t = np.clip(((mid - a) * d).sum(1) / np.maximum((d * d).sum(1), 1e-12), 0, 1)
            if np.hypot(*(a + d * t[:, None] - mid).T).min() > .02:
                missing.append((i, tuple(mid.round(2))))
    assert not missing


def test_the_parts_list_and_the_engineer_say_it_too(tmp_path):
    step = _step(tmp_path, ('SR-1042', cb.parts()), ('Post', cb.box(60, 40, -12, 5, 5, 60)))
    assert boards.report(step) == []
    rows = [{'names': ['SR-1042', 'Board'], 'desc': 'Control circuit board'}, {'names': ['Base'], 'desc': 'Base'}]
    assert boards.tell(step, rows) and not boards.tell(step, rows)
    assert _main(step) == ['J7', 'K1', 'PLUG']
    seen = {xq.drawn_hash(step)}
    for asked, main, unknown in (('U1, j7, U9', ['J7', 'U1'], ['U9']), ('none', [], [])):
        assert boards.tell(step, rows, {'sr-1042': asked})
        assert _main(step) == main and boards.report(step)[0]['unknown'] == unknown
        seen.add(xq.drawn_hash(step))
    boards.tell(step, rows, {'sr-1042': 'all'})
    assert boards.report(step)[0]['drawn'] == 'as modeled' and xq.drawn_hash(step) == xq._hash(step) and len(seen) == 3


def test_no_view_draws_what_is_left_out(tmp_path):
    """The specks that stand for the parts left out are in no view, dashed lines included, and the board is a rectangle."""
    from sheet2d.viewsheet import project_display
    step = _step(tmp_path, (PCB, cb.parts()))
    for style in ('visible', 'hidden_dashed', 'wireframe'):
        view = project_display(step, 'top', {'style': style, 'quality': 'high', 'w': 100, 'h': 100})
        pts = [[p for p in ln.get('pts') or []] for ln in view['lines']]
        tiny = [p for p in pts if p and max(max(q[k] for q in p) - min(q[k] for q in p) for k in (0, 1)) < 0.05]
        assert not tiny
        small = [p for p in pts if p and all(-39 <= q[0] <= 39 and -19 <= q[1] <= -13 for q in p)]
        assert not small            # the 40 resistors


def _lines(ses, vid='v_front'):
    from sheet2d.viewsheet import view_geometry
    el = next(e for s in ses.doc['sheets'] for e in s['elements'] if e['id'] == vid)
    return len(view_geometry(el['geom'])['lines'])


def test_the_editor_takes_other_parts_in_one_step_and_undo_brings_the_first_ones_back(tmp_path):
    from drawing_editor.session import Session
    from sheet2d.commands import execute
    from sheet2d.viewsheet import build_step_sheet
    step = _step(tmp_path, (PCB, cb.parts()), ('Cover', cb.box(0, 0, 30, 130, 90, 5)))
    rows = [{'names': [n], 'component_name': n, 'part_number': 'P-%d' % k, 'description': n, 'qty': 1} for k, n in enumerate(('Base', PCB, 'Cover'))]
    boards.tell(step, rows)
    doc, _r = build_step_sheet(step, 'BOX')
    doc = execute(doc, 'bom_from_components', {'sheet': 's1', 'components': rows, 'replace': True, 'anchor': 'above_title'})['document']
    boards.stamp(doc, step)
    ses = Session(doc, step=step)
    key = {r['desc']: r['key'] for r in ses.doc['bom']}
    ses.command('select_bom_row', {'key': key['Base']})
    assert ses.scene()['board'] is None
    with pytest.raises(ValueError):
        ses.command('set_board_parts', {'parts': 'U1'})
    ses.command('select_bom_row', {'key': key[PCB]})
    box = ses.scene()['board']
    assert (box['typed'], sorted(box['main']), box['shown'], box['left_out']) == ('', ['J7', 'K1', 'PLUG'], 3, 41)
    ses.explode.wait(120)
    first, steps, planned_for = _lines(ses), len(ses.undo_stack), ses.explode.version
    with pytest.raises(ValueError, match=r'called U9\. Its parts: .*U1.*R0'):
        ses.command('set_board_parts', {'parts': 'U1, U9'})
    assert _lines(ses) == first and len(ses.undo_stack) == steps and ses.scene()['board']['typed'] == ''
    assert ses.command('set_board_parts', {'parts': 'all'})
    assert _lines(ses) > first and len(ses.undo_stack) == steps + 1 and not ses.boards_late()
    assert ses.scene()['board']['typed'] == 'all'
    ses.explode.wait(120)
    ses.command('explode_plan', {'error': 'the model copy is not ready', 'version': planned_for})
    assert ses.explode.state == 'ready'     # the page's answer for the copy before this one
    ses.command('undo')
    assert _lines(ses) == first and ses.scene()['board']['typed'] == '' and not ses.boards_late()
    ses.command('redo')
    assert _lines(ses) > first and ses.scene()['board']['typed'] == 'all'
    ses.doc['properties']['boards'] = {}
    ses._tell_boards()
    assert ses.boards_late() and any('circuit board' in c for c in ses.scene()['model_checks'])
    ses.catch_up()
    assert _lines(ses) == first and not ses.boards_late()
