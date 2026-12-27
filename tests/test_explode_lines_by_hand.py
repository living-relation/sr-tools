"""Explode lines on the sheet are moved, bent and stretched by hand (ADR-380). Daniel, 2026-12-08: "add, move, reshape and delete explode
lines by hand as plain sketch lines on the drawing"."""
import math

import pytest

from sheet2d.commands import execute
from sheet2d.exploded import hand_lines_on_sheet
from sheet2d.model import DrawingDocument
from sheet2d.project import basis_of
from sheet2d.viewsheet import register_view_geometry

S = 0.5         # the view's scale: 1 mm on the sheet is 2 mm of the model


def doc_with(*lines):
    basis = basis_of('trimetric')
    register_view_geometry('hand:v', {'name': 'exploded', 'basis': basis, 'extent': (-100.0, 100.0, -100.0, 100.0), 'lines': [],
                                      'explode_lines': {'simple': [[(0, 0), (0, 40)]], 'all': []}})
    el = {'id': 'v', 'type': 'view', 'kind': 'exploded', 'view': 'trimetric', 'geom': 'hand:v', 'x': 50, 'y': 50, 'w': 100, 'h': 100, 'scale': '1:2',
          'explode_lines': 'off', 'sketch': [{'pts': [list(p) for p in line]} for line in lines]}
    return {'sheets': [{'id': 's1', 'size': 'B', 'elements': [el]}], 'bom': [], 'properties': {'scale': '1:2'}}


def axis(i, n=1.0):
    _t, r, u = basis_of('trimetric')
    run = math.hypot(r[i], u[i])
    return r[i] / run * n, u[i] / run * n


def path(*steps):
    """Points from 0, 0 along model axes: (axis, mm on the view)."""
    out = [(0.0, 0.0)]
    for i, n in steps:
        d = axis(i, n)
        out.append((out[-1][0] + d[0], out[-1][1] + d[1]))
    return out


def go(doc, name, **args):
    got = execute(doc, name, dict(args, id='v'))
    return got['document'], got['document']['sheets'][0]['elements'][0]['sketch']


def runs_along(pts, *axes):
    """True when every piece of the line still runs along its model axis."""
    return len(pts) - 1 == len(axes) and all(
        abs((b[0] - a[0]) * axis(i)[1] - (b[1] - a[1]) * axis(i)[0]) < 0.01 for a, b, i in zip(pts, pts[1:], axes))


def test_the_whole_line_moves_with_the_mouse():
    doc, sketch = go(doc_with(path((2, 40), (0, 30))), 'move_explode_line', index=0, dx=10, dy=-5)
    assert sketch[0]['pts'][0] == [20.0, -10.0] and runs_along(sketch[0]['pts'], 2, 0)


def test_a_piece_moves_and_the_ones_beside_it_stretch_along_their_axes():
    before = path((2, 40), (0, 30), (2, 40))
    _doc, sketch = go(doc_with(before), 'move_explode_line', index=0, segment=1, dx=0, dy=8)
    pts = sketch[0]['pts']
    assert runs_along(pts, 2, 0, 2)
    assert pts[0] == pytest.approx(before[0], abs=1e-3) and pts[3] == pytest.approx(before[3], abs=1e-3)      # both ends stay on their parts
    assert pts[1][1] == pytest.approx(before[1][1] + 16, abs=0.01)                                           # 8 mm on the sheet at 1:2


def test_an_end_piece_takes_its_free_end_along():
    before = path((2, 40), (0, 30))
    _doc, sketch = go(doc_with(before), 'move_explode_line', index=0, segment=1, dx=0, dy=8)
    pts = sketch[0]['pts']
    assert runs_along(pts, 2, 0) and pts[0] == pytest.approx(before[0], abs=1e-3)
    assert math.dist(pts[1], pts[2]) == pytest.approx(30, abs=0.01)


def test_an_end_runs_in_and_out_and_never_past_the_line():
    doc = doc_with(path((2, 40)))
    _doc, sketch = go(doc, 'move_explode_line', index=0, end=-1, dx=3, dy=10)
    assert runs_along(sketch[0]['pts'], 2) and math.dist(*sketch[0]['pts']) == pytest.approx(60, abs=0.01)
    _doc, sketch = go(doc, 'move_explode_line', index=0, end=0, dx=0, dy=5)
    assert math.dist(*sketch[0]['pts']) == pytest.approx(30, abs=0.01)
    with pytest.raises(ValueError, match='too short'):
        go(doc, 'move_explode_line', index=0, end=0, dx=0, dy=25)


def test_a_bend_is_put_in_where_it_was_clicked_and_goes_away_when_dragged_back():
    doc = doc_with(path((2, 80)))
    (line,) = hand_lines_on_sheet(DrawingDocument.from_dict(doc), doc['sheets'][0]['elements'][0])
    middle = [(line[0][k] + line[1][k]) / 2 for k in (0, 1)]
    doc, sketch = go(doc, 'bend_explode_line', index=0, at=middle)
    pts = sketch[0]['pts']
    assert len(pts) == 6 and pts[0] == [0, 0] and pts[-1] == pytest.approx(path((2, 80))[-1], abs=1e-3)
    off = [-(pts[2][k] - pts[1][k]) * S for k in (0, 1)]
    doc, sketch = go(doc, 'move_explode_line', index=0, segment=2, dx=off[0], dy=off[1])
    assert len(sketch[0]['pts']) == 2                                    # one straight line again


def test_a_short_line_takes_no_bend_and_a_line_that_is_not_there_is_named():
    with pytest.raises(ValueError, match='too short for a bend'):
        go(doc_with(path((2, 4))), 'bend_explode_line', index=0, at=[100, 100])
    with pytest.raises(ValueError, match='no hand-drawn explode line 3'):
        go(doc_with(path((2, 40))), 'move_explode_line', index=3, dx=1, dy=1)


def _to_hand(*smart):
    doc = doc_with()
    register_view_geometry('hand:v', {'name': 'exploded', 'basis': basis_of('trimetric'), 'extent': (-100.0, 100.0, -100.0, 100.0), 'lines': [],
                                      'explode_lines': {'simple': [list(s) for s in smart], 'all': []}})
    doc['sheets'][0]['elements'][0]['explode_lines'] = 'simple'
    return go(doc, 'explode_lines_to_hand')


def test_an_automatic_line_with_a_corner_stays_one_line_when_a_piece_is_dragged():
    """It came as two lines, and dragging one opened the corner (full run in Fusion, 2026-12-27)."""
    whole = path((2, 40), (0, 30))
    for second in (whole[1:], whole[:0:-1]):            # whichever way the planner drew it
        doc, sketch = _to_hand(whole[:2], second)
        assert len(sketch) == 1 and runs_along(sketch[0]['pts'], 2, 0)
        _doc, sketch = go(doc, 'move_explode_line', index=0, segment=1, dx=0, dy=8)
        assert len(sketch) == 1 and runs_along(sketch[0]['pts'], 2, 0)


def test_lines_that_run_on_or_meet_three_together_stay_apart():
    a, b, c = path((2, 40), (2, 30))
    assert len(_to_hand((a, b), (b, c))[1]) == 2                    # two parts on one axis
    side = (b, (b[0] + axis(0, 20)[0], b[1] + axis(0, 20)[1]))
    assert len(_to_hand((a, b), (b, c), side)[1]) == 3
