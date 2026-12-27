"""A slot is sized by the distance between its two radius centers, never by its overall length (ADR-359, handbuilt-cad DRAWING-RULES 53, 65,
81a). Every made-up part here is a plate or an angle with slots."""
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
def test_a_slots_three_marks_never_touch(gap):
    cut = {'c': (50 + gap / 2, 50.0), 'w': 12.0, 'ends': [(50.0, 50.0), (50.0 + gap, 50.0)]}
    marks = FS._marks_of({'cuts': True, 'blank': {'cuts': [cut]}})
    arms = [(c[0] - FS.CMARK_FRAC * r, c[0] + FS.CMARK_FRAC * r) for c, r in marks]
    assert [c[0] for c, _r in marks] == [50, 50 + gap / 2, 50 + gap] and all(a[1] < b[0] for a, b in zip(arms, arms[1:]))


def test_a_part_with_no_flat_pattern_gives_the_end_radius_and_both_centers():
    doc = D(_drawing('centers'))
    part = next(p for p in P._sheet_parts(doc, doc.sheets[1]) if p[0]['view'] == 'd_top')
    (text, tips, r), _boss = P.round_notes(part[3], 'mm')
    assert text == '2X R3.0' and r == 0 and sorted((round(u, 6), round(v, 6)) for u, v in tips) == [(SLOT['a'][0] - 3, 40.0), (SLOT['b'][0] + 3, 40.0)]       # on the arcs
    places = [[r['at'] for r in P.ordinates(P._all_parts(doc))[(part[0]['id'], axis)]] for axis in 'uv']
    assert {80.0, 92.0} <= set(places[0]) and 40.0 in places[1]


@pytest.mark.parametrize('words, listed', [('SLOT 6 X 18 THRU', True), ('2X SLOT 6.0 X 18.0', True), ('SLOT 6 X 12 CENTER TO CENTER THRU', False), ('SLOT 8 X 18', False)])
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


def test_the_flat_pattern_marks_both_radius_centers_and_the_middle(tmp_path):
    doc, _s = drawn(tmp_path, part(*slot_at(22, 16, 6, 20)))
    st = SM.state(D(doc).properties)
    assert sorted((round(c[0], 3), round(c[1], 3)) for c, _r in FS._marks_of(st)) == [(15, 16), (22, 16), (29, 16)]
    assert on_flat(doc) == {'SLOT 6 X 14 CENTER TO CENTER THRU': 1} and '15' not in _flat_sheet(doc).split()      # one place: its middle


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
    assert {round(x, 1) for x in xs[:-1]} == {0.0, 37.0, 43.0} and 15.0 in {round(y, 3) for y in ys} and 'R3 INSIDE' in _flat_sheet(doc)
