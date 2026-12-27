"""A bend with a radius of its own gets it from the bend's open side, never across the sheet (handbuilt-cad DRAWING-RULES 54a, ADR-373).
Daniel, 2026-12-26: "placed on the inside of the bend so the leader doesn't cross over the body"."""
import math

import pytest

pytest.importorskip('OCP')

import bent_parts as B  # noqa: E402
from sheet2d import partdims  # noqa: E402
from sheet2d.anchors import to_sheet  # noqa: E402
from sheet2d.autodims import _seg_hits, _segments, _text_box  # noqa: E402
from sheet2d.callouts import crosses  # noqa: E402
from test_formed_views import D, drawn  # noqa: E402


def leaders(doc):
    """[(text, leader, text box, place, middle of the bend it points at)] of the radius callouts on the formed views."""
    d, out = D(doc), []
    for s in partdims.dims_sheets(d):
        parts = partdims._sheet_parts(d, s)
        for el, _v, place, what in parts:
            for text, path, (x, y), (k, _p, _n) in partdims._callouts(d, s, parts).get(el['id'], []):
                if k == 'radius':
                    near = min((math.dist(to_sheet(place, *p), path[0]), to_sheet(place, *c)) for g in what['radii'] for p, c in zip(g['at'], g['middles']))
                    out.append((text, path, _text_box([text], x, y, path[1][0] <= x), place, near[1]))
    return out


@pytest.mark.parametrize('segs', ([60, 90, 50, 90, 60], [70, 90, 60, -90, 50], [60, 120, 70, 60, 60]))
def test_the_leader_and_its_text_stay_in_the_open_side_of_the_bend(tmp_path, segs):
    doc, _step = drawn(tmp_path, B.strip(segs, r=[2.0, 5.0]))
    got = leaders(doc)
    assert sorted(t for t, *_x in got) == ['R2 INSIDE', 'R5 INSIDE']
    for _text, path, box, place, middle in got:
        tip = path[0]
        assert (path[1][0] - tip[0]) * (middle[0] - tip[0]) + (path[1][1] - tip[1]) * (middle[1] - tip[1]) > 0      # off the metal
        lines = [(to_sheet(place, *p), to_sheet(place, *q)) for p, q in _segments(place['geom'])]
        leg = math.dist(tip, path[1])
        start = tuple(tip[i] + (path[1][i] - tip[i]) * 0.3 / leg for i in (0, 1))
        assert not any(crosses(p, q, *seg) for p, q in ((start, path[1]), (path[1], path[2])) for seg in lines)
        assert not any(_seg_hits(*seg, box) for seg in lines)


def test_a_bend_with_no_room_inside_is_called_out_like_any_other(tmp_path):
    doc, _step = drawn(tmp_path, B.strip([12, 90, 10, 90, 12], r=[2.0, 3.0]))
    assert sorted(t for t, *_x in leaders(doc)) == ['R2 INSIDE', 'R3 INSIDE']


def test_a_drawing_issued_before_keeps_its_callouts_where_they_are(tmp_path):
    doc, _step = drawn(tmp_path, B.strip([60, 90, 50, 90, 60], r=[2.0, 5.0]))
    new = [path for _t, path, *_x in leaders(doc)]
    doc['properties'].pop('radius_in_bend')
    old = [path for _t, path, *_x in leaders(doc)]
    partdims.next_issue(doc['properties'])
    assert old != new and [path for _t, path, *_x in leaders(doc)] == new
