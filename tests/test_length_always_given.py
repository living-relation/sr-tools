"""A part's overall size is on its drawing once, before and after a Rebuild, and the check of a callout on the part goes by the part's own outline
(ADR-221, ADR-249, ADR-384; a look in work Fusion, 2027-01-02: a plate cut at 35 degrees lost its length and a callout beside VIEW A was called on it)."""
import copy

import pytest

pytest.importorskip('OCP')
pytest.importorskip('vtk')

from OCP.BRepAlgoAPI import BRepAlgoAPI_Cut  # noqa: E402
from OCP.BRepPrimAPI import BRepPrimAPI_MakeCylinder  # noqa: E402
from OCP.gp import gp_Ax2, gp_Dir, gp_Pnt  # noqa: E402

import bent_parts as B  # noqa: E402
import test_angled_faces as AF  # noqa: E402
import thread_parts as tp  # noqa: E402
from generate_sheet import place_overall_dims, place_part_dimensions  # noqa: E402
from sheet2d import draftcheck, partdims  # noqa: E402
from sheet2d.model import DrawingDocument  # noqa: E402
from sheet2d.viewsheet import build_step_sheet, clear_view_geometry  # noqa: E402


def _plate(long, hole):
    plate = B.box(0, 0, 0, long, 60, 20)
    return BRepAlgoAPI_Cut(plate, BRepPrimAPI_MakeCylinder(gp_Ax2(gp_Pnt(30, 20, -5), gp_Dir(0, 0, 1)), 3, 40).Shape()).Shape() if hole else plate


def _first(tmp_path, shape):
    clear_view_geometry()
    step = str(tmp_path / 'first.step')
    tp.write_step(step, [(shape, 'part')])
    doc, _r = build_step_sheet(step, 'PART', key='part', mode='exact', small_pct=0)
    return place_overall_dims(place_part_dimensions(doc, step), True)


def _sizes(doc):
    """{overall size: how often the drawing gives it} on sheet 1 and by a line of the Dimensions sheet."""
    given = partdims.overall_given(DrawingDocument.from_dict(doc))
    there = [e['id'] for e in doc['sheets'][0]['elements'] if str(e.get('id')).startswith('ad-')]
    return {k: there.count(k) + (k in given) for k in ('ad-w', 'ad-h', 'ad-d')}


def test_an_overall_size_comes_back_when_its_line_goes_and_leaves_when_it_is_there_again(tmp_path):
    once = {'ad-w': 1, 'ad-h': 1, 'ad-d': 1}
    doc = _first(tmp_path, _plate(100, True))
    assert 'ad-w' in partdims.overall_given(DrawingDocument.from_dict(doc)) and _sizes(doc) == once
    bare = AF._changed(tmp_path, doc, _plate(83, False), 'bare')
    size = next(e for e in bare['sheets'][0]['elements'] if e['id'] == 'ad-w')
    assert size['value'].startswith('83') and _sizes(bare) == once
    typed = copy.deepcopy(bare)
    next(e for e in typed['sheets'][0]['elements'] if e['id'] == 'ad-w')['after'] = 'REF'
    assert _sizes(AF._changed(tmp_path, bare, _plate(90, True), 'again')) == once
    clear_view_geometry()
    first = _first(tmp_path, _plate(100, True))
    AF._changed(tmp_path, first, _plate(83, False), 'bare2')            # the lines of the plain plate
    kept = AF._changed(tmp_path, typed, _plate(90, True), 'kept')
    assert any(e['id'] == 'ad-w' and e.get('after') == 'REF' for e in kept['sheets'][0]['elements'])      # the engineer's own stays


@pytest.mark.parametrize('off, found', [(0.0, 1), (0.0016, 1), (0.0028, 1), (0.05, 0)])
def test_an_edge_drawn_a_hair_aslant_has_its_size(off, found):
    """Where two angled faces meet, no flat face says where the edge is: the view's own line does."""
    segs = [((68.747, 0.0), (68.747 - off, 60.0))]
    us, _vs = partdims._edge_positions({'extent': (0.0, 83.563, 0.0, 60.0)}, segs, [], faces=([0.0], [0.0, 60.0]))
    assert len(us) == found and all(abs(at - 68.747) < 0.002 for at, _long in us)


def test_a_callout_beside_a_turned_view_is_not_on_the_part(tmp_path):
    doc = _first(tmp_path, AF._part_block(20.0))
    drawing = DrawingDocument.from_dict(doc)
    sheet = next(s for s in drawing.sheets if any(e.get('aux') for e in s['elements']))
    view = next(e for e in sheet['elements'] if e.get('aux'))
    hole = next(e for e in sheet['elements'] if e.get('type') == 'hole' and e.get('view') == view['id'])
    assert not draftcheck._callouts_on_part(drawing)
    hole['x'], hole['y'] = view['x'] + view['w'] / 2, view['y'] + view['h'] / 2
    assert len(draftcheck._callouts_on_part(drawing)) == 1
