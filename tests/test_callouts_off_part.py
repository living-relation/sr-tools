"""The words of a hole, slot or radius callout never stand on the part: they go off its outline on the nearest clear side, on machined parts and
on flat patterns, and no leader runs through a corner of the part (ADR-384, handbuilt-cad DRAWING-RULES 108b; Daniel, 2026-12-26: "it has to be
off of the part off to the side")."""
import math

import pytest

from sheet2d import autodims
from sheet2d import draftcheck
from sheet2d import flatsheet as FS
from sheet2d import leads
from sheet2d import partdims as P
from sheet2d.commands import execute
from sheet2d.layoutcheck import element_box
from sheet2d.model import DrawingDocument
from sheet2d.viewsheet import register_view_geometry
from test_part_dimensions import _box, _hole

BLANK = (40.0, 80.0, 200.0, 180.0)


def around(solid=(), runs=(), folds=(), openings=(), strips=()):
    out = FS._Around.__new__(FS._Around)
    out.box, out.solid, out.runs, out.folds, out.strips = BLANK, list(solid), list(runs), list(folds), list(strips)
    out.openings = [(p, (min(q[0] for q in p), min(q[1] for q in p), max(q[0] for q in p), max(q[1] for q in p))) for p in openings]
    return out


def spot(p, r=3.0, words=('⌀6.0 THRU',), **more):
    """(the words' box, the leader) of the callout of a hole at p, or None."""
    got = FS._off_blank(list(words), [(tuple(map(float, p)), r)], around(**more), (12.0, 64.0, 300.0, 266.0))
    if got is None:
        return None
    tip, r, (x, y) = got
    side = 1 if tip[0] <= x else -1
    return autodims._text_box(list(words), x, y, side > 0), leads.bent(tip, (x, y), side, r)


@pytest.mark.parametrize('p, side', [((190, 130), 'right'), ((50, 130), 'left'), ((120, 172), 'above'), ((120, 88), 'below'), ((120, 130), None)])
def test_the_words_go_off_the_blank_on_the_nearest_side(p, side):
    t, path = spot(p)
    assert not autodims._hits(t, BLANK) and leads.problem(path) is None
    where = {'right': t[0] > BLANK[2], 'left': t[2] < BLANK[0], 'above': t[1] > BLANK[3], 'below': t[3] < BLANK[1]}
    assert where[side] if side else any(where.values())         # a hole in the middle of the blank too


def test_the_words_and_the_leader_keep_off_what_stands_beside_the_blank():
    there = (202.0, 100.0, 240.0, 160.0)
    t, path = spot((190, 130), solid=[there])
    assert not autodims._hits(t, BLANK) and not autodims._hits(t, there) and not any(autodims._seg_hits(p, q, there) for p, q in leads.legs(path))


def test_a_leader_goes_round_another_opening_and_rather_not_over_a_bend_line():
    window = [(194, 90), (198, 90), (198, 170), (194, 170)]
    _t, path = spot((185, 130), openings=[window])
    assert not around(openings=[window]).through(path)
    fold = ((196.0, 76.0), (196.0, 184.0))
    from sheet2d.callouts import crosses
    _t, path = spot((180, 165), folds=[fold])                   # right is nearer, above crosses nothing
    assert not any(crosses(p, q, *fold) for p, q in leads.legs(path))


def test_no_room_beside_the_blank_is_none():
    assert spot((120, 130), solid=[(0, 0, 38, 300), (202, 0, 440, 300), (0, 182, 440, 300), (0, 0, 440, 78)]) is None


def _plate(w, h, holes, scale=None):
    """A plain plate, 6 thick, drawn as a click makes it, with its Dimensions sheet."""
    doc = execute(None, 'add_sheet', {'id': 's1', 'name': 'Sheet 1'})['document']
    doc = execute(doc, 'set_drawing_units', {'units': 'mm', 'source': 'fusion'})['document']
    top = _box(0, 0, w, h) + [{'kind': 'circle', 'c': (x, y), 'r': d / 2, 'style': 'vis'} for x, y, d in holes]
    for name, lines, a, b, at in (('front', _box(0, 0, w, 6), w, 6, (30, 90)), ('top', top, w, h, (30, 130)), ('right', _box(0, 0, h, 6), h, 6, (250, 90))):
        key = register_view_geometry('off-%s-%s-%s:%s' % (w, h, holes, name), {'name': name, 'extent': (0.0, float(a), 0.0, float(b)), 'lines': lines})
        doc = execute(doc, 'place_view', {'sheet': 's1', 'id': 'v_' + name, 'x': at[0], 'y': at[1], 'w': a, 'h': b, 'geom': key, 'label': name.upper()})['document']
    return DrawingDocument.from_dict(execute(doc, 'part_dimensions', {
        'features': {'holes': [_hole(x, y, d) for x, y, d in holes], 'threads': []}, 'rounds': [], 'overall': True})['document'])


@pytest.mark.parametrize('w, h, d, ex, ey', [(110, 50, 5.5, 10, 6), (120, 40, 6.6, 10, 6), (90, 70, 5, 10, 6), (120, 20, 6, 15, 6), (60, 70, 8, 25, 6)])
def test_no_hole_notes_leader_runs_through_the_plates_corner(w, h, d, ex, ey):
    """Seen in work Fusion on 2026-12-27: a plain plate with two holes at 2:1, the leader exactly through the corner."""
    doc = _plate(w, h, [(ex, ey, d), (w - ex, ey, d)])
    sheet = P.dims_sheets(doc)[0]
    call, = [e for e in sheet['elements'] if e['type'] == 'hole']
    boxes = P._view_boxes(doc, sheet)
    path = leads.on_round(call, (call['x'], call['y']), 1 if call['ax'] <= call['x'] else -1)
    assert (boxes[0][2] - boxes[0][0]) / w == 2.0
    assert not autodims.at_corner(leads.legs(path), [(b[i], b[j]) for b in boxes for i in (0, 2) for j in (1, 3)])
    assert not any(autodims._hits(element_box(doc, call), b) for b in boxes)


def _said(doc):
    return [line for line, _s, _e in draftcheck._callouts_on_part(doc)]


def test_a_callout_left_on_the_part_is_listed():
    doc = _plate(110, 50, [(10, 6, 5.5), (100, 6, 5.5)])
    assert _said(doc) == []
    call = next(e for e in P.dims_sheets(doc)[0]['elements'] if e['type'] == 'hole')
    b = P._view_boxes(doc, P.dims_sheets(doc)[0])[0]
    call['x'], call['y'] = (b[0] + b[2]) / 2, (b[1] + b[3]) / 2
    line, = _said(doc)
    assert line.startswith('2X ⌀5.5 THRU stands on the part')


pytest.importorskip('OCP')
pytest.importorskip('vtk')
import bent_parts as B  # noqa: E402
from sheet2d import ownsize  # noqa: E402
from sheet2d import sheetmetal as SM  # noqa: E402
from test_flat_cutouts import slot_at  # noqa: E402
from test_formed_views import D, drawn  # noqa: E402


def test_every_callout_of_a_flat_pattern_stands_beside_the_blank(tmp_path):
    tools = slot_at(40, 60, 8, 24) + (B.box(70, 20, -5, 20, 20, 20), B.drill(12, 12, 3), B.drill(100, 85, 3), B.drill(60, 50, 2), B.drill(30, 30, 2))
    doc = D(drawn(tmp_path, B.cut(B.strip([120, 90, 40], w=100), *tools))[0])
    sheet = doc.sheets[-1]
    place = next(iter(draftcheck._places(doc, sheet).values()))[1]
    blank = P._view_box(place)
    rows = [h for h in ownsize.drawn(doc, sheet) if h['k'] in draftcheck.CALLED_OUT]
    assert {h['text'] for h in rows} == {'2X R4', '2X ⌀4 THRU', '2X ⌀6 THRU'} and not any(autodims._hits(h['box'], blank) for h in rows)
    assert _said(doc) == [] and SM.state(doc.properties)['cuts']
    # and no leader runs over another opening
    marks = next(e for e in sheet['elements'] if e.get('part') == 'marks')
    from sheet2d.canvas import Sheet
    FS.draw_item(Sheet(), doc, sheet, marks)
    (placed,), st = FS._PLACED.values(), SM.state(doc.properties)
    ring = FS._Around(st, place, [], [], [], blank)
    assert len(placed) == 3 and not any(ring.through(path) for _t, path, _at, _k in placed)
    assert all(math.dist(path[0], path[-1]) < 90 for _t, path, _at, _k in placed)
