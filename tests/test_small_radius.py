"""A radius too small to read where its sizes stand is called out in a larger view of the same side, with a center mark (handbuilt-cad DRAWING-RULES 54b, ADR-391)."""
import os

import pytest

pytest.importorskip('OCP')

from OCP.BRepPrimAPI import BRepPrimAPI_MakeCylinder  # noqa: E402
from OCP.gp import gp_Ax2, gp_Dir, gp_Pnt  # noqa: E402

import bent_parts as B  # noqa: E402
from drawing_editor.session import Session  # noqa: E402
from sheet2d import canvas, partdims  # noqa: E402
from sheet2d.commands import execute  # noqa: E402
from sheet2d.model import DrawingDocument  # noqa: E402
from sheet2d.render import render_sheets  # noqa: E402
from test_counts_in_their_view import draw  # noqa: E402

pytestmark = pytest.mark.skipif(os.name != 'nt' and not os.environ.get('DISPLAY'), reason='needs a display')

bore = lambda at, way, r: BRepPrimAPI_MakeCylinder(gp_Ax2(gp_Pnt(*at), gp_Dir(*way)), r, 400).Shape()


def block(r):
    """150 x 100 x 40, a hole in three sides, its four upright edges rounded to r: 1:1 on sheet 1, 1:1.5 with its sizes."""
    from OCP.BRepAdaptor import BRepAdaptor_Curve
    from OCP.BRepFilletAPI import BRepFilletAPI_MakeFillet
    from vieweng.unfold import _shapes
    s = B.box(0, 0, 0, 150, 100, 40)
    made, done = BRepFilletAPI_MakeFillet(s), []
    for e in _shapes(s, 'Edge'):
        if abs(BRepAdaptor_Curve(e).Line().Direction().Z()) > .99 and not any(e.IsSame(q) for q in done):
            done.append(e)
            made.Add(r, e)
    return B.cut(made.Shape(), bore((30, 40, -1), (0, 0, 1), 6), bore((-1, 40, 20), (1, 0, 0), 5), bore((120, -1, 20), (0, 1, 0), 4))


def printed(doc):
    """[the texts of each sheet]."""
    return [[it[3] for it in c.items if it[0] == 'tx'] for c in render_sheets(DrawingDocument.from_dict(doc))]


def callouts(doc):
    return [[t for t in texts if t.startswith('4X R')] for texts in printed(doc)]


def moved(doc):
    return [e for s in doc['sheets'] for e in s['elements'] if e['type'] == 'part_radii']


@pytest.fixture
def marks(monkeypatch):
    """Every center mark drawn: (x, y, its radius), sheet mm."""
    seen, real = [], canvas.draw_center_mark
    monkeypatch.setattr(canvas, 'draw_center_mark', lambda sh, x, y, r, *a, **k: (seen.append((x, y, r)), real(sh, x, y, r, *a, **k))[1])
    return seen


def test_a_small_radius_goes_to_the_larger_view_of_the_same_side(tmp_path, marks):
    doc = draw(tmp_path, block(2.5))
    assert callouts(doc) == [['4X R2.5'], []] and len(moved(doc)) == 1
    assert len([m for m in marks if m[2] == pytest.approx(2.5)]) == 1          # on the radius the arrow points to, not on all four
    assert not any('R2.5' in w for w in partdims.warnings(DrawingDocument.from_dict(doc)))


def test_a_radius_large_enough_stays_with_the_other_sizes(tmp_path, marks):
    doc = draw(tmp_path, block(8.0))
    assert callouts(doc) == [[], ['4X R8']]
    assert len([m for m in marks if m[2] == pytest.approx(8 / 1.5)]) == 1


def test_it_comes_back_when_the_other_view_is_no_longer_larger(tmp_path):
    """The size never disappears: the view it stood on is drawn small, or is gone."""
    doc = draw(tmp_path, block(2.5))
    small = execute(doc, 'set_sheet_scale', {'sheet': 's1', 'scale': '1:2'})['document']
    assert callouts(small) == [[], ['4X R2.5']]
    first = doc['sheets'][0]
    first['elements'] = [e for e in first['elements'] if e['id'] != moved(doc)[0]['view']]
    assert callouts(doc) == [[], ['4X R2.5']]


def test_it_moves_when_the_engineer_makes_its_view_smaller_and_back(tmp_path):
    """Seen in work Fusion (T24): a radius that was large enough stayed on the Dimensions view after that was made smaller by hand."""
    doc = draw(tmp_path, block(4.0))
    assert callouts(doc) == [[], ['4X R4']]
    small = execute(doc, 'set_sheet_scale', {'sheet': 'dims', 'scale': '1:4'})['document']
    assert callouts(small) == [['4X R4'], []]
    assert callouts(execute(small, 'set_sheet_scale', {'sheet': 'dims', 'scale': '1:1.5'})['document']) == [[], ['4X R4']]


def test_a_model_change_moves_it_again(tmp_path):
    doc = draw(tmp_path, block(8.0))
    doc = draw(tmp_path, block(2.5), 'again', before=doc)
    assert callouts(doc) == [['4X R2.5'], []] and len(moved(doc)) == 1
    doc = draw(tmp_path, block(8.0), 'more', before=doc)
    assert callouts(doc) == [[], ['4X R8']]


def test_the_engineer_gives_it_a_tolerance_where_it_stands(tmp_path):
    ses = Session(draw(tmp_path, block(2.5)))
    ses.command('set_sheet', {'sheet': 's1'})
    size, = [s for s in ses.scene()['sizes'] if s['text'] == '4X R2.5']
    assert ses.command('set_dimension_tol', {'id': size['id'], 'tol': {'kind': 'pm', 'value': .1}})['text'] == '4X R2.5 ±0.1'
    assert callouts(ses.doc) == [['4X R2.5 ±0.1'], []]


def test_center_marks_turned_off_on_the_view_leave_the_radius_without_one(tmp_path, marks):
    doc = draw(tmp_path, block(2.5))
    next(e for e in doc['sheets'][0]['elements'] if e['id'] == moved(doc)[0]['view'])['center_marks'] = False
    marks.clear()
    assert callouts(doc)[0] == ['4X R2.5'] and not [m for m in marks if m[2] == pytest.approx(2.5)]


def test_the_flat_pattern_marks_the_radius_its_arrow_points_to(tmp_path, marks):
    from test_flat_cutouts import _drawing, _flat_sheet, part
    cutter = B.box(50, 12, -5, 22, 30, 20)
    from OCP.BRepAdaptor import BRepAdaptor_Curve
    from OCP.BRepFilletAPI import BRepFilletAPI_MakeFillet
    from vieweng.unfold import _shapes
    made, done = BRepFilletAPI_MakeFillet(cutter), []
    for e in _shapes(cutter, 'Edge'):
        if abs(BRepAdaptor_Curve(e).Line().Direction().Z()) > .99 and not any(e.IsSame(q) for q in done):
            done.append(e)
            made.Add(4.0, e)
    doc = _drawing(tmp_path, part(made.Shape()))
    marks.clear()
    assert '4X R4' in _flat_sheet(doc) and len([m for m in marks if m[2] > 1]) == 1
