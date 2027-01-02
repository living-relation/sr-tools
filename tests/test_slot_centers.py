"""A slot is its end radius and a place for each of its two radius centers, on every part, never its overall length (ADR-359, handbuilt-cad
DRAWING-RULES 53, 65, 81a). Every made-up part here is a plate or an angle with slots."""
import math

import pytest

from sheet2d import draftcheck
from sheet2d import flatsheet as FS
from sheet2d import partdims as P
from sheet2d.commands import execute
from sheet2d.model import DrawingDocument
from test_drafting_practice import _lines
from test_part_dimensions import SLOT, _drawing


def D(doc):
    return DrawingDocument.from_dict(doc)


@pytest.mark.parametrize('gap', (1.5, 3.0, 8.0, 40.0))
def test_a_slots_two_marks_never_touch(gap):
    ends = [(50.0, 50.0), (50.0 + gap, 50.0)]
    cut = {'kind': 'slot', 'w': 12.0, 'ends': ends, 'centers': [(c, 6.0) for c in ends]}
    marks = FS._marks_of({'cuts': True, 'blank': {'cuts': [cut]}})
    arms = [(c[0] - FS.CMARK_FRAC * r, c[0] + FS.CMARK_FRAC * r) for c, r in marks]
    assert [c[0] for c, _r in marks] == [50, 50 + gap] and all(a[1] < b[0] for a, b in zip(arms, arms[1:]))


def test_a_part_with_no_flat_pattern_gives_the_end_radius_and_both_centers():
    doc = D(_drawing('centers'))
    part = next(p for p in P._sheet_parts(doc, doc.sheets[1]) if p[0]['view'] == 'd_top')
    (text, tips, r), _boss = P.round_notes(part[3], 'mm')
    assert text == '2X R3.0' and r == 0 and sorted((round(u, 6), round(v, 6)) for u, v in tips) == [(SLOT['a'][0] - 3, 40.0), (SLOT['b'][0] + 3, 40.0)]       # on the arcs
    places = [[r['at'] for r in P.ordinates(P._all_parts(doc))[(part[0]['id'], axis)]] for axis in 'uv']
    assert {80.0, 92.0} <= set(places[0]) and 40.0 in places[1]


@pytest.mark.parametrize('words, listed', [('SLOT 6 X 18 THRU', True), ('6 X 18 THRU', True), ('2X 6.0 X 18.0', True), ('6 X 12 CENTER TO CENTER THRU', False), ('8 X 18', False)])
def test_an_overall_length_typed_in_a_note_is_listed(words, listed):
    doc = execute(_drawing('typed'), 'add_note', {'text': words})['document']
    assert any('overall length of a slot' in line for line, _s, _e in draftcheck._typed_slots(D(doc), 'mm')) == listed


def test_a_tolerance_typed_on_the_old_size_is_listed_until_the_new_one_has_it():
    doc = _drawing('left')
    el = next(e for s in doc['sheets'] for e in s['elements'] if e['type'] == 'part_dims' and e['view'] == 'd_top')
    tol = {'kind': 'pm', 'value': .1}
    el['own'] = [{'k': 'slot', 'p': [6.0, 18.0], 'tol': tol}]
    assert [ln for ln in _lines(doc) if 'no longer prints' in ln] == [
        "A tolerance typed on a slot 6 wide no longer prints: type it on its end radius if the slot still needs it (sheet 2)"]
    el['own'].append({'k': 'slot_end', 'p': [3.0], 'tol': tol})
    assert not [ln for ln in _lines(doc) if 'no longer prints' in ln]


pytest.importorskip('OCP')
pytest.importorskip('vtk')
import bent_parts as B  # noqa: E402
from sheet2d import sheetmetal as SM  # noqa: E402
from test_flat_cutouts import part, slot_at  # noqa: E402
from test_formed_views import drawn, on_flat  # noqa: E402
from test_unfold import _flat_sheet  # noqa: E402


def test_the_flat_pattern_reads_as_a_machined_part_does(tmp_path):
    """The two radius centers are marked and placed, the middle is not, and the callout is the end radius (Daniel, 2026-12-26: "The circle the
    slot one is the correct one for locating a slot")."""
    doc, _s = drawn(tmp_path, part(*slot_at(22, 16, 6, 20)))
    st = SM.state(D(doc).properties)
    assert sorted((round(c[0], 3), round(c[1], 3)) for c, _r in FS._marks_of(st)) == [(15, 16), (29, 16)]
    text = _flat_sheet(doc)
    assert on_flat(doc) == {} and '2X R3' in text and {'15', '29', '16'} <= set(text.split()) and '22' not in text.split()
    assert 'SLOT' not in text and 'CENTER TO CENTER' not in text and 'THRU' not in text


def slotted(*tools):
    return B.cut(B.box(0, 0, 0, 80, 50, 12), *tools)


def pocket(x, y, w, l, floor):
    """The tools of a slot from the top face of `slotted` down to `floor`."""
    h = l / 2 - w / 2
    return B.box(x - h, y - w / 2, floor, 2 * h, w, 40), B.drill(x - h, y, w / 2, floor, 40), B.drill(x + h, y, w / 2, floor, 40)


def on_top(tmp_path, part):
    """The slot callouts of the top view, and the sizes no view gives."""
    doc = placed_plate(tmp_path, part)
    what = next(p[3] for p in P._sheet_parts(doc, P.dims_sheets(doc)[0]) if p[0]['view'] == 'd_top')
    return sorted(t for t, _p, _r in P.round_notes(what, 'mm')), P.missing_sizes(doc)


def placed_plate(tmp_path, part):
    import generate_sheet
    from sheet2d.viewsheet import build_step_sheet
    from test_unfold import _step
    step = _step(tmp_path, part, 'part.step')
    doc = build_step_sheet(step, 'PLATE', key='slots-' + tmp_path.name, mode='exact', small_pct=0, units='mm')[0]
    return D(generate_sheet.place_part_dimensions(doc, step))


def test_a_slot_with_a_floor_gives_its_depth_beside_its_radius(tmp_path):
    notes, missing = on_top(tmp_path, slotted(*pocket(25, 15, 6, 20, 5), *pocket(25, 35, 6, 20, 5), *pocket(60, 25, 6, 20, -5)))
    assert notes == ['2X R3.0', '4X R3.0 ↧ 7.0'] and [m[1] for m in missing] == [0, 12]        # the depth gives the floor its size; sheet 1 the thickness


def test_a_slot_in_the_floor_of_a_wider_one_is_two_callouts(tmp_path):
    notes, missing = on_top(tmp_path, slotted(*pocket(40, 25, 12, 40, 8), *pocket(40, 25, 6, 34, 3)))
    assert notes == ['2X R3.0 ↧ 9.0', '2X R6.0 ↧ 4.0'] and [m[1] for m in missing] == [0, 12]


def test_a_depth_takes_its_own_tolerance(tmp_path):
    from sheet2d import ownsize
    doc = placed_plate(tmp_path, slotted(*pocket(25, 15, 6, 20, 5)))
    row, = [r for r in ownsize.readouts(doc, P.dims_sheets(doc)[0]) if 'R3' in r['text']]
    assert [p['name'] for p in row['parts']] == ['Size', 'Depth']
    out = execute(doc.to_dict(), 'set_dimension_tol', {'id': row['id'], 'part': 'depth', 'tol': {'kind': 'pm', 'value': .1}})['document']
    assert any('↧ 7' in r['text'] and '±0.1' in r['text'] for r in ownsize.readouts(D(out), P.dims_sheets(D(out))[0]))


def test_two_slot_ends_that_face_away_from_each_other_are_no_slot(tmp_path):
    """A rib between two open notches."""
    from vieweng.holes import _round_faces
    from vieweng.slots import blind_slots
    part = slotted(B.box(-5, 20, 5, 25, 10, 20), B.drill(20, 25, 5, 5, 20), B.box(60, 20, 5, 25, 10, 20), B.drill(60, 25, 5, 5, 20))
    assert blind_slots(part, _round_faces(part)) == []


def test_a_round_bite_out_of_an_edge_and_a_round_tab():
    """The bite's center is placed though it stands on the edge; a tab's round end is the blank's own outline."""
    arc = lambda c, a0, a1: {'kind': 'arc', 'c': c, 'r': 5.0, 'a0': a0, 'a1': a1}
    line = lambda a, b: {'kind': 'line', 'a': a, 'b': b}
    outer = [line((0, 0), (20, 0)), arc((25, 0), math.pi, 0), line((30, 0), (60, 0)), line((60, 0), (60, 20)), arc((55, 20), 0, math.pi), line((50, 20), (0, 20)), line((0, 20), (0, 0))]
    assert FS._notch_ends({'outer': outer, 'poly': SM.loop_points(outer)}) == [((25, 0), 5.0)]


def test_a_notch_with_a_round_end_gives_its_width_its_radius_and_that_radiuss_center(tmp_path):
    """Open to one side: width, end radius, the center of that radius from the edge (rule 53), its place across once: by its walls."""
    notch = (B.box(37, -5, -5, 6, 20, 20), B.drill(40, 15, 3.0, -5, 20))
    doc, _s = drawn(tmp_path, part(*notch))
    xs, ys = FS.ordinate_values(SM.state(D(doc).properties))
    assert {round(x, 1) for x in xs[:-1]} == {0.0, 37.0, 43.0} and 15.0 in {round(y, 3) for y in ys} and 'R3' in _flat_sheet(doc).split()
