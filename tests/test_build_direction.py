"""A 3D print's tolerance block per print method, with width and length apart from height, and the arrow of its build direction
(ADR-385, handbuilt-cad DRAWING-RULES 58c)."""
import pytest

from sheet2d import annotate as A
from sheet2d import builddir as B
from sheet2d import draftcheck
from sheet2d import processes as P
from sheet2d.commands import execute
from sheet2d.model import DrawingDocument
from sheet2d.render import render_sheets
from test_part_dimensions import _drawing

ROWS = {        # method: inch XY, inch Z, mm XY, mm Z, as handbuilt-cad's locked table has them
    'mjf': ((.1, .02, .012), (.1, .02, .012), (.5, .4, .3), (.5, .4, .3)),        # the same in every direction (ADR-395)
    'sls': ((.1, .02, .012), (.1, .04, .035), (.5, .4, .3), (2.0, 1.0, .89)),
    'sla': ((.1, .02, .012), (.1, .03, .025), (.5, .4, .3), (2.0, .8, .64)),
    'fdm': ((.1, .03, .020), (.1, .04, .035), (1.0, .8, .5), (2.0, 1.0, .89)),
    '3d printed': ((.1, .03, .020), (.1, .04, .035), (1.0, .8, .5), (2.0, 1.0, .89))}


def D(doc):
    return DrawingDocument.from_dict(doc)


def do(doc, command, **args):
    return execute(doc, command, args)['document']


def print_part(tag, note='SLS, PA12'):
    return do(_drawing(tag), 'set_process', text=note)


def marks(doc):
    return [(s['id'], el) for s in doc['sheets'] for el in s['elements'] if el['type'] == 'build_mark']


def words(doc):
    return [[it[3] for it in sh.items if it[0] == 'tx'] for sh in render_sheets(D(doc))]


@pytest.mark.parametrize('method', sorted(ROWS))
def test_each_print_method_has_its_two_sets(method):
    xy_in, z_in, xy_mm, z_mm = ROWS[method]
    assert P.dec_rows(method, axis='xy') == pytest.approx(xy_in) and P.dec_rows(method) == pytest.approx(z_in)
    assert P.mm_rows(method, axis='xy') == xy_mm and P.mm_rows(method) == z_mm


def test_a_named_method_wins_over_the_plain_word_and_other_steps_loosen_both():
    assert P.print_keys('PROCESS: MJF, PA12') == ['mjf'] and P.print_keys('3D PRINTED') == ['printed'] and P.print_keys('CNC MILLED') == []
    assert P.dec_rows('MJF, PA12, WELDED SHEET METAL', axis='xy') == pytest.approx((.1, .06, .030))
    assert P.mm_rows('MJF, PA12', axis='xy') == (.5, .4, .3) and P.mm_rows('SLS', 'NYLON') == (1.0, .6, .42)       # nylon has its own (ADR-390)
    assert P.dec_rows('FDM, CNC MILLED', axis='xy') == pytest.approx((.1, .03, .020))


@pytest.mark.parametrize('units', ['in', 'mm'])
@pytest.mark.parametrize('note', ['SLS', 'SLA', 'FDM', '3D PRINTED', 'SLS, LASER ENGRAVED'])
def test_the_block_has_two_columns_only_with_a_direction(units, note):
    from sheet2d.canvas import TOL_H, tol_height, tol_lines
    from sheet2d.font import text_width_mm
    one = A.block_text({'units': units, 'process': note})
    two = A.block_text({'units': units, 'process': note, 'build_direction': '+Z'})
    a, b = one.split('\n'), two.split('\n')
    assert b[1].split() == ['TOLERANCES:', 'XY', 'Z'] and len(a) == len(b)
    assert [r.split()[-1] for r in b[2:5]] == [r.split()[-1] for r in a[2:5]] and all(r.count('\u00b1') == 1 for r in a[2:5])
    starts = [text_width_mm(r[:r.rindex('\u00b1')], 1.0) for r in b[2:5]]
    assert max(starts) - min(starts) < 0.5                      # one column, in the sheet's font
    assert tol_lines(two) == b and tol_height(two) == TOL_H     # and it fits the box as written


def test_the_editor_keeps_the_spaces_between_the_columns():
    from pathlib import Path
    page = Path(B.__file__).parents[1] / 'drawing_editor' / 'static' / 'index.html'
    assert '#sheet svg text { white-space: pre; }' in page.read_text(encoding='utf-8')


def test_a_part_that_is_not_printed_or_has_its_own_block_gets_one_column():
    for more in ({'process': 'CNC MILLED'}, {'process': 'MJF'}, {'process': 'SLS', 'tol_tiers': [{'decimals': 2, 'value': .01}]}, {'process': 'SLS', 'tol': 'MINE'}):
        props = dict({'units': 'in', 'build_direction': '+Z'}, **more)
        assert A.block_text(props) == A.block_text({k: v for k, v in props.items() if k != 'build_direction'})


def test_a_tolerance_equal_to_one_column_still_prints():
    """The block then gives no one value for that size, so leaving the engineer's own away would change what it says."""
    pm = {'kind': 'pm', 'value': .035}
    own = {'units': 'in', 'process': 'SLS', 'build_direction': '+Z'}
    assert not A.tol_matches_block(pm, own, 3) and A.tol_matches_block({'kind': 'pm', 'value': .005}, {'units': 'in'}, 3)


@pytest.mark.parametrize('units', ['in', 'mm'])
def test_a_large_print_may_be_off_by_a_percent_of_its_size(units):
    block = lambda note, **more: A.block_text(dict({'units': units, 'process': note}, **more)).split('\n')
    for note, says in (('MJF', '0.3'), ('SLS, PA12', '0.3'), ('SLA', '0.3'), ('FDM', '0.5'), ('3D PRINTED', '0.5'), ('MJF, FDM', '0.5')):
        for more in ({}, {'build_direction': '+Z'}):
            assert block(note, **more)[5] == '  OR \u00b1%s%% OF SIZE IF LARGER' % says and 'ANGLES' in block(note, **more)[6]
    assert not any('OF SIZE' in row for row in block('CNC MILLED') + block('MJF', tol_tiers=[{'decimals': 2, 'value': .01}]))
    assert not A.tol_matches_block({'kind': 'pm', 'value': .012}, {'units': 'in', 'process': 'MJF'}, 3)        # an engineer's own always prints beside its size


def test_mjf_has_no_build_direction():
    with pytest.raises(ValueError, match='SLS, SLA or FDM'):
        execute(print_part('bd0', 'MJF, PA12'), 'set_build_direction', {'axis': '+Z'})


@pytest.mark.parametrize('axis, view, up', [('+Z', 'v_front', (0, 1)), ('-Z', 'v_front', (0, -1)), ('+X', 'v_front', (1, 0)), ('+Y', 'v_right', (1, 0))])
def test_the_arrow_stands_beside_a_view_that_sees_it_from_the_side(axis, view, up):
    from sheet2d.layoutcheck import element_box
    doc = do(print_part('bd1' + axis), 'set_build_direction', axis=axis)
    [(sheet, el)] = marks(doc)
    d = D(doc)
    assert (sheet, el['view']) == ('s1', view) and B.mark_of(d)[3] == up
    assert [sum('BUILD' in w for w in ws) for ws in words(doc)] == [1] + [0] * (len(doc['sheets']) - 1)       # sheet 1 only
    x0, y0, x1, y1 = element_box(d, next(e for e in d.sheets[0]['elements'] if e['type'] == 'build_mark'))
    for v in (e for e in doc['sheets'][0]['elements'] if e['type'] == 'view'):
        assert x1 < v['x'] or x0 > v['x'] + v['w'] or y1 < v['y'] or y0 > v['y'] + v['h']
    assert not B.problems(d)


def test_it_follows_its_view_is_dragged_and_goes_with_the_answer():
    doc = do(print_part('bd2'), 'set_build_direction', axis='z')
    assert doc['properties']['build_direction'] == '+Z'
    el = marks(doc)[0][1]
    doc = do(doc, 'move_build_mark', x=el['x'] + 5, y=el['y'] + 3)
    was = marks(doc)[0][1]
    assert (was['x'], was['y']) == pytest.approx((el['x'] + 5, el['y'] + 3))
    view = next(e for e in doc['sheets'][0]['elements'] if e['id'] == 'v_front')
    doc = do(doc, 'place_view', sheet='s1', id='v_front', x=view['x'] + 10, y=view['y'], w=view['w'], h=view['h'], geom=view['geom'], label='FRONT')
    assert marks(doc)[0][1]['x'] == pytest.approx(was['x'] + 10)
    milled = do(doc, 'set_process', text='CNC MILLED')
    assert not marks(milled) and milled['properties']['build_direction'] == '+Z'        # the answer waits, nothing of it prints
    assert 'XY' not in A.block_text(dict(milled['properties'], process='CNC MILLED'))
    gone = do(doc, 'set_build_direction', axis='')
    assert not marks(gone) and 'build_direction' not in gone['properties']


def test_when_its_view_goes_another_one_carries_it():
    doc = do(print_part('bd3'), 'set_build_direction', axis='+Z')
    doc['sheets'][0]['elements'] = [e for e in doc['sheets'][0]['elements'] if e['id'] != 'v_front']
    assert not any('BUILD' in w for w in words(doc)[0])
    assert marks(do(doc, 'set_slots', slot_style='radius'))[0][1]['view'] == 'v_right'


def test_only_the_engineer_gives_it_and_only_for_a_print():
    doc = print_part('bd4')
    assert 'build_direction' not in doc['properties'] and not marks(doc)
    with pytest.raises(ValueError, match='model axis'):
        execute(doc, 'set_build_direction', {'axis': 'up'})
    with pytest.raises(ValueError, match='SLS, SLA or FDM'):
        execute(print_part('bd5', 'CNC MILLED'), 'set_build_direction', {'axis': '+Z'})


def test_no_room_is_told_in_checks(monkeypatch):
    monkeypatch.setattr(B, '_spot', lambda grid, el, d: None)
    doc = do(print_part('bd6'), 'set_build_direction', axis='+Z')
    assert not marks(doc)
    assert B.ROOM in [line for line, _s, _e in draftcheck.problems(D(doc), lambda s, e: '')]


def test_the_sheet_tab_offers_it_for_a_print_only():
    from sheet2d.scene import build_scene
    doc = do(print_part('bd7'), 'set_build_direction', axis='-Y')
    here, other = build_scene(D(doc), 's1')['build'], build_scene(D(doc), 'dims')['build']
    assert here['axis'] == '-Y' and here['box'] and other['box'] is None
    assert build_scene(D(print_part('bd8', 'CNC MILLED')), 's1')['build'] is None


@pytest.mark.parametrize('command', ['drag_view', 'move_items'])
def test_it_follows_its_view_dragged_in_the_editor(command):
    """The page moves a view on another road than the engine's own command, and the arrow stayed behind (work Fusion, 2026-12-27)."""
    from drawing_editor import links
    from drawing_editor.session import Session
    ses = Session(links.ensure_links(do(print_part('bd9' + command), 'set_build_direction', axis='+Z')))
    was = marks(ses.doc)[0][1]
    view = {'id': 'v_front'} if command == 'drag_view' else {'ids': ['v_front']}
    ses.command(command, dict(view, dx=12, dy=10))
    now = marks(ses.doc)[0][1]
    assert (now['x'], now['y']) == pytest.approx((was['x'] + 12, was['y'] + 10))


@pytest.mark.parametrize('axis', B.AXES)
def test_the_arrow_and_its_words_stay_in_their_room(axis):
    from sheet2d.canvas import Sheet
    from sheet2d.font import text_width_mm
    doc = D(do(print_part('bd10' + axis), 'set_build_direction', axis=axis))
    el = next(e for e in doc.sheets[0]['elements'] if e['type'] == 'build_mark')
    x0, y0, x1, y1 = B.box(doc, el)
    sheet = Sheet()
    B.draw(sheet, doc, el)
    for _tx, x, _y, text, h, ha, _va, _rot, bold, *_ in [i for i in sheet.items if i[0] == 'tx']:
        w = max(text_width_mm(line, h, bold) for line in text.split('\n'))
        left = x if ha == 'left' else x - w
        assert x0 <= left and left + w <= x1, text
