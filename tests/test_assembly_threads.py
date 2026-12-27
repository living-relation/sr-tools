"""ADR-379, handbuilt-cad DRAWING-RULES 16e: an assembly drawing shows no thread lines until the engineer turns them on for a
view, as in SOLIDWORKS; a threaded part there is a plain outline."""
import os
import sys

import pytest

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from drawing_editor import links  # noqa: E402
from sheet2d import anchors, tapsymbol, threads  # noqa: E402
from sheet2d.model import DrawingDocument, is_assembly  # noqa: E402
from sheet2d.render import render_sheets  # noqa: E402
from sheet2d.viewsheet import register_view_geometry  # noqa: E402

BOX = [{'kind': 'poly', 'style': 'vis', 'pts': [(-9.0, 0.0), (9.0, 0.0)]},
       {'kind': 'poly', 'style': 'vis', 'thread': 0, 'thread_part': 'major', 'pts': [(3.0, 0.0), (3.0, 10.0)]}]
MARKS = [{'kind': 'poly', 'style': 'thr', 'mark': True, 'thread': 0, 'thread_part': 'minor', 'pts': [(2.5, 0.0), (2.5, 10.0)]}]
ONE = [{'item': 1, 'pn': 'A', 'qty': 1}]
TWO = ONE + [{'item': 2, 'pn': 'B', 'qty': 1}]
CHILD = {'link': {'linked': True, 'parent': 'front', 'side': 'right'}}


def _doc(bom, **props):
    register_view_geometry('at:g', {'name': 'front', 'extent': (-9.0, 9.0, 0.0, 10.0), 'lines': BOX + MARKS, 'threads': []})
    def view(vid, **more):
        return dict({'id': vid, 'type': 'view', 'view': 'front', 'x': 50, 'y': 60, 'w': 60, 'h': 60, 'geom': 'at:g'}, **more)
    return {'sheets': [{'id': 's1', 'size': 'B', 'elements': [
        view('front'), view('side', x=150, **CHILD), view('own', x=250),
        view('close', x=350, kind='detail', parent='front')]}], 'bom': bom, 'properties': dict(props, scale='1:1')}


def _shown(doc):
    model = DrawingDocument.from_dict(doc)
    return {el['id'] for el in model.sheets[0]['elements'] if threads.shown(model, el)}


ALL = {'front', 'side', 'own', 'close'}


@pytest.mark.parametrize('bom,props,want', [
    (ONE, {}, ALL), (TWO, {}, set()), ([dict(ONE[0], qty=2)], {}, set()), ([dict(ONE[0], sub=True)], {}, set()),
    (TWO, {'weldment': {}}, ALL)])
def test_only_an_assembly_leaves_its_threads_out(bom, props, want):
    assert _shown(_doc(bom, **props)) == want


@pytest.mark.parametrize('scale,left_out', [('1:2', 2), ('1:1', 0)])
def test_turning_threads_on_says_how_many_are_too_small_for_an_arc(scale, left_out):
    """An M6 at 1:2 has no room for its arc (handbuilt-cad's own limit), and nothing said so (full run, 2026-12-27)."""
    doc = _doc(TWO)
    doc['properties'].update(scale=scale, tapped=[{'a': [0, 0, 5], 'b': [0, 12, 5], 'dia': 5.035, 'major': 6.0, 'length': 12.0}])
    register_view_geometry('at:g', {'name': 'front', 'extent': (-9.0, 9.0, 0.0, 10.0), 'lines': BOX + [
        {'kind': 'circle', 'style': 'vis', 'c': (0.0, 5.0), 'r': 2.5175}], 'threads': []})
    _doc2, got = links.set_cosmetic_threads(doc, 'front', True)
    assert got['too_small'] == left_out         # the front view and the one that follows it
    assert links.set_cosmetic_threads(doc, 'front', False)[1]['too_small'] == 0


def test_a_view_turned_on_takes_its_followers_and_details_along():
    doc, _ = links.set_cosmetic_threads(_doc(TWO), 'front', True)
    assert _shown(doc) == {'front', 'side', 'close'}
    doc, _ = links.set_cosmetic_threads(doc, 'close', False)        # a detail may have its own choice
    assert _shown(doc) == {'front', 'side'}
    doc, _ = links.break_link(doc, 'side')                          # it keeps what it shows
    doc, _ = links.set_cosmetic_threads(doc, 'front', False)
    assert _shown(doc) == {'side'}
    with pytest.raises(ValueError, match='follows'):
        links.set_cosmetic_threads(_doc(TWO), 'side', True)
    with pytest.raises(ValueError, match='part drawing always'):
        links.set_cosmetic_threads(_doc(ONE), 'front', True)


def test_real_threads_turned_on_still_show_in_an_assembly():
    doc = _doc(TWO)
    doc['sheets'][0]['elements'][3]['real_threads'] = True
    assert _shown(doc) == {'close'}


def _thin(doc):
    model = DrawingDocument.from_dict(doc)
    view = model.sheets[0]['elements'][2]
    model.sheets[0]['elements'] = [view]
    canvas = render_sheets(model)[0]
    place = anchors.view_place(model, model.sheets[0], view)
    return len(canvas.items), len(anchors.snap_index(place['geom']).edges)


def test_the_sheet_and_what_the_mouse_catches_leave_the_line_out_together():
    items, edges = _thin(_doc(TWO))
    on, on_edges = _thin(links.set_cosmetic_threads(_doc(TWO), 'own', True)[0])
    assert (on - items, on_edges - edges) == (1, 1)


def test_a_thread_only_marked_in_fusion_has_no_symbol_there_either(monkeypatch):
    monkeypatch.setattr(tapsymbol, 'symbols', lambda *a: ['symbol'])
    monkeypatch.setattr('sheet2d.partpick.view_basis', lambda *a: None)
    monkeypatch.setattr('sheet2d.partpick.section_cut', lambda *a: None)
    for bom, want in ((ONE, ['symbol']), (TWO, [])):
        model = DrawingDocument.from_dict(_doc(bom, tapped=[{'a': [0, 0, 0]}]))
        el = model.sheets[0]['elements'][0]
        assert tapsymbol.for_view(model, el, {'lines': []}, 1.0) == want


def _cut_screw(core):
    """A screw thread from z=0.5 to about 9 whose shank goes on to z=20 at radius `core`, under a head."""
    import thread_parts as tp
    from OCP.BRepAlgoAPI import BRepAlgoAPI_Fuse
    from OCP.BRepPrimAPI import BRepPrimAPI_MakeCylinder
    from OCP.gp import gp_Ax2, gp_Dir, gp_Pnt

    def rod(z, h, r):
        return BRepPrimAPI_MakeCylinder(gp_Ax2(gp_Pnt(0, 0, z), gp_Dir(0, 0, 1)), r, h).Shape()
    r0 = 3.0 - 0.6134
    body = BRepAlgoAPI_Fuse(rod(0, 9.0, r0), rod(9.0, 11.0, core)).Shape()
    return BRepAlgoAPI_Fuse(BRepAlgoAPI_Fuse(body, rod(20, 6, 5.0)).Shape(), tp._thread_solid(r0, 3.0, 1.0, 9.5, 0.5)).Shape()


@pytest.mark.parametrize('core,flush', [(3.0, True), (2.0, False)])
def test_the_end_line_of_a_thread_stays_only_where_the_part_has_a_step(core, flush):
    pytest.importorskip('OCP')
    from vieweng import xq
    (found,) = xq._find_threads(_cut_screw(core))
    tip, end = found[8]
    assert tip != xq.FLUSH and end == (xq.FLUSH if flush else True)
    for toward, right, up in (((0, -1, 0), (1, 0, 0), (0, 0, 1)), ((0.0, -0.8, 0.6), (1, 0, 0), (0.0, 0.6, 0.8))):
        lines, _infos = xq._thread_lines([found], toward, right, up, None, None, 1.0, 0.01, 0.01, wire=True)
        ends = [bool(line.get('mark')) for line in lines if line['thread_part'] == 'end']
        assert sorted(ends) == [False, flush]
        assert all(line.get('mark') for line in lines if line['style'] == 'thr')
        assert not any(line.get('mark') for line in lines if line['thread_part'] == 'major')


def test_a_tapped_hole_is_its_bore_and_nothing_else():
    np = pytest.importorskip('numpy')
    from vieweng import xq
    tapped = (np.zeros(3), np.array([0.0, 0.0, 1.0]), 2.5, 3.0, 0.0, 10.0, True, 1.0, (True, False))
    for toward, right, up in (((0, -1, 0), (1, 0, 0), (0, 0, 1)), ((0, 0, 1), (1, 0, 0), (0, 1, 0))):
        lines, _infos = xq._thread_lines([tapped], toward, right, up, None, None, 1.0, 0.01, 0.01, wire=True)
        assert {line['thread_part'] for line in lines if not line.get('mark')} <= {'minor'}


def test_the_choice_is_kept_in_the_drawing_file(tmp_path):
    from sheet2d.drawingfile import read_drawing_file, write_drawing_file
    doc, _ = links.set_cosmetic_threads(_doc(TWO), 'own', True)
    path = str(tmp_path / 'a.srdraw')
    write_drawing_file(path, doc)
    back = read_drawing_file(path)['document']
    assert is_assembly(DrawingDocument.from_dict(back)) and _shown(back) == {'own'}


def test_a_rendered_screw_with_a_full_shank_is_one_plain_outline(tmp_path):
    """The model's own rim between shank and thread goes with the thread-end line, and is there when the threads are on."""
    pytest.importorskip('OCP')
    import thread_parts as tp
    from vieweng import xq
    path = str(tmp_path / 'screw.step')
    tp.write_step(path, [(_cut_screw(3.0), 'Screw')])
    view = xq._render(path, ['front'], workers=1, small_pct=0)[0]['front']

    def across(lines):      # lines right across the screw where the shank meets the thread (z = 9)
        return [line for line in lines if line['kind'] == 'poly' and all(8.5 < p[1] < 9.5 for p in line['pts'])
                and max(p[0] for p in line['pts']) - min(p[0] for p in line['pts']) > 5.0]
    assert len(across(view['lines'])) == 1
    assert across([line for line in view['lines'] if not line.get('mark')]) == []
