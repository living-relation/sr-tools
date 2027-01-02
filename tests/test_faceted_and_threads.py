"""A body made of flat facets draws as its outline, and a modeled thread draws as the thread symbol."""
import math
import os
import sys

import numpy as np
import pytest

sys.path.insert(0, os.path.join(os.path.dirname(__file__), '..', 'SRDrawing'))

pytest.importorskip('OCP')

import bent_parts as B  # noqa: E402
from test_mesh_part import die, scan  # noqa: E402
from vieweng import xq  # noqa: E402
from sheet2d import threads  # noqa: E402
from sheet2d.engines import normalize_lines  # noqa: E402


def _faceted_cylinder(sides=48, radius=10.0, height=20.0):
    from OCP.BRepBuilderAPI import BRepBuilderAPI_MakeFace, BRepBuilderAPI_MakePolygon
    from OCP.BRepPrimAPI import BRepPrimAPI_MakePrism
    from OCP.gp import gp_Pnt, gp_Vec
    poly = BRepBuilderAPI_MakePolygon()
    for i in range(sides):
        a = 2 * math.pi * i / sides
        poly.Add(gp_Pnt(radius * math.cos(a), radius * math.sin(a), 0.0))
    poly.Close()
    face = BRepBuilderAPI_MakeFace(poly.Wire()).Face()
    return BRepPrimAPI_MakePrism(face, gp_Vec(0, 0, height)).Shape()


def _hook_strip():
    """A strip with 14 arms, each with the same slope at its tip, all cut from one flat top face."""
    from OCP.BRepAlgoAPI import BRepAlgoAPI_Cut, BRepAlgoAPI_Fuse
    from OCP.BRepBuilderAPI import BRepBuilderAPI_MakeFace, BRepBuilderAPI_MakePolygon
    from OCP.BRepPrimAPI import BRepPrimAPI_MakePrism
    from OCP.ShapeUpgrade import ShapeUpgrade_UnifySameDomain
    from OCP.gp import gp_Pnt, gp_Vec
    shape = B.box(0, 0, 0, 172, 20, 4)
    for i in range(14):
        x = 4 + 12 * i
        shape = BRepAlgoAPI_Fuse(shape, B.box(x, 19, 0, 6, 9, 4)).Shape()
        poly = BRepBuilderAPI_MakePolygon()
        for y, z in ((25, 4), (29, 4), (29, 2.8)):
            poly.Add(gp_Pnt(x - 1, y, z))
        poly.Close()
        shape = BRepAlgoAPI_Cut(shape, BRepPrimAPI_MakePrism(BRepBuilderAPI_MakeFace(poly.Wire()).Face(), gp_Vec(8, 0, 0)).Shape()).Shape()
    one = ShapeUpgrade_UnifySameDomain(shape)
    one.Build()
    return one.Shape()


def _solid(shape):
    return xq._solid_list(shape)[0]


def test_a_mesh_is_found_and_a_real_solid_is_not():
    """handbuilt-cad DRAWING-RULES 16c, ADR-397: only a scan or a mesh draws as its outline."""
    assert xq._facet_edges(B.box(0, 0, 0, 10, 20, 30), 0.5) is None
    assert xq._facet_edges(_solid(_faceted_cylinder()), 0.5) is None        # a curve cut into flats is no mesh ...
    assert xq._facet_edges(_solid(die()), 0.5) is None
    _points, counts, _tangent, _analytic, _normals, crease = xq._facet_edges(_solid(scan()), 0.5)
    assert len(counts) and not crease[:16].all()


def test_a_curve_cut_into_flats_keeps_its_rims_and_only_the_silhouette_seams():
    points, counts, _tangent, _analytic, _normals, crease = xq._seam_edges(_solid(_faceted_cylinder()), 0.5)
    assert len(counts) == 48 and not crease.any()                           # ... its 48 joins are left out
    _p, left, _t, _a = xq._with_facet_outline(*xq._empty_edges(), [('band', xq._seam_edges(_solid(_faceted_cylinder()), 0.5))], (0.0, -1.0, 0.0))
    assert len(left) == 2                                                   # but the two on the left and right outline


def test_many_equal_slopes_keep_every_line():
    """14 equal slopes off one flat face are no curve cut into flats, however many flats the solid has (ADR-397)."""
    strip = _solid(_hook_strip())
    assert xq._facet_edges(strip, 0.5) is None and xq._seam_edges(strip, 0.5) is None


def _helix(radius=3.0, pitch=1.0, turns=3.0, n=200):
    t = np.linspace(0, 2 * math.pi * turns, n)
    return np.c_[radius * np.cos(t), radius * np.sin(t), pitch * t / (2 * math.pi)]


def test_a_helix_is_found_with_its_axis_and_radius():
    found = xq._helix(_helix() + (5.0, 6.0, 7.0))
    assert found is not None
    origin, axis, radius, z0, z1, pitch = found
    assert abs(pitch - 1.0) < 1e-2
    assert abs(abs(axis[2]) - 1.0) < 1e-3
    assert abs(radius - 3.0) < 1e-2
    assert abs(origin[0] - 5.0) < 1e-2 and abs(origin[1] - 6.0) < 1e-2
    assert abs((z1 - z0) - 3.0) < 1e-2


def test_a_circle_and_a_wavy_loop_are_not_helices():
    t = np.linspace(0, 2 * math.pi, 200)
    assert xq._helix(np.c_[3 * np.cos(t), 3 * np.sin(t), np.zeros_like(t)]) is None
    wavy = (40 + 2 * np.sin(8 * t))
    assert xq._helix(np.c_[wavy * np.cos(t), wavy * np.sin(t), np.zeros_like(t)]) is None


# An M6 tapped hole: open at z=10, stops in material at z=0 (ADR-114 thread-end line there).
THREAD = (np.zeros(3), np.array([0.0, 0.0, 1.0]), 2.5, 3.0, 0.0, 10.0, True, 1.0, (True, False))
SCREW = (np.zeros(3), np.array([0.0, 0.0, 1.0]), 2.5, 3.0, 0.0, 10.0, False, 1.0, (False, True))


def _sweep(line):
    pts = np.array(line['pts'])
    turn = np.unwrap(np.arctan2(pts[:, 1], pts[:, 0]))
    return abs(float(turn[-1] - turn[0]))


def test_the_end_view_shows_a_three_quarter_circle_at_the_major_diameter():
    lines, infos = xq._thread_lines([THREAD], (0, 0, 1), (1, 0, 0), (0, 1, 0), None, None, 1.0, 0.01, 0.01,
                                    wire=True)
    assert infos == []
    assert len(lines) == 1 and lines[0]['style'] == 'thr'
    radii = np.hypot(*np.array(lines[0]['pts']).T)
    assert np.allclose(radii, 3.0, atol=2e-3)
    assert abs(_sweep(lines[0]) - 1.5 * math.pi) < 0.05


def _mean_x(line):
    return round(float(np.mean([p[0] for p in line['pts']])), 6)


def test_a_tapped_hole_from_the_side_is_thick_minor_thin_major_and_one_end_line():
    lines, infos = xq._thread_lines([THREAD], (0, -1, 0), (1, 0, 0), (0, 0, 1), None, None, 1.0, 0.01, 0.01,
                                    wire=True)
    thick = sorted(_mean_x(ln) for ln in lines if ln['thread_part'] == 'minor')
    thin = sorted(_mean_x(ln) for ln in lines if ln['thread_part'] == 'major')
    ends = [ln for ln in lines if ln['thread_part'] == 'end']
    assert thick == [-2.5, 2.5] and all(ln['style'] == 'vis' for ln in lines if ln['thread_part'] == 'minor')
    assert thin == [-3.0, 3.0] and all(ln['style'] == 'thr' for ln in lines if ln['thread_part'] == 'major')
    assert len(ends) == 1 and all(abs(p[1]) < 1e-9 for p in ends[0]['pts'])  # at z=0, the bottom
    assert len(infos) == 1 and infos[0]['internal'] and infos[0]['pitch'] == 1.0


def test_a_screw_from_the_side_is_thick_major_thin_minor_and_its_end_line():
    lines, _infos = xq._thread_lines([SCREW], (0, -1, 0), (1, 0, 0), (0, 0, 1), None, None, 1.0, 0.01, 0.01,
                                     wire=True)
    assert sorted(_mean_x(ln) for ln in lines if ln['style'] == 'vis' and ln['thread_part'] == 'major') == [-3.0, 3.0]
    assert sorted(_mean_x(ln) for ln in lines if ln['style'] == 'thr') == [-2.5, 2.5]
    ends = sorted((ln for ln in lines if ln['thread_part'] == 'end'), key=lambda ln: ln['pts'][0][1])
    # z=0 is the tip, where the thread runs out: its outline closes the screw across the major diameter.
    # z=10 is where the thread stops on the shank: the thread-end line.
    assert [round(ln['pts'][0][1], 6) for ln in ends] == [0.0, 10.0]
    assert all(abs(abs(ln['pts'][0][0]) - 3.0) < 1e-9 and abs(abs(ln['pts'][-1][0]) - 3.0) < 1e-9 for ln in ends)


def test_a_slanted_screw_shows_both_ends_at_its_major_diameter():
    t = np.array([0.0, -0.8, 0.6])
    lines, _infos = xq._thread_lines([SCREW], t, (1, 0, 0), np.cross(t, (1, 0, 0)), None, None, 1.0, 0.01, 0.01,
                                     wire=True)
    assert len([ln for ln in lines if ln['thread_part'] == 'end' and ln['style'] == 'vis']) == 2


def test_thread_teeth_silhouettes_are_dropped_from_the_side():
    segs = np.array([[[3.0, 0, 5], [2.9, 0, 5.2]],     # on the thread: dropped
                     [[3.0, 0, 15], [3.0, 0, 16]],     # past the thread's end: kept
                     [[8.0, 0, 5], [8.0, 0, 6]]])      # far outside: kept
    assert list(xq._thread_zone(segs, [SCREW], [0])) == [True, False, False]


def test_the_thread_circle_is_drawn_where_a_chamfer_has_an_edge_too():
    rim = {'o': (0.0, 0.0, 10.0), 'r': 3.05}
    lines, _infos = xq._thread_lines([THREAD], (0, 0, 1), (1, 0, 0), (0, 1, 0), None, None, 1.0, 0.01, 0.01,
                                     wire=True, analytic=[rim])
    arc, = lines
    assert (arc['thread_part'], arc['style'], arc['end']) == ('arc', 'thr', [0.0, 0.0, 2.5, 3.0])
    edge = {'kind': 'circle', 'style': 'vis', 'c': (0.0, 0.0), 'r': 3.05}
    drawn = threads.on_paper([edge, arc], [], 1.0)          # on the sheet: the arc alone, clear of the bore
    assert len(drawn) == 1 and np.allclose(np.hypot(*np.array(drawn[0]['pts']).T), 3.5, atol=2e-3)


def test_side_threads_keep_their_two_lines_apart_on_paper():
    """handbuilt-cad DRAWING-RULES 16b (ADR-351)."""
    def thin(thread, scale):
        lines, infos = xq._thread_lines([thread], (0, -1, 0), (1, 0, 0), (0, 0, 1), None, None, 1.0, 0.01, 0.01, wire=True)
        return sorted(_mean_x(line) for line in threads.on_paper(lines, infos, scale) if line['style'] == 'thr')
    root = max(thin(SCREW, 10.0))
    assert max(thin(SCREW, 1.0)) == pytest.approx(3.0 - threads.GAP_MM) and root > 2.0
    assert max(thin(THREAD, 1.0)) == pytest.approx(2.5 + threads.GAP_MM) and max(thin(THREAD, 10.0)) == pytest.approx(3.0)
    assert thin(SCREW, 0.5) == thin(THREAD, 0.5) == []      # a crest under 1.6 mm on paper: no room, no symbol


def test_a_tilted_view_draws_a_threaded_hole_as_a_plain_one():
    t = np.array([0.0, -0.8, 0.6])
    lines, _infos = xq._thread_lines([THREAD], t, (1, 0, 0), np.cross(t, (1, 0, 0)), None, None, 1.0, 0.01, 0.01, wire=True)
    assert [line for line in lines if line['thread_part'] == 'arc'] == []


def test_thread_lines_keep_their_style():
    assert normalize_lines([{'kind': 'poly', 'style': 'thr', 'pts': [(0, 0), (1, 0)]}])[0]['style'] == 'thr'


def test_a_screw_end_on_keeps_its_major_circle_thick_and_its_minor_arc_thin():
    lines, _infos = xq._thread_lines([SCREW], (0, 0, 1), (1, 0, 0), (0, 1, 0), None, None, 1.0, 0.01, 0.01,
                                     wire=True)
    thick = [ln for ln in lines if ln['style'] == 'vis']
    thin = [ln for ln in lines if ln['style'] == 'thr']
    assert len(thick) == 1 and np.allclose(np.hypot(*np.array(thick[0]['pts']).T), 3.0, atol=2e-3)
    assert len(thin) == 1 and abs(_sweep(thin[0]) - 1.5 * math.pi) < 0.05


def test_a_slanted_screw_keeps_its_outline_lines():
    t = np.array([0.0, -0.8, 0.6])
    lines, infos = xq._thread_lines([SCREW], t, (1, 0, 0), np.cross(t, (1, 0, 0)), None, None, 1.0, 0.01, 0.01,
                                    wire=True)
    assert infos == [] and len([ln for ln in lines if ln['thread_part'] == 'major']) == 2


def test_a_round_edge_square_to_the_thread_stays():
    """The screw's tip circle and the shank under the head lie in the thread's zone but are real ends."""
    ring = np.array([[2.5 * math.cos(a), 2.5 * math.sin(a), 10.0] for a in np.linspace(0, 2 * math.pi, 40)])
    assert xq._end_circle(ring, [SCREW], [0])
    seam = np.array([[2.5, 0.0, z] for z in np.linspace(1.0, 9.0, 40)])
    assert not xq._end_circle(seam, [SCREW], [0])


def test_a_modeled_screw_keeps_its_tip_and_its_thread_end_in_every_view():
    import thread_parts as tp
    import tempfile
    from sheet2d.engines import normalize_lines  # noqa: F401
    path = os.path.join(tempfile.mkdtemp(), 'screw.step')
    tp.write_step(path, [(tp.screw(), 'M6 screw')])
    views, _ = xq._render(path, ['front', 'trimetric'], workers=1, small_pct=0)[:2]
    front = [ln for ln in views['front']['lines'] if ln.get('thread_part') == 'end']
    # Tip at z=16 and the thread's end near z=1, each across the major diameter (6 mm).
    ys = sorted(round(np.mean([p[1] for p in ln['pts']]), 1) for ln in front)
    assert len(ys) == 2 and ys[1] - ys[0] > 13
    for ln in front:
        xs = [p[0] for p in ln['pts']]
        assert max(xs) - min(xs) > 5.5
    assert len([ln for ln in views['trimetric']['lines'] if ln.get('thread_part') == 'end']) >= 2
