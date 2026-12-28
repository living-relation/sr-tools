"""A slot cut right through a plate shows from above and from below: one view sizes it, the other one gives its edges no size (ADR-359).
Full run in Fusion, 2026-12-27: the bottom view printed EDGE 35 and HOLE/EDGE 25 for a slot the top view had sized."""
import pytest

pytest.importorskip('OCP')

from OCP.BRepPrimAPI import BRepPrimAPI_MakeCylinder  # noqa: E402
from OCP.gp import gp_Ax2, gp_Dir, gp_Pnt  # noqa: E402

import bent_parts as B  # noqa: E402
import thread_parts as tp  # noqa: E402
import generate_sheet  # noqa: E402
from sheet2d.model import DrawingDocument  # noqa: E402
from sheet2d.render import render_sheets  # noqa: E402
from sheet2d.viewsheet import build_step_sheet  # noqa: E402


def bore(x, y, z, d, deep, way=(0, 0, 1)):
    return BRepPrimAPI_MakeCylinder(gp_Ax2(gp_Pnt(x, y, z), gp_Dir(*way)), d / 2, deep).Shape()


@pytest.fixture(scope='module')
def words(tmp_path_factory):
    where = tmp_path_factory.mktemp('slot')
    plate = B.cut(B.box(0, 0, 0, 600, 100, 16), B.box(90, 25, -1, 40, 10, 18), bore(90, 30, -1, 10, 18), bore(130, 30, -1, 10, 18),
                  bore(300, 25, -1, 9, 18), bore(300, 25, -1, 16, 9), bore(40, 70, -1, 8, 18), bore(560, 70, -1, 8, 18), bore(450, 70, -1, 7, 9), bore(0, 50, 8, 6, 60, (1, 0, 0)))
    step = str(where / 'plate.step')
    tp.write_step(step, [(plate, 'plate')])
    doc = build_step_sheet(step, 'PLATE', key='slot-once', mode='exact', small_pct=0, units='mm')[0]
    doc = generate_sheet.place_part_dimensions(doc, step)
    d = DrawingDocument.from_dict(doc)
    out = {}
    for sheet, canvas in zip(d.sheets, render_sheets(d)):
        for (first, el), (end, _next) in zip(canvas.drawn, canvas.drawn[1:]):
            if el and el.get('type') != 'view':
                out.setdefault(el.get('view') or el.get('id'), []).extend(i[3] for i in canvas.items[first:end] if i[0] == 'tx')
    return out


def test_the_top_view_sizes_the_slot(words):
    assert {'SLOT 90', 'SLOT 130', 'SLOT 30', '2X R5'} <= set(words['d_top'])


def test_the_bottom_view_does_not_size_its_edges_again(words):
    assert [t for t in words['d_bottom'] if 'EDGE' in t or 'SLOT' in t or '35' in t or t.startswith(('R', '2X R'))] == []


def test_a_hole_level_with_the_slots_edge_keeps_its_size(words):
    assert {'HOLE 300', 'HOLE 25', '⌀9 THRU'} <= set(words['d_bottom'])
