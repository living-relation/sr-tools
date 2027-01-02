"""A hole callout's leader keeps 1.5 mm of paper clear of every other hole where a place allows it (handbuilt-cad DRAWING-RULES 27b, ADR-397)."""
import math

import pytest

from sheet2d import leads
from sheet2d.autodims import HOLE_GAP, best_text, near_hole

HOLES = [((110., 130.), 2.), ((97., 137.), 4.), ((123., 137.), 4.), ((97., 123.), 4.)]
BOUNDS = (11., 11., 420., 268.)


def _gap(path, c, r):
    """The nearest a leader comes to a hole's edge."""
    return min(math.dist(c, (a[0] + (b[0] - a[0]) * i / 200, a[1] + (b[1] - a[1]) * i / 200)) for a, b in leads.legs(path) for i in range(201)) - r


@pytest.mark.parametrize('right', (True, False))
def test_a_leader_goes_round_the_holes_beside_its_own(right):
    _cost, x, y = best_text(['4X 4 THRU'], HOLES[0][0], right, [], BOUNDS, 6., None, 2., HOLES)
    path = leads.bent(HOLES[0][0], (x, y), 1 if x > 110 else -1, 2.)
    assert all(_gap(path, c, r) >= HOLE_GAP - .06 for c, r in HOLES[1:])


@pytest.mark.parametrize('y, found', ((130., 1), (136., 1), (136.6, 0)))
def test_one_through_a_hole_or_beside_it_counts(y, found):
    """Through it, 1 mm off its edge, 1.6 mm off; its own hole never does."""
    assert near_hole([((112., 130.), (150., 130.)), ((150., 130.), (156., 130.))], [((110., 130.), 2.), ((130., y), 5.)], (112., 130.)) == found


def test_the_flat_pattern_keeps_the_same_room(tmp_path):
    import bent_parts as B
    from sheet2d import flatsheet as FS
    from test_formed_views import D
    from test_unfold import _drawing
    pytest.importorskip('OCP')
    part = B.cut(B.strip([80, 90, 40]), B.drill(20, 30, 1.5), *[B.drill(x, y, 3) for x, y in ((12, 33), (20, 36.5), (28, 33), (12, 20), (60, 20))])
    doc = D(_drawing(tmp_path, part))
    from sheet2d.render import render_sheets
    FS._PLACED.clear()
    render_sheets(doc)
    from sheet2d import sheetmetal as SM
    from sheet2d.anchors import to_sheet, view_place
    sheet = next(s for s in doc.sheets if s['id'] == 'flat')
    place = view_place(doc, sheet, next(e for e in sheet['elements'] if e.get('id') == 'v_flat'))
    spots = [(to_sheet(place, *h['c']), h['d'] / 2 * place['s']) for h in SM.state(doc.properties)['blank']['holes']]
    paths = [path for rows in FS._PLACED.values() for _t, path, _at, key in rows if key[0] == 'hole']
    assert len(paths) == 2 and all(near_hole(leads.legs(p), spots, p[0]) == 0 for p in paths)
