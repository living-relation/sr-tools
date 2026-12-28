"""A count on a corner radius covers only the corners its own view shows, and a part is dimensioned the same however it is made
(handbuilt-cad DRAWING-RULES 54, 50e; ADR-387)."""
import os

import pytest

pytest.importorskip('OCP')

from OCP.BRepAdaptor import BRepAdaptor_Curve  # noqa: E402
from OCP.BRepAlgoAPI import BRepAlgoAPI_Fuse  # noqa: E402
from OCP.BRepFilletAPI import BRepFilletAPI_MakeFillet  # noqa: E402
from OCP.BRepPrimAPI import BRepPrimAPI_MakeCylinder  # noqa: E402
from OCP.gp import gp_Ax2, gp_Dir, gp_Pnt  # noqa: E402

import bent_parts as B  # noqa: E402
import thread_parts as tp  # noqa: E402
from sheet2d import partdims  # noqa: E402
from sheet2d.commands import execute  # noqa: E402
from sheet2d.model import DrawingDocument  # noqa: E402
from sheet2d.render import render_sheets  # noqa: E402
from sheet2d.viewsheet import build_step_sheet, clear_view_geometry  # noqa: E402
from vieweng.unfold import _shapes  # noqa: E402

pytestmark = pytest.mark.skipif(os.name != 'nt' and not os.environ.get('DISPLAY'), reason='needs a display')


def base(r=8.0):
    """A 100 x 60 x 12 plate with its four upright edges rounded."""
    s = B.box(0, 0, 0, 100, 60, 12)
    made, done = BRepFilletAPI_MakeFillet(s), []
    for e in _shapes(s, 'Edge'):
        if abs(BRepAdaptor_Curve(e).Line().Direction().Z()) > .99 and not any(e.IsSame(q) for q in done):
            done.append(e)
            made.Add(r, e)
    return made.Shape()


def fused(*shapes):
    out = shapes[0]
    for s in shapes[1:]:
        out = BRepAlgoAPI_Fuse(out, s).Shape()
    return out


UPRIGHT = lambda: B.box(0, 0, 12, 12, 60, 50)       # a square upright over the two left corners


def draw(tmp_path, shape, name='part', note=None, before=None):
    step = str(tmp_path / (name + '.step'))
    tp.write_step(step, [(shape, name)])
    if before:
        return execute(before, 'update_views', {'step': step})['document']
    clear_view_geometry()
    doc, _r = build_step_sheet(step, 'PART', key=name, mode='exact', small_pct=0)
    if note:
        doc = execute(doc, 'add_note', {'text': note})['document']
    return execute(doc, 'part_dimensions', {'step': step, 'overall': True})['document']


def radii(doc):
    d = DrawingDocument.from_dict(doc)
    return {view['id']: said for _el, view, _p, what in partdims._all_parts(d) for said in [[n[0] for n in partdims.round_notes(what, 'mm') if n[0].lstrip('0123456789X ').startswith('R')]] if said}


def covered(doc):
    return [w.split(' has ')[0] for w in partdims.warnings(DrawingDocument.from_dict(doc)) if 'shows its arc' in w]


def test_the_count_goes_in_the_view_that_shows_every_corner(tmp_path):
    """Dan 2026-12-26: "Anytime you use a 2x or 3x on a dimension call out, everything that it's calling out has to be visible in that view normal to the
    screen". The upright covers two of the four corners from above; the view from below shows all four."""
    doc = draw(tmp_path, fused(base(), UPRIGHT()))
    assert radii(doc) == {'d_bottom': ['4X R8.0 OUTSIDE']} and covered(doc) == []
    doc = draw(tmp_path, fused(base(6.0), UPRIGHT()), 'again', before=doc)
    assert radii(doc) == {'d_bottom': ['4X R6.0 OUTSIDE']} and covered(doc) == []


def test_corners_no_one_view_shows_are_counted_once_each(tmp_path):
    doc = draw(tmp_path, fused(base(), UPRIGHT(), B.box(88, 0, -12, 12, 60, 12)))
    assert radii(doc) == {'d_top': ['2X R8.0 OUTSIDE'], 'd_bottom': ['2X R8.0 OUTSIDE']} and covered(doc) == []


def test_corners_nothing_shows_are_listed_and_never_counted(tmp_path):
    doc = draw(tmp_path, fused(base(), UPRIGHT(), B.box(0, 0, -12, 12, 60, 12)))
    assert radii(doc) == {'d_top': ['2X R8.0 OUTSIDE']} and covered(doc) == ['2X R8 OUTSIDE']


def test_a_model_change_that_covers_corners_says_so(tmp_path):
    """The drawing has its Dimensions sheet: no view is added by itself, so Checks names the corners."""
    doc = draw(tmp_path, base())
    assert radii(doc) == {'d_top': ['4X R8.0 OUTSIDE']} and covered(doc) == []
    doc = draw(tmp_path, fused(base(), UPRIGHT()), 'more', before=doc)
    assert radii(doc) == {'d_top': ['2X R8.0 OUTSIDE']} and covered(doc) == ['2X R8 OUTSIDE']


def test_a_part_that_shows_every_corner_gets_no_view_from_behind(tmp_path):
    doc = draw(tmp_path, base())
    assert [e['id'] for s in doc['sheets'] if s['id'] == 'dims' for e in s['elements'] if e['type'] == 'view'] == ['d_top']


def test_every_process_gets_the_same_dimensions(tmp_path):
    """Dan 2026-12-26: "The way that slots are dimensions doesn't change based on the way the part is made"; only the tolerance block differs."""
    bore = lambda x, y, r: BRepPrimAPI_MakeCylinder(gp_Ax2(gp_Pnt(x, y, -1), gp_Dir(0, 0, 1)), r, 20).Shape()
    part = B.cut(base(), bore(20, 15, 1.0), bore(30, 40, 4), bore(80, 40, 6), bore(45, 20, 3), bore(65, 20, 3), B.box(45, 17, -1, 20, 6, 20))
    said = {}
    for note in ('PROCESS: CNC MACHINED', 'PROCESS: MJF, PA12', 'PROCESS: FDM, PETG', 'PROCESS: INJECTION MOLDED'):
        d = DrawingDocument.from_dict(draw(tmp_path, part, note=note))
        said[note] = [[i[3] for i in canvas.items[first:end] if i[0] == 'tx'] for sheet, canvas in zip(d.sheets, render_sheets(d))
                      for (first, el), (end, _next) in zip(canvas.drawn, canvas.drawn[1:]) if el and el.get('type') in ('dim', 'hole', 'part_dims', 'part_tables')]
    first = said.pop('PROCESS: CNC MACHINED')
    words = [w for row in first for w in row]
    assert '2X R3' in words and '⌀2 THRU' in words and any(w.startswith('4X R8') for w in words) and not any(w.startswith('(') for w in words)
    assert all(rows == first for rows in said.values())
