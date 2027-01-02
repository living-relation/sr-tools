"""ADR-382 (finish list line 5, Daniel 2026-11-23): broken-out section views. Inside a drawn shape the front of the part is cut away to a depth."""
import os
import sys

import pytest

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from sheet2d import brokenout as B  # noqa: E402
from sheet2d.commands import execute  # noqa: E402
from sheet2d.drawingfile import file_dict, read_drawing_file  # noqa: E402
from sheet2d.model import DrawingDocument, document_warnings  # noqa: E402
from sheet2d.viewsheet import build_step_sheet, clear_view_geometry, view_geometry  # noqa: E402
from test_anchored_dims import _el  # noqa: E402
from test_section_tool import _plate_step  # noqa: E402

needs_screen = pytest.mark.skipif(not os.environ.get('DISPLAY') and os.name != 'nt', reason='needs a screen (xvfb-run)')


@pytest.fixture(scope='module')
def plate(tmp_path_factory):
    """80 x 40 x 20: an 8 mm hole at (-20, -8), a 6 mm hole counterbored 12 x 6 at (20, 8). (step, its drawing)."""
    pytest.importorskip('OCP')
    pytest.importorskip('vtk')
    clear_view_geometry()
    step = _plate_step(tmp_path_factory.mktemp('plate'))
    return step, build_step_sheet(step, 'PLATE', key='brokenout', mode='exact', small_pct=0)[0]


def _open(plate):
    from drawing_editor.session import Session
    clear_view_geometry()
    step = plate[0]
    ses = Session(build_step_sheet(step, 'PLATE', key='brokenout', mode='exact', small_pct=0)[0], step=step)
    els = {e.get('label'): e for e in ses.doc['sheets'][0]['elements'] if e.get('type') == 'view'}
    return ses, els['FRONT'], els['TOP'], els['FRONT']['w'] / 80.0


def _cut(ses, front, top, s, **more):
    """Round the counterbored hole in the front view, as deep as its middle clicked in the top view."""
    args = {'id': front['id'], 'cx': front['x'] + 60 * s, 'cy': front['y'] + 12 * s, 'r': 11 * s,
            'to': {'view': top['id'], 'x': top['x'] + 60 * s, 'y': top['y'] + 28 * s}}
    return ses.command('broken_out', dict(args, **more))


def _outs(ses, vid):
    return (next(v for v in ses.scene()['views']['views'] if v['id'] == vid)['cuts'] or {}).get('outs')


@needs_screen
def test_the_hole_behind_shows_hatched_and_the_rest_stays_as_it_was(plate):
    ses, front, top, s = _open(plate)
    was = view_geometry(front['geom'])
    _cut(ses, front, top, s)
    el = _el(ses.doc, front['id'])
    geom = view_geometry(el['geom'])
    assert el['breakout'][0]['at'] == pytest.approx(-8.0, abs=0.01)       # the middle of the hole: y = 8, the front looks along +y
    xs = sorted({round(float(p[0]), 1) for h in geom['hatch'] for loop in h['loops'] for p in loop})
    for x in (14.0, 17.0, 23.0, 26.0):                                   # the counterbore and the hole, cut through the middle
        assert x in xs
    assert xs[0] > 8.9 and xs[-1] < 31.1                                 # hatched inside the shape only
    edge = [line for line in geom['lines'] if line.get('breakout')]
    assert edge and all(line['style'] == 'thin' for line in edge)
    assert not [line for line in was['lines'] if line.get('breakout')] and geom['extent'] == pytest.approx(was['extent'], abs=0.01)
    from sheet2d.viewsheet import draw_view_lines

    class Pen(list):
        txt = circle = line = tri = lambda self, *a, **k: None

        def pl(self, pts, sty='thin', closed=False):
            self.append((sty, pts))
    pen = Pen()
    draw_view_lines(pen, el, dict(geom, lines=edge, hatch=None, marks=None), s)
    assert pen and {sty for sty, _pts in pen} == {'thin'}                 # a thin full line, not a tangent edge's dashes
    assert _outs(ses, front['id'])[0]['depth'] == pytest.approx(28.0, abs=0.01)
    assert (el['x'], el['w']) == pytest.approx((front['x'], front['w']))
    # the edge drawn by hand takes no size; the cut hole does
    from sheet2d.anchors import SnapIndex
    index = SnapIndex(geom)
    assert not [e for e in index.edges if geom['lines'][e['line']].get('breakout')] and any(abs(e['a'][0] - 17.0) < 0.01 for e in index.edges)


@needs_screen
def test_it_is_changed_undone_and_taken_off(plate):
    ses, front, top, s = _open(plate)
    out = _cut(ses, front, top, s)['out']
    ses.command('broken_out', {'id': front['id'], 'out': out, 'depth': 12.0})        # the 8 mm hole's middle: not the counterbored one's
    assert _outs(ses, front['id'])[0]['depth'] == 12.0
    xs = {round(float(p[0]), 1) for h in view_geometry(_el(ses.doc, front['id'])['geom'])['hatch'] for loop in h['loops'] for p in loop}
    assert 17.0 not in xs
    ses.command('undo')
    assert _outs(ses, front['id'])[0]['depth'] == pytest.approx(28.0, abs=0.01)
    assert B.right(view_geometry(_el(ses.doc, front['id'])['geom']), _el(ses.doc, front['id']))
    ses.command('broken_out', {'id': front['id'], 'cx': front['x'] + 20 * s, 'cy': front['y'] + 10 * s, 'r': 7 * s, 'depth': 12})
    assert len(_outs(ses, front['id'])) == 2
    with pytest.raises(ValueError, match='lies over'):
        ses.command('broken_out', {'id': front['id'], 'cx': front['x'] + 25 * s, 'cy': front['y'] + 10 * s, 'r': 9 * s, 'depth': 5})
    ses.command('remove_broken_out', {'id': front['id'], 'out': out})
    assert len(_outs(ses, front['id'])) == 1
    ses.command('remove_broken_out', {'id': front['id']})
    assert not _outs(ses, front['id']) and not view_geometry(_el(ses.doc, front['id'])['geom'])['hatch']


@needs_screen
def test_a_depth_that_meets_nothing_says_so(plate):
    ses, front, top, s = _open(plate)
    _cut(ses, front, top, s)
    ses.command('broken_out', {'id': front['id'], 'cx': front['x'] - 20 * s, 'cy': front['y'] + 10 * s, 'r': 7 * s, 'depth': 12})
    assert [o['nothing'] for o in _outs(ses, front['id'])] == [False, True]
    assert any('cuts nothing' in w for w in document_warnings(DrawingDocument.from_dict(ses.doc)))
    with pytest.raises(ValueError, match='past it'):
        _cut(ses, front, top, s, to={'view': top['id'], 'x': top['x'] + 5, 'y': top['y'] + top['h'] + 9})
    with pytest.raises(ValueError, match='how deep'):
        ses.command('broken_out', {'id': front['id'], 'cx': front['x'] + 20 * s, 'cy': front['y'] + 10 * s, 'r': 3 * s})
    with pytest.raises(ValueError, match='crosses itself'):
        x, y = front['x'] + 10 * s, front['y'] + 5 * s
        ses.command('broken_out', {'id': front['id'], 'points': [[x, y], [x + 9, y + 9], [x + 9, y], [x, y + 9]], 'depth': 5})


@needs_screen
def test_a_detail_shows_it_and_other_views_do_not(plate):
    ses, front, top, s = _open(plate)
    _cut(ses, front, top, s)
    made = ses.command('add_detail_view', {'parent': front['id'], 'cx': front['x'] + 60 * s, 'cy': front['y'] + 14 * s, 'r': 9 * s, 'x': 300, 'y': 60})
    assert view_geometry(_el(ses.doc, made['id'])['geom'])['hatch']
    ses.command('project_view', {'id': top['id'], 'side': 'bottom'})
    new = [e for e in ses.doc['sheets'][0]['elements'] if e.get('type') == 'view' and view_geometry(e['geom']).get('name') == 'front' and e['id'] not in (front['id'], made['id'])]
    assert new and not view_geometry(new[0]['geom'])['hatch'] and not new[0].get('breakout')
    section = ses.command('add_section_view', {'parent': top['id'], 'cut': [[top['x'] - 4, top['y'] + 12 * s], [top['x'] + top['w'] + 4, top['y'] + 12 * s]], 'x': 300, 'y': 200})
    why = {v['id']: v['no_cut']['out'] for v in ses.scene()['views']['views']}
    assert why[front['id']] is None and 'cut already' in why[section['id']] and 'parent' in why[made['id']]


@needs_screen
def test_it_is_saved_and_can_be_cropped_and_shown_another_way(plate, tmp_path):
    ses, front, top, s = _open(plate)
    _cut(ses, front, top, s)
    data = file_dict(ses.doc, {})
    path = tmp_path / 'a.srdrawing'
    import json
    path.write_text(json.dumps(data))
    clear_view_geometry()
    back = read_drawing_file(str(path))['document']
    el = _el(back, front['id'])
    geom = view_geometry(el['geom'])
    assert geom['hatch'] and B.right(geom, el) and geom['breakouts'][0]['front'] == pytest.approx(20.0, abs=0.01)
    ses.command('set_view_display', {'id': front['id'], 'style': 'hidden_dashed'})
    el = _el(ses.doc, front['id'])
    assert view_geometry(el['geom'])['hatch'] and B.right(view_geometry(el['geom']), el)
    ses.command('crop_view', {'id': front['id'], 'cx': front['x'] + 60 * s, 'cy': front['y'] + 12 * s, 'r': 14 * s})
    assert view_geometry(_el(ses.doc, front['id'])['geom'])['hatch'] and _outs(ses, front['id'])
    ses.command('broken_out', {'id': front['id'], 'out': 'o1', 'depth': 27})
    el = _el(ses.doc, front['id'])
    assert view_geometry(el['geom'])['cut'] and B.right(view_geometry(el['geom']), el)


def test_without_the_model_it_says_what_to_do():
    from drawing_editor.session import Session
    doc = execute(None, 'add_sheet', {'id': 's1'})['document']
    doc = execute(doc, 'place_view', {'sheet': 's1', 'id': 'v1', 'x': 10, 'y': 10, 'w': 50, 'h': 40})['document']
    with pytest.raises(ValueError, match='Rebuild'):
        Session(doc).command('broken_out', {'id': 'v1', 'cx': 30, 'cy': 30, 'r': 5, 'depth': 5})


@needs_screen
def test_two_parts_are_hatched_apart_and_a_tapped_hole_keeps_its_thread(tmp_path):
    pytest.importorskip('OCP')
    pytest.importorskip('vtk')
    from OCP.BRepPrimAPI import BRepPrimAPI_MakeBox
    from OCP.gp import gp_Pnt
    import thread_parts as tp
    from sheet2d.project import basis_of
    from sheet2d.section import hatch_lines
    from vieweng import xq
    step = str(tmp_path / 'two.step')
    tp.write_step(step, [(BRepPrimAPI_MakeBox(gp_Pnt(0, 0, 0), 40, 30, 10).Shape(), 'low'), (BRepPrimAPI_MakeBox(gp_Pnt(0, 0, 10), 40, 30, 10).Shape(), 'high'),
                         (BRepPrimAPI_MakeBox(gp_Pnt(0, -5, 0), 40, 5, 4).Shape(), 'strip')])
    ring = [[10, 5], [30, 5], [30, 15], [10, 15]]
    view, _t = xq.render_broken_out(step, basis_of('front'), [{'points': ring, 'depth': 15.0}], small_pct=0, workers=1)
    assert len(view['hatch']) == 2 and view['breakouts'][0]['at'] == pytest.approx(-10.0, abs=0.01)
    ways = {(h['pts'][1][0] - h['pts'][0][0]) * (h['pts'][1][1] - h['pts'][0][1]) > 0 for h in hatch_lines(view['hatch'], 1.0)}
    assert ways == {True, False}
    block = str(tmp_path / 'block.step')
    tp.write_step(block, [(tp.tapped_block(), 'tapped block')])
    lo, hi = xq._bbox(xq.load_shape(block, xq._hash(block))[0])
    ring = [[lo[0] + 1, lo[2] + 1], [hi[0] - 1, lo[2] + 1], [hi[0] - 1, hi[2] + 2], [lo[0] + 1, hi[2] + 2]]
    view, _t = xq.render_broken_out(block, basis_of('front'), [{'points': ring, 'at': 0.0}], small_pct=0, workers=1)
    parts = [line.get('thread_part') for line in view['lines'] if 'thread' in line]
    assert parts.count('minor') == 2 and parts.count('major') == 2


def test_a_rebuild_cuts_the_changed_model_again(tmp_path):
    import test_rebuild as tr
    ses, fusion = tr._open(tmp_path)
    els = {e.get('label'): e for e in ses.doc['sheets'][0]['elements'] if e.get('type') == 'view'}
    front, geom = els['FRONT'], view_geometry(els['FRONT']['geom'])
    e, s = geom['extent'], els['FRONT']['w'] / (geom['extent'][1] - geom['extent'][0])
    depth = view_geometry(els['TOP']['geom'])['extent']
    ses.command('broken_out', {'id': front['id'], 'points': [[front['x'] + 2, front['y'] - 2], [front['x'] + front['w'] - 2, front['y'] - 2],
                                                             [front['x'] + front['w'] - 2, front['y'] + front['h'] + 2], [front['x'] + 2, front['y'] + front['h'] + 2]],
                               'depth': (depth[3] - depth[2]) / 2.0})
    kept, before = _el(ses.doc, front['id'])['breakout'], view_geometry(_el(ses.doc, front['id'])['geom'])['hatch']
    assert before and s > 0 and e
    tr._change(fusion, 's2', hole_x=60)
    assert 'problem' not in ses.command('rebuild')
    el = _el(ses.doc, front['id'])
    assert el['breakout'] == kept and B.right(view_geometry(el['geom']), el) and view_geometry(el['geom'])['hatch'] != before


def test_the_page_has_the_broken_out_tool():
    from drawing_editor import server
    static = os.path.join(os.path.dirname(server.__file__), 'static')
    page, js = (open(os.path.join(static, n), encoding='utf-8').read() for n in ('index.html', 'cuts.js'))
    for ident in ('out-tool', 'out-shape', 'out-depth', 'out-pick', 'out-remove'):
        assert 'id="%s"' % ident in page and "'%s'" % ident in js or ident in ('out-remove', 'out-tool')
    assert "run('broken_out'" in js and "run('remove_broken_out'" in js


def test_a_cut_goes_round_the_screws_of_an_assembly(tmp_path):
    """Seen in work Fusion 2027-01-02: an M6 x 20 screw in a 128 mm assembly was cut open and hatched (ASME Y14.3, ADR-382)."""
    pytest.importorskip('OCP')
    pytest.importorskip('vtk')
    from OCP.BRepAlgoAPI import BRepAlgoAPI_Cut
    from OCP.BRepPrimAPI import BRepPrimAPI_MakeBox, BRepPrimAPI_MakeCylinder
    from OCP.gp import gp_Ax2, gp_Dir, gp_Pnt
    import thread_parts as tp
    from sheet2d.project import basis_of
    from vieweng import xq

    def rod(r, z, h, x=20):
        return BRepPrimAPI_MakeCylinder(gp_Ax2(gp_Pnt(x, 15, z), gp_Dir(0, 0, 1)), r, h).Shape()
    plates = [BRepAlgoAPI_Cut(BRepPrimAPI_MakeBox(gp_Pnt(0, 0, z), 60, 30, 10).Shape(), rod(3.3, z - 1, 12)).Shape() for z in (0, 10)]
    front_pin = BRepPrimAPI_MakeBox(gp_Pnt(28, 2, 20), 4, 4, 4).Shape()        # stands wholly in front of the cut
    for name, cut_parts in (('SSH-M6-1 x 20 18-8 SS', 2), ('Shop-made pin', 3)):
        step = str(tmp_path / ('%d.step' % cut_parts))
        tp.write_step(step, [(plates[0], 'low'), (plates[1], 'high'), (rod(3.0, 0, 26), name), (front_pin, 'NHX-M5-0.8 18-8 SS')])
        view, _t = xq.render_section(step, (0, 15, 0), (0, -1, 0), (0, 0, 1), small_pct=0, workers=1)
        assert len(view['hatch']) == cut_parts
        ring = [[10, -1], [35, -1], [35, 28], [10, 28]]
        view, _t = xq.render_broken_out(step, basis_of('front'), [{'points': ring, 'depth': 13.0}], small_pct=0, workers=1)
        assert len(view['hatch']) == cut_parts
        assert not any(28 < p[0] < 32 and 21 < p[1] < 23 for line in view['lines'] for p in line.get('pts') or [])
        drawn = [p for line in view['lines'] for p in line.get('pts') or [] if 20 < p[1] <= 26.01 and abs(p[0] - 20) < 3.1]
        assert drawn                                          # the head side of the screw shows above the plates


def test_the_hatch_of_a_tapped_hole_stops_at_the_screw_in_it(tmp_path):
    """Seen in work Fusion 2027-01-02: the lower plate's hatch ran on to the thread's minor diameter, into the whole screw."""
    pytest.importorskip('OCP')
    pytest.importorskip('vtk')
    from OCP.BRepPrimAPI import BRepPrimAPI_MakeCylinder
    from OCP.gp import gp_Ax2, gp_Dir, gp_Pnt
    import thread_parts as tp
    from sheet2d.project import basis_of
    from sheet2d.section import hatch_lines
    from vieweng import xq
    step = str(tmp_path / 'in.step')
    block = tp.tapped_block()
    lo, hi = xq._bbox(block)
    x, y = (lo[0] + hi[0]) / 2, (lo[1] + hi[1]) / 2
    tp.write_step(step, [(block, 'block'), (BRepPrimAPI_MakeCylinder(gp_Ax2(gp_Pnt(x, y, hi[2] - 6), gp_Dir(0, 0, 1)), 3.0, 20).Shape(), 'SSH-M6-1 x 20 18-8 SS')])
    ring = [[lo[0] + 1, lo[2] + 1], [hi[0] - 1, lo[2] + 1], [hi[0] - 1, hi[2] + 2], [lo[0] + 1, hi[2] + 2]]
    for view in (xq.render_section(step, (x, y, 0), (0, -1, 0), (0, 0, 1), small_pct=0, workers=1)[0],
                 xq.render_broken_out(step, basis_of('front'), [{'points': ring, 'at': -y}], small_pct=0, workers=1)[0]):
        ends = [p for line in hatch_lines(view['hatch'], 4.0) for p in line['pts']]
        assert len(view['hatch']) == 1 and ends
        beside = [abs(p[0] - x) for p in ends if p[1] > hi[2] - 5.9]
        assert min(beside) == pytest.approx(3.0, abs=0.02)            # the screw's own edge
        assert min(abs(p[0] - x) for p in ends if hi[2] - 10 < p[1] < hi[2] - 6.1) < 2.9      # below the screw: the hole's
