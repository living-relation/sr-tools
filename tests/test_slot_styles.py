"""The engineer may pick another way to size the slots of a drawing, one way for the whole drawing and never by how the part is made
(handbuilt-cad DRAWING-RULES 53a, ADR-359). Daniel, 2026-12-26: "You can allow multiple ways to detail slots because there is more than one way"."""
import pytest

from sheet2d import draftcheck, ownsize
from sheet2d import flatsheet as FS
from sheet2d import partdims as P
from sheet2d import slotstyle
from sheet2d.commands import execute
from sheet2d.model import DrawingDocument
from test_part_dimensions import SLOT, _drawing


def D(doc):
    return DrawingDocument.from_dict(doc)


def picked(doc, style, marks=None):
    return execute(doc, 'set_slots', dict({'slot_style': style}, **({'slot_marks': marks} if marks else {})))['document']


def texts(doc, number=1):
    return [r['text'] for r in ownsize.readouts(D(doc), D(doc).sheets[number])]


def places(doc):
    doc = D(doc)
    ident = next(p[0]['id'] for p in P._sheet_parts(doc, doc.sheets[1]) if p[0]['view'] == 'd_top')
    return {r['at'] for r in P.ordinates(P._all_parts(doc))[(ident, 'u')]}


# the slot of the made-up plate: 6 wide, 12 between its radius centers (80 and 92), through
@pytest.mark.parametrize('style, says, never', [
    ('radius', ['2X R3'], ['SLOT 6']),
    ('center_to_center', ['SLOT 6 X 12 CENTER TO CENTER THRU'], ['R3', 'OVERALL']),
    ('overall', ['SLOT 6 X 18 OVERALL THRU'], ['R3', 'CENTER TO CENTER']),
    ('separate', ['6 THRU', '12'], ['SLOT 6', 'R3'])])
def test_each_way_on_a_part_with_no_flat_pattern(style, says, never):
    doc = picked(_drawing('style-' + style), style)
    got = texts(doc)
    assert all(s in got for s in says) and not any(n in t for n in never for t in got)
    assert {80.0, 86.0, 92.0} & places(doc) == ({80.0, 92.0} if style == 'radius' else {86.0})
    assert not [m for m in draftcheck._slots(D(doc))]


def test_the_default_leaves_nothing_in_the_drawing():
    doc = _drawing('plain')
    assert picked(picked(doc, 'overall', 'ends'), 'radius', 'all')['properties'] == doc['properties']


@pytest.mark.parametrize('args', [{'slot_style': 'tangent'}, {'slot_marks': 'none'}])
def test_a_way_that_does_not_exist_is_refused(args):
    with pytest.raises(ValueError, match='use one of'):
        execute(_drawing('wrong'), 'set_slots', args)


@pytest.mark.parametrize('style, marks, at', [('radius', 'center', [80, 92]), ('center_to_center', None, [80, 86, 92]), ('overall', 'ends', [80, 92]), ('separate', 'center', [86])])
def test_which_centers_get_a_cross(monkeypatch, style, marks, at):
    from sheet2d import render, viewsheet
    from sheet2d.anchors import to_sheet
    doc, drawn = D(picked(_drawing('marks'), style, marks)), []
    monkeypatch.setattr(viewsheet, 'draw_center_mark', lambda sh, x, y, r: drawn.append((round(x, 2), round(y, 2))))
    render.render_sheets(doc)
    place = next(p[2] for p in P._sheet_parts(doc, doc.sheets[1]) if p[0]['view'] == 'd_top')
    spots = {x: tuple(round(v, 2) for v in to_sheet(place, x, SLOT['a'][1])) for x in (80, 86, 92)}
    assert [x for x, p in spots.items() if p in drawn] == at


def test_the_two_dimensions_stand_clear_and_take_a_tolerance():
    from sheet2d.autodims import _hits
    doc = picked(_drawing('pair'), 'separate')
    rows = ownsize.readouts(D(doc), D(doc).sheets[1])
    ours = [r for r in rows if r['text'] in ('6 THRU', '12') and 'slot_' in r['id']]
    assert len(ours) == 2 and not any(_hits(a['box'], b['box']) for a in ours for b in rows if a is not b)
    out = execute(doc, 'set_dimension_tol', {'id': next(r['id'] for r in ours if 'THRU' in r['text']), 'tol': {'kind': 'pm', 'value': .1}})['document']
    assert any('±0.1' in t and 'THRU' in t for t in texts(out))
    assert [t for _s, _e, t in ownsize.lost(D(picked(out, 'radius')))]          # and Checks says so when that size no longer prints


def test_a_slot_that_leans_keeps_its_callout_with_its_angle():
    ends = ((0.0, 0.0), (17.3205, 10.0))
    props = {'slot_style': 'separate'}
    assert not slotstyle.in_pair(ends, props) and slotstyle.in_pair(((0, 0), (0, 9)), props)
    text, _key = slotstyle.callout({}, ends, 4.0, 0.0, 'mm', props)
    assert text.split('\n') == ['SLOT 8.0 X 20.0 CENTER TO CENTER THRU', '30° TO HORIZONTAL']


def test_a_typed_overall_length_that_says_so_is_fine():
    doc = execute(_drawing('typed'), 'add_note', {'text': 'SLOT 6 X 18 OVERALL THRU'})['document']
    assert draftcheck._typed_slots(D(doc), 'mm') == []


def test_the_sheet_tab_offers_it_on_a_part_only():
    from sheet2d.scene import build_scene
    doc = _drawing('scene')
    s = build_scene(D(doc), 's1')['slots']
    assert s['style'] == 'radius' and [w[0] for w in s['styles']] == ['radius', 'center_to_center', 'overall', 'separate']
    bare = execute(None, 'add_sheet', {'id': 's1', 'name': 'Sheet 1'})['document']
    assert build_scene(D(bare), 's1')['slots'] is None


pytest.importorskip('OCP')
pytest.importorskip('vtk')
from sheet2d import sheetmetal as SM  # noqa: E402
from test_flat_cutouts import part, slot_at  # noqa: E402
from test_formed_views import drawn  # noqa: E402
from test_slot_centers import placed_plate, pocket, slotted  # noqa: E402
from test_unfold import _flat_sheet  # noqa: E402


def test_each_way_on_a_flat_pattern(tmp_path):
    doc, _s = drawn(tmp_path, part(*slot_at(22, 16, 6, 20)))
    for style, says, never in (('center_to_center', ['SLOT 6 X 14', 'CENTER TO CENTER', 'LOCATED BY THEIR CENTERS'], ['R3']),
                               ('overall', ['SLOT 6 X 20 OVERALL THRU'], ['R3', 'CENTER TO CENTER']), ('separate', ['6 THRU', '14'], ['SLOT 6', 'R3'])):
        got = picked(doc, style)
        text = ' '.join(_flat_sheet(got).split())
        assert all(s in text for s in says) and not any(n in text for n in never), (style, text)
        st = SM.state(D(got).properties)
        assert 22.0 in [round(v, 3) for v in FS.ordinate_values(st)[0]] and not {15.0, 29.0} & {round(v, 3) for v in FS.ordinate_values(st)[0]}
        assert sorted(round(c[0], 3) for c, _r in FS._marks_of(st)) == [15, 22, 29]
        assert not [ln for ln, _s, _e in draftcheck._slots(D(got))]


@pytest.mark.parametrize('style, says', [('center_to_center', 'SLOT 6 X 14 CENTER TO CENTER ↧ 7'), ('separate', '6 ↧ 7')])
def test_a_slot_with_a_floor_gives_its_depth_in_every_way(tmp_path, style, says):
    doc = placed_plate(tmp_path, slotted(*pocket(25, 15, 6, 20, 5)))
    out = D(picked(doc.to_dict(), style))
    assert says in [r['text'] for r in ownsize.readouts(out, P.dims_sheets(out)[0])]
    assert [m[1] for m in P.missing_sizes(out)] == [0, 12]
