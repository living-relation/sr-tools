"""A round-bottom groove that no view shows from its end is placed in the view that faces it, and its radius stands in a section across it (ADR-398,
handbuilt-cad rule 54c; the same parts as its `test_sizes_given.py`)."""
import os

import pytest

pytest.importorskip('OCP')

from OCP.BRepPrimAPI import BRepPrimAPI_MakeCylinder  # noqa: E402
from OCP.gp import gp_Ax2, gp_Dir, gp_Pnt  # noqa: E402

import bent_parts as B  # noqa: E402
import thread_parts as tp  # noqa: E402
from sheet2d import cutview, leads, partdims, troughs  # noqa: E402
from sheet2d.annotate import hole_callout_lines  # noqa: E402
from sheet2d.commands import execute  # noqa: E402
from sheet2d.model import DrawingDocument  # noqa: E402
from sheet2d.smartdim import text_of  # noqa: E402
from sheet2d.viewsheet import build_step_sheet, clear_view_geometry  # noqa: E402
from vieweng.features3d import model_features  # noqa: E402
from vieweng.holes import round_faces_of  # noqa: E402

needs_screen = pytest.mark.skipif(os.name != 'nt' and not os.environ.get('DISPLAY'), reason='needs a display')


def groove(x=23.5, y=30.0, z=20.0, r=1.3, long=13.0, way=(1, 0, 0)):
    return BRepPrimAPI_MakeCylinder(gp_Ax2(gp_Pnt(x, y, z), gp_Dir(*way)), r, long).Shape()


def block(tmp_path, *tools, name='p'):
    step, shape = str(tmp_path / (name + '.step')), B.box(0, 0, 0, 100, 60, 20)
    for tool in tools:
        shape = B.cut(shape, tool)
    tp.write_step(step, [(shape, name)])
    return step


def draw(step, **props):
    clear_view_geometry()
    doc, _r = build_step_sheet(step, 'PLATE', key='grooves', mode='exact', small_pct=0)
    for k, v in props.items():
        doc = execute(doc, k, v)['document']
    return execute(doc, 'part_dimensions', {'step': step, 'overall': True})['document']


def rows(doc):
    """Every ordinate of the Dimensions sheet, in mm."""
    d = DrawingDocument.from_dict(doc)
    return {round(i['value'], 2) for items in partdims.ordinates(partdims._all_parts(d)).values() for i in items if not i['hidden']}


def said(doc):
    """[(what kind of view, the callout)] of the radii on sections and their enlarged views, sheet by sheet."""
    d, out = DrawingDocument.from_dict(doc), []
    for s in d.sheets:
        kinds = {e['id']: e.get('kind') for e in s['elements'] if e['type'] == 'view'}
        got = [(kinds[e['view']], hole_callout_lines(e, d.properties)[0]) for e in s['elements'] if e['type'] == 'hole' and e['feature'].get('groove')]
        if got:
            out.append(got)
    return out


def checks(doc):
    """What Checks says of grooves and sizes; the thickness of the made-up block is left out, which no sheet of this test gives."""
    return [w for w in partdims.warnings(DrawingDocument.from_dict(doc)) if 'groove' in w or 'arc' in w or 'no size' in w and '20 from the low Z side' not in w or 'hole' in w and '20 from the low Z side' not in w]


def test_grooves_in_line_are_one_with_a_run_each_and_no_hole(tmp_path):
    step = block(tmp_path, groove(), groove(63.5))
    got = [f['groove'] for f in round_faces_of(step) if f.get('groove')]
    assert len(got) == 1 and got[0]['open'] == pytest.approx([0, 0, 1], abs=1e-6)
    assert [[round(t, 2) for t in run] for run in got[0]['runs']] == [[23.5, 36.5], [63.5, 76.5]]
    assert not model_features(step)['holes']


def test_a_groove_that_runs_out_at_an_end_or_a_slot_is_none(tmp_path):
    slot = (B.box(30, 25, -1, 20, 10, 30), groove(30, 30, -1, 5, 30, (0, 0, 1)), groove(50, 30, -1, 5, 30, (0, 0, 1)))
    for tools in ((groove(90, long=20),), slot):
        assert not [f for f in round_faces_of(block(tmp_path, *tools)) if f.get('groove')]


@needs_screen
def test_a_groove_is_placed_and_its_radius_goes_in_an_enlarged_section(tmp_path):
    doc = draw(block(tmp_path, groove()))
    assert {23.5, 36.5, 30.0} <= rows(doc) and not {28.7, 31.3} & rows(doc)
    assert said(doc) == [[('detail', 'R1.3')]] and checks(doc) == []
    d = DrawingDocument.from_dict(doc)
    sheet = next(s for s in d.sheets if s['id'].startswith('cut'))
    view = next(e for e in sheet['elements'] if e.get('kind') == 'detail')
    assert view['scale'] == '8:1' and leads.style(d) == 'bent' and not [w for _e, path in leads.of_sheet(d, sheet) for w in [leads.problem(path)] if w]
    call = next(e for e in sheet['elements'] if e['type'] == 'hole')
    assert call['mid'] == [pytest.approx(30.0, abs=.01), pytest.approx(20.0, abs=.01)] or call['mid'] == [pytest.approx(-30.0, abs=.01), pytest.approx(20.0, abs=.01)]


@needs_screen
def test_grooves_in_line_get_a_section_each_and_side_by_side_share_one(tmp_path):
    line = draw(block(tmp_path, groove(), groove(63.5)))
    assert {23.5, 36.5, 63.5, 76.5} <= rows(line) and said(line) == [[('detail', 'R1.3')]] * 2 and checks(line) == []
    beside = draw(block(tmp_path, groove(y=18), groove(), groove(y=42)))
    assert {18.0, 30.0, 42.0} <= rows(beside) and said(beside) == [[('detail', '3X R1.3')]] and checks(beside) == []
    far = draw(block(tmp_path, groove(y=5), groove(y=55)))         # a count is of what its view shows
    assert said(far) == [[('detail', 'R1.3')] * 2] and checks(far) == []


@needs_screen
def test_a_deep_groove_gets_the_height_of_its_center(tmp_path):
    doc = draw(block(tmp_path, B.box(23.5, 27, 17, 13, 6, 5), groove(z=17, r=3)))
    assert said(doc) == [[('section', 'R3')]] and checks(doc) == []
    d = DrawingDocument.from_dict(doc)
    sheet = next(s for s in d.sheets if s['id'].startswith('cut'))
    assert [text_of(d, sheet, e) for e in sheet['elements'] if e['type'] == 'dim'] == ['17']


@needs_screen
def test_a_groove_in_the_bottom_gets_a_view_of_that_face(tmp_path):
    doc = draw(block(tmp_path, groove(z=0)))
    views = {e['label'] for s in doc['sheets'] if s['id'].startswith('dims') for e in s['elements'] if e['type'] == 'view'}
    assert 'BOTTOM' in views and {23.5, 36.5, 30.0} <= rows(doc) and said(doc) == [[('detail', 'R1.3')]] and checks(doc) == []
    sheet = next(s for s in doc['sheets'] if s['id'].startswith('cut'))
    cut, view = (next(e for e in sheet['elements'] if test(e)) for test in (cutview.is_cut, lambda e: e.get('kind') == 'detail'))
    d = view['detail']
    assert d['label_y'] < d['cy'] - d['r'] and cut['y'] - cut['caption_drop'] < d['label_y'] - 2        # the circle and its letter stay off the section's name
    sheet = next(s for s in execute(doc, 'move_view', {'id': cut['id'], 'x': cut['x'] + 10, 'y': cut['y'] + 5})['document']['sheets'] if s['id'].startswith('cut'))
    now = next(e for e in sheet['elements'] if e.get('kind') == 'detail')['detail']
    assert (now['cy'] - d['cy'], now['label_y'] - d['label_y']) == (pytest.approx(5, abs=.01), pytest.approx(5, abs=.01))


@needs_screen
def test_what_the_engineer_says_wins(tmp_path):
    doc = draw(block(tmp_path, groove()), add_note={'text': 'GROOVE R1.3 X 13 LONG'})
    assert said(doc) == [] and checks(doc) == []


@needs_screen
def test_the_section_follows_the_model_and_a_deleted_one_stays_deleted(tmp_path):
    doc = draw(block(tmp_path, groove()))
    moved = execute(doc, 'update_views', {'step': block(tmp_path, groove(x=33.5, r=3), name='q')})['document']
    assert said(moved) == [[('section', 'R3')]] and {33.5, 46.5} <= rows(moved) and checks(moved) == []
    gone = execute(moved, 'update_views', {'step': block(tmp_path, groove(x=33.5, r=3, long=67), name='r')})['document']
    assert said(gone) == [] and not [s for s in gone['sheets'] if s['id'].startswith('cut')]
    cut = next(e for s in doc['sheets'] for e in s['elements'] if cutview.is_cut(e))
    less = execute(execute(doc, 'delete_view', {'id': cut['id']})['document'], 'part_dimensions', {'step': block(tmp_path, groove())})['document']
    assert said(less) == [] and [w for w in checks(less) if w.startswith('R1.3 round-bottom groove has no radius')]
    assert troughs.KEY in less['properties']
