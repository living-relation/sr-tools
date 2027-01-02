"""Blind holes and pockets of a bent part on its flat pattern (handbuilt-cad DRAWING-RULES 81b, ADR-396): the blank carries each in the face it is
cut from. One in the face the flat pattern shows is sized there with its depth; one in the other face in a view of that face, beside the flat
pattern or on a sheet of its own."""
import pytest

pytest.importorskip('OCP')

from OCP.BRepPrimAPI import BRepPrimAPI_MakeCylinder  # noqa: E402
from OCP.gp import gp_Ax2, gp_Dir, gp_Pnt  # noqa: E402

import bent_parts as B  # noqa: E402
from vieweng.features3d import model_features  # noqa: E402
from vieweng.unfold import unfold  # noqa: E402


def _rod(at, way, r, h):
    return BRepPrimAPI_MakeCylinder(gp_Ax2(gp_Pnt(*at), gp_Dir(*way)), r, h).Shape()


HOLES = [B.drill(x, y, 2.5) for x in (15, 65) for y in (8, 32)]
FAR = 80 + B.R + B.T            # where the outside of the upright flange of `_angle` stands
CUT = {'outer': _rod((FAR - .8, 20, 25), (1, 0, 0), 4, 5), 'inner': _rod((FAR - B.T + .8, 20, 25), (-1, 0, 0), 4, 5),
       'under': _rod((40, 20, .8), (0, 0, -1), 4, 5), 'above': _rod((40, 20, B.T - .8), (0, 0, 1), 4, 5), 'rect': B.box(30, 15, B.T - .8, 20, 10, 5)}


def _angle(*tools):
    return B.cut(B.strip([80, 90, 40]), *tools, *HOLES)


def _circle(q):
    return (len(q['loop']) == 1 and q['loop'][0]['kind'] == 'circle') or None


@pytest.mark.parametrize('name, near', [('outer', False), ('inner', True), ('under', False), ('above', True), ('rect', True)])
def test_the_blank_carries_a_pocket_in_the_face_it_is_cut_from(name, near):
    got, plain = unfold(_angle(CUT[name]), B.K), unfold(_angle(), B.K)
    assert got['warnings'] == [] and plain['pockets'] == []
    assert [(q['near'], q['depth'], bool(_circle(q))) for q in got['pockets']] == [(near, pytest.approx(.8), name != 'rect')]
    at = lambda u: sorted(u['loops'], key=lambda lp: (not lp['outer'], str(lp['edges'])))
    assert at(got) == at(plain) and got['t'] == pytest.approx(B.T)          # it goes through nothing


def test_a_pocket_right_behind_the_middle_of_a_face_does_not_change_the_thickness():
    big = B.box(5, 12, -1, 70, 16, 1.8)
    got = unfold(_angle(big), B.K)
    assert got['t'] == pytest.approx(B.T) and [(q['near'], q['depth']) for q in got['pockets']] == [(False, pytest.approx(.8))]


def test_an_opening_at_an_edge_or_a_hole_is_no_pocket_and_is_listed():
    for tool in (B.box(-5, 15, B.T - .8, 20, 10, 5), B.box(13, 5, B.T - .8, 20, 10, 5)):
        got = unfold(_angle(tool), B.K)
        assert got['pockets'] == [] and len(got['warnings']) == len(got['odd']) == 1


# ---------------------------------------------------------------- the sheets
from sheet2d import flatsheet as FS  # noqa: E402
from sheet2d import sheetmetal as SM  # noqa: E402
from sheet2d.commands import execute  # noqa: E402
from sheet2d.render import render_sheets  # noqa: E402
from test_flat_hole_callouts import _over, _turned  # noqa: E402
from test_formed_views import D, callouts, drawn, lines  # noqa: E402

POCKET = '⌀8 ↧ 0.8'
WIDE = B.strip([30, 90, 60, 90, 30], w=90)           # a blank that leaves room beside it at its scale
UP = _rod((12, 20, B.T - .8), (0, 0, 1), 4, 5)      # in the face the flat pattern of WIDE does not show


def _blank(part, change=lambda flat: flat):
    return change({k: v for k, v in unfold(part, B.K).items() if k in ('loops', 'bends')})


def _words(doc):
    """{sheet id: its words}"""
    d = D(doc)
    return {s['id']: [it[3] for it in page.items if it[0] == 'tx'] for s, page in zip(d.sheets, render_sheets(d))}


def _here(words, sheet):
    return ' | '.join(str(w) for w in words[sheet])


def _views(doc):
    return {e['id']: (s, e) for s in doc['sheets'] for e in s['elements'] if e['type'] == 'view'}


@pytest.mark.parametrize('change', (None, lambda f: f, _turned))
def test_one_in_the_shown_face_is_sized_there_with_its_depth_and_nowhere_else(tmp_path, change):
    part = _angle(CUT['inner'])
    doc, _step = drawn(tmp_path, part, _blank(part, change) if change else None)
    got, st = _words(doc), SM.state(doc['properties'])
    assert st['other'] is None and len(st['blank']['holes']) == 5 and len(st['through']['holes']) == 4
    assert POCKET in _here(got, 'flat') and '4X ⌀5 THRU' in _here(got, 'flat') and '⌀8 THRU' not in _here(got, 'flat') and 'flat_other' not in got
    assert callouts(doc) == [] and not any('↧' in _here(got, s) for s in got if s != 'flat')
    assert SM.differences(st) == [] and not lines(doc, 'no size') and not lines(doc, 'no callout')


def test_fusions_flat_pattern_from_the_other_side_turns_the_faces(tmp_path):
    part = _angle(CUT['outer'])
    doc, _step = drawn(tmp_path, part, _blank(part, _over))
    assert POCKET in _here(_words(doc), 'flat') and SM.state(doc['properties'])['other'] is None


def test_one_in_the_other_face_gets_a_view_of_that_face_on_a_sheet_of_its_own_where_the_flat_pattern_leaves_no_room(tmp_path):
    doc, _step = drawn(tmp_path, _angle(CUT['outer'], CUT['under']))
    got = _words(doc)
    flat, other = _here(got, 'flat'), _here(got, 'flat_other')
    no = [s['id'] for s in doc['sheets']].index('flat') + 1
    assert '↧' not in flat and '2 FEATURES CUT FROM THE OTHER FACE ARE SIZED ON SHEET %d.' % (no + 1) in flat.replace(' | ', ' ')
    assert all(w in got['flat_other'] for w in ('FLAT PATTERN, OTHER FACE', '(BLANK TURNED OVER, LEFT TO RIGHT)', '0,0', '105.6', '40', '2X 20', 'B1'))
    assert '2X ' + POCKET in other and 'THRU' not in other and 'ALL OTHER SIZES: SHEET %d.' % no in other.replace('\n', ' ')
    assert callouts(doc) == [] and not any('↧' in _here(got, s) for s in got if s != 'flat_other')        # and no formed view from below for it


def test_its_places_read_below_and_on_the_right_from_the_same_corner(tmp_path):
    st = SM.state(drawn(tmp_path, _angle(CUT['outer'], CUT['under']))[0]['properties'])
    wide, (across, up) = st['blank']['w'], FS._other_rows(st['other'], 1.0)
    assert [round(r['say'], 2) for r in across] == [pytest.approx(105.58, abs=.02), 40.0, 0.0] and all(r['v'] == pytest.approx(wide - r['say'], abs=.001) for r in across)
    assert [(r['say'], r['n'], r['far']) for r in up] == [(0.0, 1, True), (20.0, 2, True)] and not any(r['far'] for r in across)
    assert {b['dir'] for b in st['bends']} != {b['dir'] for b in st['other']['bends']}


def test_it_stands_beside_the_flat_pattern_when_both_fit_with_the_tables_under_it(tmp_path):
    from drawing_editor.sheetchecks import drafting
    doc, _step = drawn(tmp_path, B.cut(WIDE, UP, B.drill(20, 45, 3)))
    (sheet, flat), (on, other) = _views(doc)['v_flat'], _views(doc)['v_flat_other']
    assert on is sheet and other['x'] > flat['x'] + flat['w'] and other['y'] == flat['y'] and (other['w'], other['h']) == (flat['w'], flat['h'])
    got = _here(_words(doc), 'flat')
    assert POCKET in got and 'FLAT PATTERN, OTHER FACE' in got and 'CUT FROM THE OTHER FACE' not in got
    d = D(doc)
    top = FS.table_top(next(s for s in d.sheets if s['id'] == 'flat'), SM.state(d.properties))
    assert top < other['y'] and not [c for c in drafting(d) if 'table' in c['text'] or 'stands on the part' in c['text']]


def test_the_engineer_moves_it_and_it_stays(tmp_path):
    doc, step = drawn(tmp_path, B.cut(WIDE, UP, B.drill(20, 45, 3)))
    was = _views(doc)['v_flat_other'][1]
    moved = execute(doc, 'move_view', {'sheet': 'flat', 'id': 'v_flat_other', 'x': was['x'] + 9, 'y': was['y'] - 4})['document']
    at = [(round(v['x'], 3), round(v['y'], 3)) for v in (_views(doc)['v_flat_other'][1], _views(moved)['v_flat_other'][1])]
    assert at[1] == (pytest.approx(at[0][0] + 9), pytest.approx(at[0][1] - 4))
    again = execute(moved, 'sheet_metal', {'key': 'cut', 'value': 'punch'})['document']
    assert _views(again)['v_flat_other'][1] == _views(moved)['v_flat_other'][1]


def test_a_model_that_loses_the_pocket_loses_the_view(tmp_path):
    from test_unfold import _step
    doc, _s = drawn(tmp_path, _angle(CUT['outer']))
    after = execute(doc, 'sheet_metal', {'step': _step(tmp_path, _angle(), 'plain.step'), 'unfold_again': True})['document']
    assert 'v_flat_other' in _views(doc) and 'v_flat_other' not in _views(after) and 'flat_other' not in [s['id'] for s in after['sheets']]


def test_other_shapes_are_placed_by_their_sides_and_give_their_depth(tmp_path):
    """With rounded corners the depth goes with the radius, with sharp ones it stands alone."""
    sharp = _here(_words(drawn(tmp_path, _angle(CUT['rect']))[0]), 'flat')
    assert all(' %s ' % v in ' %s ' % sharp for v in ('30', '50', '15', '25', '↧ 0.8')) and 'CUTOUT THRU' not in sharp
    r, x, y, w, h, z = 2.0, 30, 12, 20, 14, B.T - .8
    soft = B.join(B.box(x + r, y, z, w - 2 * r, h, 5), B.box(x, y + r, z, w, h - 2 * r, 5), *[
        B.drill(a, b, r, z, 5) for a in (x + r, x + w - r) for b in (y + r, y + h - r)])
    assert '4X R2 ↧ 0.8' in _here(_words(drawn(tmp_path, _angle(soft), name='soft')[0]), 'flat')
    slot = B.join(B.box(34, 16, z, 12, 8, 5), B.drill(34, 20, 4, z, 5), B.drill(46, 20, 4, z, 5))
    doc, _step = drawn(tmp_path, _angle(slot), name='slot')
    got = _words(doc)
    assert '2X R4 ↧ 0.8' in _here(got, 'flat') and not any('R4' in _here(got, s) for s in got if s != 'flat')


def test_what_the_engineer_types_on_it_prints_there_and_not_on_a_through_hole_of_the_size(tmp_path):
    doc, _step = drawn(tmp_path, _angle(CUT['outer'], B.drill(40, 20, 4)))
    el = next(e for s in doc['sheets'] for e in s['elements'] if e.get('part') == 'other')
    el['own'] = [{'k': 'hole', 'p': [8.0, 0.0, .8], 'tol': {'kind': 'pm', 'value': .05}}]
    st = SM.state(doc['properties'])
    (_l, text, _c), = FS.hole_groups(st['other'], el, doc['properties'])
    assert text.startswith('⌀8') and '±' in text and '↧ 0.8' in text
    assert FS.hole_key(8.0, {'dia': 8.0, 'depth': .8, 'through': False}) == (8.0, 0.0, .8) and FS.hole_key(8.0, {'dia': 8.0, 'through': True}) == (8.0,)


def test_a_pocket_with_no_flat_floor_is_listed_and_a_drill_point_keeps_its_callout_on_the_formed_views(tmp_path):
    part = _angle(B.sink(40, 20, 0.001, 4, B.T - 1, 1.0))
    doc, _step = drawn(tmp_path, part, _blank(part))
    assert [w for w in SM.warnings(doc['properties']) if 'cut back more than the other at X 40, Y 20' in w]
    part = _angle(_rod((40, 20, B.T - .6), (0, 0, 1), 2, 5), B.sink(40, 20, 0.001, 2, B.T - 1.1, .5))
    doc, _step = drawn(tmp_path, part, _blank(part), name='point')
    assert any('↧' in c for c in callouts(doc)) and not [w for w in SM.warnings(doc['properties']) if 'cut back' in w]
