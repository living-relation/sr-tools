"""ADR-382 (finish list line 5, Daniel 2026-11-23): cropped and broken views. Sizes stay the model's true ones."""
import json
import math
import os
import sys

import pytest

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from sheet2d import anchors as A  # noqa: E402
from sheet2d import viewcuts as V  # noqa: E402
from sheet2d.drawingfile import file_dict, read_drawing_file  # noqa: E402
from sheet2d.model import DrawingDocument, document_warnings, find_element  # noqa: E402
from sheet2d.render import dimension_text, render_sheets  # noqa: E402
from sheet2d.viewsheet import clear_view_geometry, register_view_geometry, view_geometry  # noqa: E402
from test_anchored_dims import _el, _go, _plate, _sheet_pt  # noqa: E402

# A bar 400 x 40 seen from the top: a hole at each end, one in the middle, and a round boss edge that reaches into the band.
BAR = [
    {'kind': 'poly', 'pts': [[0, 0], [400, 0], [400, 40], [0, 40], [0, 0]], 'style': 'vis'},
    {'kind': 'circle', 'c': [20, 20], 'r': 5.0, 'style': 'vis'},
    {'kind': 'circle', 'c': [200, 20], 'r': 5.0, 'style': 'vis'},
    {'kind': 'circle', 'c': [380, 20], 'r': 5.0, 'style': 'vis'},
]


def _bar(key):
    clear_view_geometry()
    register_view_geometry(key, {'name': 'top', 'extent': (0.0, 400.0, 0.0, 40.0), 'lines': BAR})
    doc, _ = _go(None, 'add_sheet', id='s1')
    doc, _ = _go(doc, 'set_title', field='scale', value='1:2')
    doc, _ = _go(doc, 'set_title', field='units', value='mm')
    return _go(doc, 'place_view', id='v_top', sheet='s1', x=100, y=100, w=200, h=20, geom=key)[0]


def _text(doc, ident):
    d = DrawingDocument.from_dict(doc)
    return dimension_text(d, *find_element(d, ident))


def _hole_to_hole(doc, u0=20, u1=380, ident='d1'):
    p, q = _sheet_pt(doc, u0, 20), _sheet_pt(doc, u1, 20)
    return _go(doc, 'smart_dimension', id=ident, picks=[{'x': p[0], 'y': p[1]}, {'x': q[0], 'y': q[1]}], at={'x': (p[0] + q[0]) / 2, 'y': p[1] - 25})[0]


def _break(doc, a, b, **more):
    x0, x1 = _sheet_pt(doc, a, 20)[0], _sheet_pt(doc, b, 20)[0]
    return _go(doc, 'break_view', id='v_top', axis='u', **{'from': x0, 'to': x1}, **more)


def _lines(doc, sheet=0):
    return render_sheets(DrawingDocument.from_dict(doc))[sheet].items


def _pls(doc):
    return [i for i in _lines(doc) if i[0] == 'pl']


# ---------------------------------------------------------------- the gap
def test_closing_the_gap_and_opening_it_again_is_the_same_point():
    breaks = [[0, 100.0, 180.0, 10.0], [0, 220.0, 300.0, 10.0], [1, 5.0, 20.0, 3.0]]
    for u in (0, 99, 100, 120, 180, 200, 260, 301, 400):
        for v in (0, 7, 30):
            assert V.unfold(breaks, *V.fold(breaks, u, v)) == pytest.approx((u, v))
    assert V.fold(breaks, 400, 30) == pytest.approx((400 - 140, 30 - 12))
    assert V.fold(breaks, 100, 0) == (100, 0) and V.fold(breaks, 180, 0) == pytest.approx((110, 0))


def test_a_broken_view_is_shorter_and_its_sizes_stay_true():
    doc = _hole_to_hole(_bar('vc:a'))
    assert _text(doc, 'd1') == '360'
    before = _el(doc, 'd1')
    doc, out = _break(doc, 60, 180)
    view, d = _el(doc, 'v_top'), _el(doc, 'd1')
    assert out['views'] == ['v_top'] and view['w'] == pytest.approx(200 - 60 + 5) and view['h'] == 20
    assert view['x'] + view['w'] / 2 == pytest.approx(200)               # its middle stays
    assert _text(doc, 'd1') == '360'
    assert d['x2'] - d['x1'] == pytest.approx(before['x2'] - before['x1'] - 55)
    assert d['x1'] == pytest.approx(_sheet_pt(doc, 20, 20)[0], abs=1e-3)
    # a size placed on the broken view is the true one too
    doc = _hole_to_hole(doc, 200, 380, 'd2')
    assert _text(doc, 'd2') == '180'


def test_nothing_is_drawn_in_the_gap_and_two_break_lines_stand_beside_it():
    doc = _break(_bar('vc:b'), 60, 180)[0]
    x0, x1 = _sheet_pt(doc, 60, 0)[0], _sheet_pt(doc, 180, 0)[0]
    assert x1 - x0 == pytest.approx(5)
    y0, y1 = _sheet_pt(doc, 0, 0)[1], _sheet_pt(doc, 0, 40)[1]
    view = [i for i in _pls(doc) if all(y0 - 3 < p[1] < y1 + 3 and x0 - 90 < p[0] < x1 + 120 for p in i[1])]
    thick = [i for i in view if i[2] == 'vis']
    assert thick and not any(min(p[0] for p in i[1]) < x0 + 0.01 and max(p[0] for p in i[1]) > x1 - 0.01 for i in thick)
    zig = [i for i in view if i[2] == 'thin' and len(i[1]) == 6 or i[2] == 'thin' and len(i[1]) == 10]
    assert len(zig) == 2 and min(p[1] for p in zig[0][1]) == pytest.approx(y0 - 2, abs=0.01)


def test_the_gap_keeps_its_paper_size_at_another_scale_and_takes_what_is_typed():
    doc = _break(_bar('vc:c'), 60, 180)[0]
    doc = _go(doc, 'set_view_scale', id='v_top', scale='1:1')[0]
    assert _sheet_pt(doc, 180, 0)[0] - _sheet_pt(doc, 60, 0)[0] == pytest.approx(5)
    doc = _go(doc, 'break_view', id='v_top', gap=12, line='curve')[0]
    assert _sheet_pt(doc, 180, 0)[0] - _sheet_pt(doc, 60, 0)[0] == pytest.approx(12)
    assert _el(doc, 'v_top')['break_line'] == 'curve'
    with pytest.raises(ValueError):
        _go(doc, 'break_view', id='v_top', gap=0.1)


def test_a_break_is_moved_taken_off_and_does_not_overlap():
    doc = _bar('vc:d')
    doc, _ = _break(doc, 60, 120)
    doc, out = _break(doc, 240, 300)
    assert [b['set'] for b in out['breaks']] == ['b1', 'b2']
    with pytest.raises(ValueError, match='overlap'):
        _break(doc, 100, 260)
    with pytest.raises(ValueError, match='both ends'):
        _break(doc, 310, 420)
    with pytest.raises(ValueError, match='too close'):
        _break(doc, 150, 155)
    doc = _break(doc, 60, 150, set='b1')[0]
    row = next(b for b in _el(doc, 'v_top')['breaks'] if b['set'] == 'b1')
    assert (row['a'], row['b']) == (pytest.approx(60, abs=0.01), pytest.approx(150, abs=0.01))
    doc = _go(doc, 'unbreak_view', id='v_top', set='b1')[0]
    assert [b['set'] for b in _el(doc, 'v_top')['breaks']] == ['b2']
    doc = _go(doc, 'unbreak_view', id='v_top')[0]
    assert 'breaks' not in _el(doc, 'v_top') and _el(doc, 'v_top')['w'] == 200
    assert not view_geometry(_el(doc, 'v_top')['geom']).get('cut')


def test_what_points_into_the_break_goes_with_it_and_comes_back():
    doc = _hole_to_hole(_bar('vc:e'), 20, 200)
    doc, out = _break(doc, 60, 300)
    assert out['away'] == 1 and _el(doc, 'd1') is None
    said = [w for w in document_warnings(DrawingDocument.from_dict(doc)) if 'not printed' in w]
    assert len(said) == 1 and 'broken: 1 dimension' in said[0]
    doc = _go(doc, 'unbreak_view', id='v_top')[0]
    assert _text(doc, 'd1') == '180' and 'away' not in _el(doc, 'v_top')
    assert _el(doc, 'd1')['x1'] == pytest.approx(_sheet_pt(doc, 20, 20)[0], abs=1e-3)


def test_views_in_line_break_together():
    doc = _bar('vc:f')
    register_view_geometry('vc:front', {'name': 'front', 'extent': (0.0, 400.0, 0.0, 10.0), 'lines': [
        {'kind': 'poly', 'pts': [[0, 0], [400, 0], [400, 10], [0, 10], [0, 0]], 'style': 'vis'}]})
    register_view_geometry('vc:right', {'name': 'right', 'extent': (0.0, 40.0, 0.0, 10.0), 'lines': [
        {'kind': 'poly', 'pts': [[0, 0], [40, 0], [40, 10], [0, 10], [0, 0]], 'style': 'vis'}]})
    doc = _go(doc, 'place_view', id='v_front', sheet='s1', x=100, y=60, w=200, h=5, geom='vc:front')[0]
    doc = _go(doc, 'place_view', id='v_right', sheet='s1', x=320, y=60, w=20, h=5, geom='vc:right')[0]
    doc, out = _break(doc, 60, 180)
    assert out['views'] == ['v_front', 'v_top']
    for u in (0, 60, 200, 400):
        assert _sheet_pt(doc, u, 0)[0] == pytest.approx(_sheet_pt(doc, u, 0, 'v_front')[0])
    assert not _el(doc, 'v_right').get('breaks')
    doc = _go(doc, 'unbreak_view', id='v_front')[0]
    assert not _el(doc, 'v_top').get('breaks')
    doc = _break(doc, 60, 180, in_line=False)[0]
    assert not _el(doc, 'v_front').get('breaks')


def test_an_upright_part_breaks_across():
    clear_view_geometry()
    doc = _bar('vc:up')
    register_view_geometry('vc:tall', {'name': 'top', 'extent': (0.0, 40.0, 0.0, 400.0), 'lines': [
        {'kind': 'poly', 'pts': [[0, 0], [40, 0], [40, 400], [0, 400], [0, 0]], 'style': 'vis'}]})
    doc = _go(doc, 'place_view', id='v_tall', sheet='s1', x=40, y=60, w=20, h=200, geom='vc:tall')[0]
    y0, y1 = (_sheet_pt(doc, 0, v, 'v_tall')[1] for v in (100, 300))
    doc = _go(doc, 'break_view', id='v_tall', axis='v', **{'from': y1, 'to': y0})[0]
    assert _el(doc, 'v_tall')['h'] == pytest.approx(105) and _el(doc, 'v_tall')['w'] == 20


# ---------------------------------------------------------------- crop
def test_a_crop_shows_what_is_inside_and_leaves_it_where_it_was():
    doc = _hole_to_hole(_bar('vc:g'))
    x, y = _sheet_pt(doc, 20, 20)
    doc, mark = _go(doc, 'place_center_mark', sheet='s1', x=x, y=y)
    doc, out = _go(doc, 'crop_view', id='v_top', cx=x, cy=y, r=15)
    view = _el(doc, 'v_top')
    assert (view['w'], view['h']) == (pytest.approx(25), pytest.approx(20))     # the circle, cut off at the part's own edges
    assert _sheet_pt(doc, 20, 20) == pytest.approx((x, y), abs=1e-3)
    assert out['away'] == 1 and _el(doc, 'd1') is None and _el(doc, mark['id'])['x'] == pytest.approx(x, abs=1e-3)
    geom = view_geometry(view['geom'])
    assert [line['c'] for line in geom['lines'] if line['kind'] == 'circle'] == [[20, 20]]
    assert all(math.dist(p, (20, 20)) < 30.01 for line in geom['lines'] if line.get('pts') for p in line['pts'])
    doc = _go(doc, 'uncrop_view', id='v_top')[0]
    assert _el(doc, 'v_top')['x'] == pytest.approx(100, abs=1e-3) and _el(doc, 'v_top')['w'] == 200
    assert _text(doc, 'd1') == '360'


def test_a_crop_by_points_smooth_or_not_and_its_edge():
    doc = _bar('vc:h')
    pts = [_sheet_pt(doc, *p) for p in ((-5, 10), (60, 10), (60, 30), (-5, 30))]
    doc = _go(doc, 'crop_view', id='v_top', points=pts)[0]
    assert _el(doc, 'v_top')['h'] == pytest.approx(10, abs=1e-3)
    ring = lambda d: [i for i in _pls(d) if i[2] == 'thin' and len(i[1]) == 5 and i[1][0] == i[1][-1]]
    assert len(ring(doc)) == 1
    doc = _go(doc, 'crop_view', id='v_top', outline=False)[0]
    assert not ring(doc)
    smooth = _go(doc, 'crop_view', id='v_top', points=[_sheet_pt(doc, *p) for p in ((0, 0), (60, 0), (60, 40), (0, 40))], smooth=True)[0]
    assert len(V.polygon(_el(smooth, 'v_top')['crop'])) == 48
    with pytest.raises(ValueError, match='nothing of the view'):
        _go(doc, 'crop_view', id='v_top', points=[(0, 0), (5, 0), (5, 5)])
    with pytest.raises(ValueError, match='too small'):
        _go(doc, 'crop_view', id='v_top', cx=100, cy=100, r=0.2)


def test_a_view_can_be_cropped_and_broken():
    doc = _break(_bar('vc:i'), 60, 180)[0]
    pts = [_sheet_pt(doc, *p) for p in ((-5, -5), (300, -5), (300, 45), (-5, 45))]
    doc = _go(doc, 'crop_view', id='v_top', points=pts)[0]
    assert _el(doc, 'v_top')['w'] == pytest.approx((300 - 120) / 2 + 5, abs=0.01)
    doc = _go(doc, 'unbreak_view', id='v_top')[0]
    assert _el(doc, 'v_top')['w'] == pytest.approx(150, abs=0.01)


def test_what_is_never_cropped_or_broken():
    doc = _bar('vc:j')
    register_view_geometry('vc:iso', {'name': 'isometric', 'extent': (0.0, 40.0, 0.0, 40.0), 'lines': BAR[1:2]})
    doc = _go(doc, 'place_view', id='v_iso', sheet='s1', x=300, y=200, w=20, h=20, geom='vc:iso')[0]
    with pytest.raises(ValueError, match='3D view'):
        _go(doc, 'break_view', id='v_iso', axis='u', **{'from': 302, 'to': 316})
    doc = _go(doc, 'crop_view', id='v_iso', cx=310, cy=210, r=6)[0]         # a crop is only what shows
    assert _el(doc, 'v_iso')['w'] == pytest.approx(12)
    register_view_geometry('vc:flat', {'name': 'flat', 'extent': (0.0, 40.0, 0.0, 40.0), 'lines': BAR[1:2]})
    doc = _go(doc, 'place_view', id='v_flat', sheet='s1', x=30, y=200, w=20, h=20, geom='vc:flat', kind='flat')[0]
    with pytest.raises(ValueError, match='always shown whole'):
        _go(doc, 'crop_view', id='v_flat', cx=40, cy=210, r=6)


# ---------------------------------------------------------------- lines that come again, files
def test_new_lines_for_the_view_are_cut_the_same_way():
    doc = _break(_bar('vc:k'), 60, 180)[0]
    key = _el(doc, 'v_top')['geom']
    register_view_geometry(key, {'name': 'top', 'extent': (0.0, 420.0, 0.0, 40.0), 'lines': [
        {'kind': 'poly', 'pts': [[0, 0], [420, 0], [420, 40], [0, 40], [0, 0]], 'style': 'vis'}]})
    geom = view_geometry(key)
    assert geom['breaks'] and geom['whole']['extent'] == (0.0, 420.0, 0.0, 40.0)
    assert not any(60.01 < p[0] < 179.99 for line in geom['lines'] for p in line['pts'])
    plain = V.whole(key)
    assert plain != key and not view_geometry(plain).get('cut') and V.whole(plain) == plain


def test_a_saved_drawing_opens_cropped_and_broken_and_can_be_undone_without_the_model(tmp_path):
    doc = _break(_hole_to_hole(_bar('vc:l')), 60, 180)[0]
    doc = _go(doc, 'crop_view', id='v_top', points=[_sheet_pt(doc, *p) for p in ((-5, -5), (390, -5), (390, 45), (-5, 45))])[0]
    path = tmp_path / 'a.json'
    path.write_text(json.dumps(file_dict(doc)))
    before = _pls(doc)
    clear_view_geometry()
    again = read_drawing_file(str(path))['document']
    assert len(_pls(again)) == len(before)
    key = _el(again, 'v_top')['geom']
    again = _go(again, 'set_title', field='title', value='X')[0]
    assert _el(again, 'v_top')['geom'] == key           # nothing to cut again
    again = _go(_go(again, 'uncrop_view', id='v_top')[0], 'unbreak_view', id='v_top')[0]
    assert _el(again, 'v_top')['w'] == pytest.approx(200, abs=0.01) and _text(again, 'd1') == '360'


def test_a_shaded_picture_is_cropped_and_moved_with_the_lines():
    w, h = 40, 4
    pic = {'w': w, 'h': h, 'rgb': bytes(3 * w * h), 'alpha': b'\xff' * (w * h), 'extent': (0.0, 400.0, 0.0, 40.0)}
    doc = _bar('vc:m')
    register_view_geometry('vc:m', dict(view_geometry('vc:m'), shade=pic, style='shaded'))
    doc = _go(doc, 'place_view', id='v_top', style='shaded')[0]
    doc = _break(doc, 60, 180)[0]
    shades = [i for i in _lines(doc) if i[0] == 'sh']
    assert [round(i[3], 3) for i in shades] == [30, 110]
    assert shades[1][1] - (shades[0][1] + shades[0][3]) == pytest.approx(5)
    doc = _go(doc, 'unbreak_view', id='v_top')[0]
    x, y = _sheet_pt(doc, 200, 20)
    doc = _go(doc, 'crop_view', id='v_top', cx=x, cy=y, r=10)[0]
    got = next(i for i in _lines(doc) if i[0] == 'sh')[5]
    assert (got['w'], got['h']) == (4, 4) and 0 < got['alpha'].count(0) < 16


def test_a_break_line_is_dragged_by_what_it_gives_or_takes():
    doc, _ = _break(_bar('cut-drag'), 100, 160)
    name = _el(doc, 'v_top')['breaks'][0]['set']
    doc, _ = _go(doc, 'break_view', id='v_top', set=name, from_by=-10)          # 10 mm on paper at 1:2
    assert (_el(doc, 'v_top')['breaks'][0]['a'], _el(doc, 'v_top')['breaks'][0]['b']) == (80.0, 160.0)
    doc, _ = _go(doc, 'break_view', id='v_top', set=name, to_by=-5)             # into the gap: gives length back
    assert (_el(doc, 'v_top')['breaks'][0]['a'], _el(doc, 'v_top')['breaks'][0]['b']) == (80.0, 150.0)
    with pytest.raises(ValueError, match='too close'):
        _go(doc, 'break_view', id='v_top', set=name, to_by=-32)


# ---------------------------------------------------------------- in the editor, on views drawn from a model
needs_screen = pytest.mark.skipif(not os.environ.get('DISPLAY') and os.name != 'nt', reason='needs a screen (xvfb-run)')


def _long_plate(tmp_path):
    """A 400 x 40 x 20 bar with a hole at each end, drawn by the engine, open in the editor."""
    pytest.importorskip('OCP')
    pytest.importorskip('vtk')
    from OCP.BRepAlgoAPI import BRepAlgoAPI_Cut
    from OCP.BRepPrimAPI import BRepPrimAPI_MakeBox, BRepPrimAPI_MakeCylinder
    from OCP.gp import gp_Ax2, gp_Dir, gp_Pnt
    import thread_parts as tp
    from drawing_editor.session import Session
    from sheet2d.viewsheet import build_step_sheet
    s = BRepPrimAPI_MakeBox(gp_Pnt(0, 0, 0), 400, 40, 20).Shape()
    for x in (20, 380):
        s = BRepAlgoAPI_Cut(s, BRepPrimAPI_MakeCylinder(gp_Ax2(gp_Pnt(x, 20, -1), gp_Dir(0, 0, 1)), 5, 22).Shape()).Shape()
    step = str(tmp_path / 'bar.step')
    tp.write_step(step, [(s, 'bar')])
    clear_view_geometry()
    return Session(build_step_sheet(step, 'BAR', key='cutbar', mode='exact', small_pct=0)[0], step=step)


def _row(ses, vid):
    return next(v for v in ses.scene()['views']['views'] if v['id'] == vid)


@needs_screen
def test_the_editor_breaks_crops_and_undoes_views_of_a_model(tmp_path):
    ses = _long_plate(tmp_path)
    els = ses.doc['sheets'][0]['elements']
    top = next(e for e in els if e.get('label') == 'TOP')
    front = next(e for e in els if e.get('label') == 'FRONT')
    flat = next(e for e in els if e.get('type') == 'view' and 'metric' in e['id'])
    assert _row(ses, flat['id'])['no_cut']['break'] and not _row(ses, flat['id'])['no_cut']['crop']
    wide, ratio = top['w'], top['w'] / 400.0
    made = ses.command('break_view', {'id': top['id'], 'axis': 'u', 'from': top['x'] + 100 * ratio, 'to': top['x'] + 300 * ratio})
    assert {top['id'], front['id']} <= set(made['views'])
    now = {f['id']: f for f in ses.scene()['frames']}
    assert now[top['id']]['w'] == pytest.approx(wide - 200 * ratio + 5, abs=0.1) == now[front['id']]['w']
    assert now[top['id']]['x'] == pytest.approx(now[front['id']]['x'], abs=0.01)
    lines = _row(ses, top['id'])['cuts']['breaks']
    assert len(lines) == 1 and lines[0]['to'] - lines[0]['from'] == pytest.approx(5.0, abs=0.01)
    ses.command('undo')
    assert next(f for f in ses.scene()['frames'] if f['id'] == top['id'])['w'] == pytest.approx(wide) and not _row(ses, top['id'])['cuts']
    ses.command('redo')
    # the same view cropped as well, then both taken off
    f = next(f for f in ses.scene()['frames'] if f['id'] == top['id'])
    ses.command('crop_view', {'id': top['id'], 'cx': f['x'] + 20 * ratio, 'cy': f['y'] + f['h'] / 2, 'r': 15 * ratio + 2})
    assert _row(ses, top['id'])['cuts']['crop']['r'] == pytest.approx(15 * ratio + 2, abs=0.01)
    ses.command('uncrop_view', {'id': top['id']})
    ses.command('unbreak_view', {'id': top['id']})
    assert next(f for f in ses.scene()['frames'] if f['id'] == front['id'])['w'] == pytest.approx(wide, abs=0.01)


@needs_screen
def test_a_view_projected_from_a_broken_one_breaks_too_and_a_section_is_cut_true(tmp_path):
    ses = _long_plate(tmp_path)
    top = next(e for e in ses.doc['sheets'][0]['elements'] if e.get('label') == 'TOP')
    ratio = top['w'] / 400.0
    ses.command('break_view', {'id': top['id'], 'axis': 'u', 'from': top['x'] + 100 * ratio, 'to': top['x'] + 300 * ratio})
    side = next(f for f in ses.scene()['frames'] if f['id'] == top['id'])['sides']
    if 'top' in side:
        ses.command('project_view', {'id': top['id'], 'side': 'top'})
        new = ses.scene()['frames'][-1]
        assert len(_row(ses, new['id'])['cuts']['breaks']) == 1
        assert new['w'] == pytest.approx(next(f for f in ses.scene()['frames'] if f['id'] == top['id'])['w'], abs=0.1)
    # across the hole at the right end, past the break: the cut goes through the hole of the model
    f = next(f for f in ses.scene()['frames'] if f['id'] == top['id'])
    x = f['x'] + f['w'] - 20 * ratio
    made = ses.command('add_section_view', {'parent': top['id'], 'cut': [[x, f['y'] - 4], [x, f['y'] + f['h'] + 4]], 'x': 300, 'y': 60})
    el = _el(ses.doc, made['id'])
    ys = sorted({round(p[0], 1) for h in view_geometry(el['geom'])['hatch'] for loop in h['loops'] for p in loop})
    assert any(abs(b - a - 10.0) < 0.05 for a in ys for b in ys)                  # the 10 mm hole, cut through its middle


def test_the_page_has_the_crop_and_break_tools():
    from drawing_editor import server
    static = os.path.join(os.path.dirname(server.__file__), 'static')
    page, js = (open(os.path.join(static, n), encoding='utf-8').read() for n in ('index.html', 'cuts.js'))
    assert server.STATIC['/cuts.js'][0] == 'cuts.js' and '<script src="/cuts.js"></script>' in page
    for ident in ('crop-tool', 'break-tool', 'crop-shape', 'crop-edge', 'break-axis', 'break-line-too', 'break-style', 'break-gap'):
        assert 'id="%s"' % ident in page and ident.split('-')[0] in js
    for needed in ("run('crop_view'", "run('uncrop_view'", "run('break_view'", "run('unbreak_view'"):
        assert needed in js


def test_a_rebuild_keeps_the_break_and_the_crop_and_shows_the_changed_model(tmp_path):
    import test_rebuild as tr
    ses, fusion = tr._open(tmp_path)
    top = next(e for e in ses.doc['sheets'][0]['elements'] if e.get('label') == 'TOP')
    ratio, hole = top['w'] / (view_geometry(top['geom'])['extent'][1] - view_geometry(top['geom'])['extent'][0]), tr._hole_x(ses)
    ses.command('break_view', {'id': top['id'], 'axis': 'u', 'from': top['x'] + top['w'] * 0.5, 'to': top['x'] + top['w'] * 0.5 + 8})
    f = next(f for f in ses.scene()['frames'] if f['id'] == top['id'])
    ses.command('crop_view', {'id': top['id'], 'cx': f['x'] + f['w'] / 2, 'cy': f['y'] + f['h'] / 2, 'r': f['w'] * 0.45})
    kept = {k: _el(ses.doc, top['id'])[k] for k in ('crop', 'breaks')}
    was = next(f for f in ses.scene()['frames'] if f['id'] == top['id'])
    tr._change(fusion, 's2', hole_x=60)
    assert 'problem' not in ses.command('rebuild')
    assert hole != 60.0 and ratio > 0
    el, now = _el(ses.doc, top['id']), next(f for f in ses.scene()['frames'] if f['id'] == top['id'])
    assert {k: el[k] for k in kept} == kept
    assert (now['x'], now['y'], now['w']) == pytest.approx((was['x'], was['y'], was['w']), abs=0.01)
    whole = V.whole_of(view_geometry(el['geom']))
    assert any(abs(line['c'][0] - 60.0) < 0.01 for line in whole['lines'] if line.get('c'))


def test_a_broken_view_nobody_moved_stays_where_it_is_over_many_rebuilds(tmp_path):
    """Seen in work Fusion 2027-01-02: a break over the middle of the part, longer on one side, pushed its views along at every Rebuild of a changed model."""
    import test_rebuild as tr
    ses, fusion = tr._open(tmp_path)
    top = next(e for e in ses.doc['sheets'][0]['elements'] if e.get('label') == 'TOP')
    made = ses.command('break_view', {'id': top['id'], 'axis': 'u', 'from': top['x'] + top['w'] * 0.15, 'to': top['x'] + top['w'] * 0.6})
    assert len(made['views']) > 1

    def places():
        return {e['id']: (e['x'], e['y'], e['w'], e['h']) for s in ses.doc['sheets'] for e in s['elements'] if e.get('geom')}
    was = places()
    for n, x in enumerate((60, 45, 60), 2):
        tr._change(fusion, 's%d' % n, hole_x=x)
        assert 'problem' not in ses.command('rebuild')
        now = places()
        assert now.keys() == was.keys()
        for vid in was:
            assert now[vid] == pytest.approx(was[vid], abs=0.01), vid
