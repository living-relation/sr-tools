"""Every tag of a hole table reads as its own hole's (handbuilt-cad DRAWING-RULES 52, ADR-400): at the hole, in it, or led to it."""
import math

import pytest

from sheet2d import flatsheet as FS
from sheet2d import partdims as P
from sheet2d import sheetmetal as SM
from sheet2d import tabletags as T
from sheet2d.autodims import Grid
from sheet2d.commands import execute
from sheet2d.font import text_width_mm
from sheet2d.model import DrawingDocument
from sheet2d.render import render_sheets
from test_part_dimensions import _drawing, _hole
from test_sheet_metal import drawing, facts

ROOM = (0.0, 0.0, 200.0, 200.0)


def _rect(x, y, w, h):
    return [(x - w / 2, y - h / 2), (x + w / 2, y - h / 2), (x + w / 2, y + h / 2), (x - w / 2, y + h / 2)]


def _settle(own, others=(), lines=()):
    return T.settle([('D%d' % i, s[:2], s) for i, s in enumerate(own, 1)], list(own) + list(others), Grid(lines), ROOM)


def _box(spot):
    tag, x, y, h = spot[:4]
    return x, y, x + text_width_mm(tag, h), y + h


def _reads(spots, own, others=()):
    """Every tag is at its own hole, or its leader's arrow is on it."""
    for s, mine in zip(spots, own):
        rest = [o for o in list(own) + list(others) if o is not mine]
        if s[4]:
            assert abs(math.dist(s[4][0], mine[:2]) - mine[2]) < 1e-6, s[0]
            assert all(T._clear_of(leg, o) > 0 for leg in zip(s[4], s[4][1:]) for o in rest), s[0]
        else:
            assert not T.misread(_box(s), mine, rest), s[0]


def test_a_tag_by_another_feature_is_misread():
    """handbuilt-cad's case: the tag stood past its own hole, by the slot there."""
    hole, slot = (50.0, 50.0, 2.2), _rect(50.0, 65.0, 7.0, 10.0)
    assert T.misread((48.0, 57.0, 52.0, 59.0), hole, [slot])
    assert not T.misread((48.0, 53.0, 52.0, 55.0), hole, [slot])
    assert T.misread((70.0, 49.0, 74.0, 51.0), hole, [])            # alone, but too far away to belong to it
    assert not T.misread((49.0, 49.0, 51.0, 51.0), hole, [slot])    # in it


def test_rows_of_holes_beside_slots_keep_their_tags():
    own = [(40.0 + 9 * i, 50.0 + 6.3 * j, 2.2) for j in range(2) for i in range(4)]
    slots = [_rect(40.0 + 9 * i, 65.0, 7.4, 10.0) for i in range(4)]
    spots = _settle(own, slots)
    _reads(spots, own, slots)
    assert all(s[5] for s in spots) and len({s[3] for s in spots}) == 1         # one letter height in a table
    boxes = [_box(s) for s in spots]
    assert not any(T._meet(a, b) for i, a in enumerate(boxes) for b in boxes[:i])


def test_a_line_between_a_tag_and_its_hole_is_kept_out():
    """A hole at the foot of a wall: the tag stays on its own side of the line."""
    wall = (0.0, 53.0, 200.0, 53.2)
    (spot,) = _settle([(50.0, 50.0, 2.0)], lines=[wall])
    assert spot[2] + spot[3] < 53.0 and spot[4] is None


def test_no_room_at_the_hole_gives_a_leader():
    own = [(50.0, 50.0, 1.0)]
    ring = [(50.0 + 4.0 * math.cos(t), 50.0 + 4.0 * math.sin(t), 1.0) for t in [math.pi / 4 * k for k in range(8)]]
    spots = _settle(own, ring)
    _reads(spots, own, ring)
    assert spots[0][4] and spots[0][5] and T.unclear(spots, 'top view') == []


def test_nothing_fits_is_said_in_checks():
    own = [(50.0, 50.0, 1.0)]
    wall = [(x / 2.0, y / 2.0, x / 2.0 + .4, y / 2.0 + .4) for x in range(40, 160) for y in range(40, 160)]
    spots = _settle(own, lines=wall)
    assert not spots[0][5]
    assert T.unclear(spots, 'top view') == ['hole table: D1 in the top view has no clear place at its own hole: give the view a larger scale']


def test_outlines_finds_a_pocket_and_a_slot_but_no_open_line():
    line = lambda *p: {'kind': 'poly', 'style': 'vis', 'pts': list(p)}
    lines = [line((0, 0), (4, 0)), line((4, 0), (4, 3)), line((0, 3), (4, 3)), line((0, 3), (0, 0)), line((9, 9), (12, 9)),
             line((20, 2), (30, 2)), line((30, -2), (20, -2)), {'kind': 'arc', 'style': 'vis', 'c': (30, 0), 'r': 2.0, 'a0': -math.pi / 2, 'a1': math.pi / 2},
             {'kind': 'arc', 'style': 'vis', 'c': (20, 0), 'r': 2.0, 'a0': math.pi / 2, 'a1': 1.5 * math.pi}, {'kind': 'circle', 'style': 'vis', 'c': (50, 0), 'r': 1.5}]
    place = {'cx': 0.0, 'cy': 0.0, 'uc': 0.0, 'vc': 0.0, 's': 1.0}
    got = T.outlines({'lines': lines}, place)
    assert len(got) == 3 and (50.0, 0.0, 1.5) in got
    assert [T.holds(s, (2.0, 1.0)) for s in got].count(True) == 1 and [T.holds(s, (31.5, 0.0)) for s in got].count(True) == 1


@pytest.mark.parametrize('pitch', [4.0, 6.0, 9.0])
def test_the_dimensions_sheet_places_every_tag_at_its_hole(pitch):
    many = [_hole(8.0 + pitch * i, 6.0 + pitch * j, 2.4) for i in range(6) for j in range(3)]
    d = DrawingDocument.from_dict(_drawing('tags%d' % pitch, holes=many, rounds=[]))
    (table,) = P._tables(d, d.sheets[1], P._sheet_parts(d, d.sheets[1]))
    spots = P._tag_spots(table)
    from sheet2d.anchors import to_sheet
    own = [tuple(to_sheet(table['place'], *c)) + (r * table['place']['s'],) for _t, c, r in table['tags']]
    _reads(spots, own)
    assert all(s[5] for s in spots) and not any('hole table: ' in w for w in P.warnings(d))
    printed = [i[3] for i in render_sheets(d)[1].items if i[0] == 'tx']
    assert all(printed.count(s[0]) == 2 for s in spots)         # on the view and in the table


def test_the_flat_pattern_places_every_tag_at_its_hole():
    f = facts()
    f['flat']['loops'] += [{'outer': False, 'edges': [{'kind': 'circle', 'c': [60 + 4 * i, 20 + 4 * j], 'r': 1.2}]} for i in range(6) for j in range(3)]
    d = DrawingDocument.from_dict(execute(drawing(), 'sheet_metal', {'facts': f})['document'])
    st = SM.state(d.properties)
    from sheet2d.anchors import to_sheet, view_place
    sheet = next(s for s in d.sheets if s['id'] == FS.SHEET)
    place = view_place(d, sheet, next(e for e in sheet['elements'] if e['id'] == FS.VIEW))
    spots = FS._hole_tags(st, place)
    at = {'%s%d' % (g, n): c for g, _w, cs in FS.hole_groups(st) for n, c in enumerate(cs, 1)}
    own = [tuple(to_sheet(place, *at[s[0]])) + (next(h['d'] for h in st['blank']['holes'] if h['c'] == at[s[0]]) / 2 * place['s'],) for s in spots]
    assert len(spots) == len(at) > 12 and all(s[5] for s in spots) and FS.tag_warnings(d) == []
    _reads(spots, own)


def test_no_hole_shares_a_bends_name():
    """On a flat pattern B1, B2 are the bends, so the second hole size is C (seen in work Fusion: a bend and a hole both B1)."""
    st = dict(units='mm', blank=dict(holes=[dict(d=4.5, c=(5.0, 5.0)), dict(d=5.5, c=(15.0, 5.0)), dict(d=6.6, c=(25.0, 5.0))], cuts=[], slots=[]), bends=[{'id': 'B1'}])
    assert [g[0] for g in FS.hole_groups(st)] == ['A', 'C', 'D']
    assert [g[0] for g in FS.hole_groups(dict(st, bends=[]))] == ['A', 'B', 'C']
