"""Tolerance frames, datum symbols and surface finish symbols on a drawing (ADR-381, Daniel 2026-12-07, R4a)."""
import math

import pytest

from sheet2d import gdt, leads
from sheet2d.canvas import Sheet
from sheet2d.drawingdiff import compare
from sheet2d.model import DrawingDocument, document_warnings
from sheet2d.render import render_sheets
from test_anchored_dims import _el, _go, _plate, _sheet_pt

H = gdt.H


def _frame(**row):
    return {'what': 'frame', 'rows': [dict({'char': 'position', 'tol': '0.1', 'datums': ['A']}, **row)]}


def _words(doc):
    return [i[3] for i in render_sheets(DrawingDocument.from_dict(doc))[0].items if i[0] == 'tx']


def _place(doc, u, v, dx, dy, **args):
    ax, ay = _sheet_pt(doc, u, v)
    return _go(doc, 'place_gdt', sheet='s1', ax=ax, ay=ay, x=ax + dx, y=ay + dy, **args)


@pytest.mark.parametrize('char', list(gdt.CHARS))
def test_every_kind_of_tolerance_draws_inside_its_own_box_two_letters_high(char):
    row = {'char': char, 'tol': '0.1', 'datums': [] if char in gdt.FORM else [{'letter': 'A'}, {'letter': 'B'}]}
    el = {'type': 'gdt', 'what': 'frame', 'units': 'mm', 'rows': [row], 'x': 50.0, 'y': 60.0}
    sh = gdt.body(el, {'units': 'mm'})
    first = sh.items[0][1]
    x1 = max(p[0] for p in first)
    assert max(p[1] for p in first) - min(p[1] for p in first) == pytest.approx(2 * H)
    marks = [p for i in sh.items[1:] if i[0] in ('pl', 'tri') for p in i[1] if p[0] < x1 - 1e-6]
    assert marks and all(50 < x and 60 - H <= y <= 60 + H for x, y in marks)
    b = gdt.box(el, {'units': 'mm'})
    assert (b[0], b[1], b[3]) == pytest.approx((50, 60 - H, 60 + H))


def test_a_frame_prints_what_was_typed_and_its_leader_is_bent():
    doc = _plate('gdt:frame')
    doc, res = _place(doc, 80, 30, 30, 25, above='4X Ø5', below='SIM REQT', around='around', what='frame', rows=[
        {'char': 'position', 'tol': '.250', 'dia': True, 'mod': 'M', 'datums': ['A', {'letter': 'b', 'mod': 'M'}, 'C-D'], 'projected': '10'}])
    assert res['tied']
    words = _words(doc)
    for text in ('Ø0.250', 'M', 'P', '10', 'A', 'B', 'C-D', '4X Ø5', 'SIM REQT'):
        assert text in words
    d = DrawingDocument.from_dict(doc)
    (_el_, path), = leads.of_sheet(d, d.sheets[0])
    assert path[1][1] == path[2][1] and leads.problem(path) is None


def test_a_frame_left_of_its_edge_ends_where_the_engineer_clicked_and_grows_away_from_it():
    doc = _plate('gdt:left')
    doc, res = _place(doc, 0, 30, -20, 25, **_frame())
    x, _y = _sheet_pt(doc, 0, 30)
    el = _el(doc, res['id'])
    assert el['x'] + gdt.frame_w(el, {'units': 'mm'}) == pytest.approx(x - 20, abs=1e-3)
    doc, _ = _go(doc, 'move_gdt', id=res['id'], **_frame(datums=['A', 'B', 'C']))
    el = _el(doc, res['id'])
    assert el['x'] + gdt.frame_w(el, {'units': 'mm'}) == pytest.approx(x - 20, abs=1e-3)


@pytest.mark.parametrize('row, why', [
    ({'tol': ''}, 'needs its tolerance'), ({'tol': '0'}, 'over 0'), ({'tol': 'x'}, 'over 0'), ({'char': 'symmetry'}, 'one of'),
    ({'char': 'flatness'}, 'no datum'), ({'char': 'parallelism', 'datums': []}, 'needs a datum'), ({'datums': ['A', 'A']}, 'once'),
    ({'datums': ['I']}, 'without I'), ({'char': 'runout', 'mod': 'M'}, 'no M or L'), ({'char': 'profile_surface', 'dia': True}, 'diameter sign'),
    ({'unequal': '0.05'}, 'only a profile'), ({'char': 'runout', 'projected': '5'}, 'projected')])
def test_what_the_standard_gives_no_meaning_to_is_refused(row, why):
    with pytest.raises(ValueError, match=why):
        _go(_plate('gdt:bad'), 'place_gdt', sheet='s1', x=50, y=50, **_frame(**row))


def test_two_rows_and_the_one_symbol_box_of_a_composite_frame():
    doc = _plate('gdt:two')
    rows = [{'char': 'position', 'tol': '0.5', 'datums': ['A', 'B']}, {'char': 'position', 'tol': '0.1', 'datums': ['A']}]

    def symbols(composite):
        out, res = _go(doc, 'place_gdt', sheet='s1', what='frame', x=50, y=50, rows=rows, composite=composite)
        return sum(1 for i in gdt.body(_el(out, res['id']), {'units': 'mm'}).items if i[0] == 'pl' and len(i[1]) > 40)
    assert (symbols(False), symbols(True)) == (2, 1)
    with pytest.raises(ValueError, match='composite'):
        _go(doc, 'place_gdt', sheet='s1', what='frame', x=50, y=50, rows=[rows[0], dict(rows[1], char='perpendicularity')], composite=True)


@pytest.mark.parametrize('u, v, dx, dy, square', [(40, 40, 1, 20, (0, 1)), (40, 0, 25, -20, (0, -1)), (80, 30, 20, 1, (1, 0)), (0, 30, -20, 15, (-1, 0))])
def test_a_datum_stands_square_on_its_edge_with_straight_lines_only(u, v, dx, dy, square):
    doc = _plate('gdt:datum')
    doc, res = _place(doc, u, v, dx, dy, what='datum', letter='a')
    el = _el(doc, res['id'])
    tri, line = gdt.datum_path(el)
    tip = _sheet_pt(doc, u, v)
    assert tri[0] == pytest.approx((tip[0] + square[0] * H, tip[1] + square[1] * H), abs=1e-3)
    assert [(tri[1][k] + tri[2][k]) / 2 for k in (0, 1)] == pytest.approx(tip, abs=1e-3)
    assert all(abs(a[0] - b[0]) < 1e-3 or abs(a[1] - b[1]) < 1e-3 for a, b in zip(line, line[1:]))
    assert len(line) == (2 if 1 in (dx, dy) else 3)
    x, y = el['x'], el['y']
    assert max(abs(line[-1][0] - x), abs(line[-1][1] - y)) == pytest.approx(H, abs=1e-3)       # it ends on the side of the box


def test_a_datum_on_a_hole_points_at_its_middle():
    doc = _plate('gdt:round')
    r = 5 * math.sqrt(0.5)
    doc, res = _place(doc, 20 + r, 20 + r, 20, 20, what='datum', letter='B')
    top = gdt.datum_path(_el(doc, res['id']))[0][0]
    cx, cy = _sheet_pt(doc, 20, 20)
    assert top[0] - cx == pytest.approx(top[1] - cy, abs=1e-3) and math.dist(top, (cx, cy)) == pytest.approx(5 + H, abs=1e-3)


def test_a_finish_symbol_stands_on_the_edge_or_hangs_on_a_leader():
    doc = _plate('gdt:finish')
    doc, on = _place(doc, 40, 40, 1, 1, what='finish', finish='machined', ra='63')
    el = _el(doc, on['id'])
    assert (el['x'], el['y']) == (el['ax'], el['ay']) and gdt.leader_path(el, {}) is None
    doc, off = _place(doc, 80, 30, 20, 15, what='finish', finish='machined', ra='63', ra_min='32', method='GRIND', lay='⊥', allowance='0.5')
    assert leads.problem(gdt.leader_path(_el(doc, off['id']), {})) is None
    assert {'63', '32', 'GRIND', '⊥', '0.5'} <= set(_words(doc))
    for bad in ({'finish': 'polished'}, {'lay': 'Q'}, {'ra': '', 'ra_min': '32'}, {'finish': 'not_machined', 'allowance': '1'}):
        with pytest.raises(ValueError):
            _go(doc, 'move_gdt', id=off['id'], **bad)


def test_symbols_follow_their_view():
    doc = _plate('gdt:follow')
    doc, a = _place(doc, 80, 30, 25, 20, **_frame())
    doc, b = _place(doc, 40, 40, 0, 15, what='datum', letter='A')
    x, y = _sheet_pt(doc, 40, 0)
    doc, c = _go(doc, 'place_gdt', sheet='s1', x=x, y=y - 12, view='v_top', **_frame())       # under a size of that view: no leader
    was = {k['id']: _el(doc, k['id']) for k in (a, b, c)}
    v0 = _el(doc, 'v_top')
    doc, _ = _go(doc, 'move_view', id='v_top', x=200, y=60)
    v1 = _el(doc, 'v_top')
    dx, dy = v1['x'] - v0['x'], v1['y'] - v0['y']
    for ident, old in was.items():
        new = _el(doc, ident)
        assert (new['x'] - old['x'], new['y'] - old['y']) == pytest.approx((dx, dy), abs=1e-3)
        if 'ax' in old:
            assert (new['ax'] - old['ax'], new['ay'] - old['ay']) == pytest.approx((dx, dy), abs=1e-3)
    assert 'ax' not in _el(doc, c['id'])


def test_a_frame_that_names_a_missing_datum_is_told():
    doc = _plate('gdt:missing')
    doc, _ = _place(doc, 80, 30, 25, 20, **_frame())

    def told(d):
        return [w for w in document_warnings(DrawingDocument.from_dict(d)) if 'datum' in w]
    assert len(told(doc)) == 1 and 'datum A' in told(doc)[0]
    doc, _ = _place(doc, 40, 40, 0, 15, what='datum', letter='A')
    assert told(doc) == []
    assert gdt.next_letter(DrawingDocument.from_dict(doc)) == 'B'


def test_a_changed_tolerance_or_finish_is_a_new_rev_and_a_moved_one_is_not():
    doc = _plate('gdt:diff')
    doc, a = _place(doc, 80, 30, 25, 20, **_frame())
    doc, f = _place(doc, 40, 40, 0, 0, what='finish', finish='machined', ra='63')

    def reasons(now):
        return compare(DrawingDocument.from_dict(doc), DrawingDocument.from_dict(now))['reasons']
    assert reasons(doc) == []
    assert reasons(_go(doc, 'move_gdt', id=a['id'], x=_el(doc, a['id'])['x'] + 6)[0]) == []
    assert reasons(_go(doc, 'move_gdt', id=a['id'], **_frame(tol='0.2'))[0]) == ['tolerance']
    assert reasons(_go(doc, 'move_gdt', id=f['id'], ra='32')[0]) == ['finish']
    assert reasons(_go(doc, 'delete_gdt', id=a['id'])[0]) == ['tolerance']


def test_numbers_change_over_with_the_drawings_units():
    el = {'units': 'in'}
    assert gdt.value('.010', el, {'units': 'in'}) == '.010'
    assert gdt.value('.010', el, {'units': 'mm'}) == '0.254'
    assert gdt.value('0.254', {'units': 'mm'}, {'units': 'in'}) == '.01'


def test_drawing_one_symbol_leaves_the_rest_of_the_sheet_alone():
    sh = Sheet()
    sh.line((0, 0), (1, 1))
    gdt.draw(sh, {'type': 'gdt', 'what': 'datum', 'letter': 'A', 'x': 10, 'y': 30, 'ax': 10, 'ay': 10}, {})
    assert sh.items[0][1] == [(0.0, 0.0), (1.0, 1.0)] and len(sh.items) > 3


def _callout(doc, **more):
    return _go(doc, 'place_hole_callout', id='h1', sheet='s1', view='v_top', count=2, dia=8.0, depth='THRU', **more)[0]


def _under(doc, frame='f1'):
    x, y = _el(doc, 'h1')['x'], _el(doc, 'h1')['y']
    return _go(doc, 'place_gdt', id=frame, sheet='s1', x=x, y=y - 12, view='v_top', under='h1', **_frame())[0]


def _apart(doc, a='f1', b='h1'):
    return _el(doc, a)['x'] - _el(doc, b)['x'], _el(doc, a)['y'] - _el(doc, b)['y']


def test_a_frame_under_a_callout_goes_where_the_callout_goes():
    """It stayed behind when the callout moved to the other side of its hole (full run in Fusion, 2026-12-27)."""
    doc = _plate('gdt:under')
    ax, ay = _sheet_pt(doc, 20, 20)
    doc = _under(_callout(doc, x=ax + 20, y=ay + 15, ax=ax, ay=ay))
    was, first = _apart(doc), dict(_el(doc, 'f1'))
    doc, _ = _go(doc, 'move_hole_callout', id='h1', x=ax + 45, y=ay + 25)
    assert _apart(doc) == pytest.approx(was, abs=1e-3) and _el(doc, 'f1')['x'] > first['x'] + 20
    doc, _ = _go(doc, 'move_view', id='v_top', x=200, y=60)
    assert _apart(doc) == pytest.approx(was, abs=1e-3)
    doc, _ = _go(doc, 'move_gdt', id='f1', x=_el(doc, 'f1')['x'] + 5, y=_el(doc, 'f1')['y'] - 3)     # its own place is the new one
    now = _apart(doc)
    assert now == pytest.approx((was[0] + 5, was[1] - 3), abs=1e-3)
    doc, _ = _go(doc, 'move_hole_callout', id='h1', x=_el(doc, 'h1')['x'] - 10, y=_el(doc, 'h1')['y'])
    assert _apart(doc) == pytest.approx(now, abs=1e-3)


def test_a_frame_whose_callout_is_deleted_stays_where_it_is():
    doc = _plate('gdt:alone')
    ax, ay = _sheet_pt(doc, 20, 20)
    doc = _under(_callout(doc, x=ax + 20, y=ay + 15, ax=ax, ay=ay))
    was = _el(doc, 'f1')
    doc, _ = _go(doc, 'delete_hole_callout', id='h1')
    now = _el(doc, 'f1')
    assert (now['x'], now['y']) == (was['x'], was['y']) and 'under' not in now


def test_a_finish_symbol_dragged_along_its_edge_takes_its_arrow_along():
    """The symbol moved and its arrowhead stayed where it had stood (full run in Fusion, 2026-12-27)."""
    doc = _plate('gdt:slide')
    doc, on = _place(doc, 40, 40, 1, 1, what='finish', finish='machined', ra='3.2')
    x, y = _sheet_pt(doc, 25, 40)
    doc, _ = _go(doc, 'move_gdt', id=on['id'], x=x, y=y + 0.8)
    el = _el(doc, on['id'])
    assert (el['ax'], el['ay']) == pytest.approx((x, y), abs=0.05) and (el['x'], el['y']) == pytest.approx((x, y), abs=0.05)
    assert gdt.leader_path(el, {}) is None
    doc, _ = _go(doc, 'move_gdt', id=on['id'], x=x + 20, y=y + 18)          # off the edge: a leader from where it stood
    el = _el(doc, on['id'])
    assert (el['ax'], el['ay']) == pytest.approx((x, y), abs=0.05) and leads.problem(gdt.leader_path(el, {})) is None
