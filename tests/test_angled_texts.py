"""Engraved or raised text in an angled face gets a view square to that face, like the holes there (ADR-398, handbuilt-cad rules 21c and 50d)."""
import math
import os

import pytest

pytest.importorskip('OCP')
pytest.importorskip('vtk')

from OCP.BRepAlgoAPI import BRepAlgoAPI_Cut  # noqa: E402
from OCP.BRepPrimAPI import BRepPrimAPI_MakeBox  # noqa: E402
from OCP.gp import gp_Ax2, gp_Dir, gp_Pnt  # noqa: E402

import fusion_read  # noqa: E402
from sheet2d import auxview, leads, ownsize, partdims  # noqa: E402
from sheet2d.commands import execute  # noqa: E402
from sheet2d.model import DrawingDocument  # noqa: E402
from sheet2d.render import export_pdf  # noqa: E402
from test_angled_faces import _changed, _drawn, _part_block, _views  # noqa: E402
from test_letters import _Coll, _part, _pt, _Rolled, stub  # noqa: E402, F401

needs_screen = pytest.mark.skipif(not os.environ.get('DISPLAY') and os.name != 'nt', reason='needs a screen (xvfb-run)')
DEEP = 0.6


def _ramp(deg, moved=0.0):
    """(a point of the angled face of `_part_block`, [across it, up it, out of it]): u from y = 20 - moved on, v from 12 below its upper edge."""
    a = math.radians(deg)
    x0, across, up, out = 100 - 48 * math.cos(a), (0, 1, 0), (-math.cos(a), 0, math.sin(a)), (math.sin(a), 0, math.cos(a))

    def at(u, v, w=0.0):
        base = (x0 + 26 * math.cos(a), 20 + moved, 40 - 26 * math.sin(a))
        return tuple(round(b + u * p + v * q + w * r, 6) for b, p, q, r in zip(base, across, up, out))
    return at, out


def lettered(deg=35.0, holes=(), moved=0.0, text='LI'):
    """(the block with LI cut into its angled face, the text as Fusion gives it)."""
    at, out = _ramp(deg, moved)
    shape = _part_block(deg, holes=holes)
    for u, v, w, h in ((0, 0, 2, 12), (0, 0, 8, 2), (11, 0, 2, 12)):
        # a box with its X across the face and its Z out of it
        shape = BRepAlgoAPI_Cut(shape, BRepPrimAPI_MakeBox(gp_Ax2(gp_Pnt(*at(u, v, -DEEP)), gp_Dir(*out), gp_Dir(0, 1, 0)), w, h, 5).Shape()).Shape()
    pts = [at(u, v, w) for u in (0, 13) for v in (0, 12) for w in (0, -DEEP)]
    return shape, {'text': text, 'box': [f(p[k] for p in pts) for f in (min, max) for k in range(3)], 'toward': list(out), 'depth': DEEP, 'raised': False,
                   'font': 'ARIAL', 'size': 16.0, 'line': [list(at(0, 0)), list(at(13, 0))], 'rim': [list(at(u, v)) for u, v in ((0, 0), (13, 0), (13, 12), (0, 12))]}


def _doc(tmp_path, name='lettered', **kw):
    shape, text = lettered(**kw)
    return _drawn(tmp_path, shape, name, texts=[text], letters=[text['box']])


def _said(doc):
    d = DrawingDocument.from_dict(doc)
    return [said for s in d.sheets for v in s['elements'] if auxview.is_aux(v) for _t, said, *_rest in auxview.words_of(d, s, v)]


def _rows(doc, name):
    d = DrawingDocument.from_dict(doc)
    return {axis: [round(i['value'], 2) for i in rows if name in i['name']] for s in d.sheets for v in s['elements'] if auxview.is_aux(v)
            for axis, rows in auxview.rows(v, auxview.dims_of(s, v)).items()}


@needs_screen
def test_a_text_in_an_angled_face_gets_a_view_square_to_it(tmp_path):
    doc, _step = _doc(tmp_path)
    view, = _views(doc)
    assert view['aux']['flat'] and view['arrow'] and view['aux']['toward'] == pytest.approx([math.sin(math.radians(35)), 0, math.cos(math.radians(35))])
    assert _said(doc) == ['TEXT "LI" 0.6 DEEP\nFONT: ARIAL, SIZE 16']
    assert {tuple(v) for v in _rows(doc, 'TEXT').values()} == {(20.0,), (26.0,)}     # from the corner of the face at the left end of each row
    d = DrawingDocument.from_dict(doc)
    assert auxview.unsized(d) == [] and view.get('angle')
    assert not [w for w in partdims.warnings(d) if 'text' in w or 'VIEW' in w]
    sheet = next(s for s in d.sheets if any(auxview.is_aux(e) for e in s['elements']))
    assert [h['parts'] for h in ownsize.drawn(d, sheet) if h['k'] == 'text'] == [partdims.TEXT_PARTS]
    assert export_pdf(d, str(tmp_path / 'a.pdf')) is None or os.path.getsize(tmp_path / 'a.pdf')


@needs_screen
def test_holes_in_the_same_face_share_the_view(tmp_path):
    doc, _step = _doc(tmp_path, holes=((8, 10), (8, 50)))
    view, = _views(doc)
    assert view['aux']['called'][-1] == 'TEXT|LI' and len(view['aux']['called']) == 2
    d = DrawingDocument.from_dict(doc)
    sheet = next(s for s in d.sheets if any(auxview.is_aux(e) for e in s['elements']))
    dims = auxview.dims_of(sheet, next(e for e in sheet['elements'] if auxview.is_aux(e)))
    assert len(dims['holes']) == 2 and len(dims['words']) == len(dims['marks']) == 1
    words, = auxview._words_shapes(d, sheet, next(e for e in sheet['elements'] if auxview.is_aux(e)))[0]
    from sheet2d.layoutcheck import element_box
    for call in (e for e in sheet['elements'] if e['type'] == 'hole' and (e.get('bind') or {}).get('view') == view['id']):
        assert not auxview._meet(words, auxview._corners(element_box(d, call)))


@needs_screen
def test_the_view_follows_a_text_that_moved_or_went(tmp_path):
    doc, _step = _doc(tmp_path)
    shape, text = lettered(moved=5.0)
    doc['properties'].update(texts=[text], letters=[text['box']])
    moved = _changed(tmp_path, doc, shape, 'moved')
    assert len(_views(moved)) == 1 and {tuple(v) for v in _rows(moved, 'TEXT').values()} == {(25.0,), (26.0,)}
    assert _said(moved) == _said(doc)
    bare = dict(moved, properties=dict(moved['properties'], texts=[], letters=[]))
    assert not _views(_changed(tmp_path, bare, _part_block(35.0, holes=()), 'bare'))


@needs_screen
def test_a_view_the_engineer_deleted_stays_deleted_and_checks_names_the_text(tmp_path):
    doc, step = _doc(tmp_path)
    view, = _views(doc)
    doc = execute(doc, 'delete_view', {'id': view['id']})['document']
    doc = execute(doc, 'part_dimensions', {'step': step})['document']
    assert not _views(doc)
    assert [w for w in partdims.warnings(DrawingDocument.from_dict(doc)) if w.startswith('the text "LI"')]


@needs_screen
def test_the_leader_ends_on_a_letter(tmp_path):
    doc, _step = _doc(tmp_path)
    d = DrawingDocument.from_dict(doc)
    for s in d.sheets:
        for v in (e for e in s['elements'] if auxview.is_aux(e)):
            (t, _said_, path, _at, _k), = auxview.words_of(d, s, v)
            assert not leads.problem(path)
            x0, y0, x1, y1 = t['box']
            assert x0 - .01 <= t['tip'][0] <= x1 + .01 and y0 - .01 <= t['tip'][1] <= y1 + .01


def test_fusion_gives_the_depth_square_to_an_angled_face(stub):  # noqa: F811
    """The boxes round a letter at an angle are no measure of its depth: its own corners are (cm in, mm out)."""
    from types import SimpleNamespace as NS
    at, out = _ramp(35.0)
    cm = lambda *p: _pt(*[c / 10 for c in at(*p)])

    def face(points, way):
        pts = [cm(*p) for p in points]
        lo, hi = (_pt(*[f(getattr(p, k) for p in pts) for k in 'xyz']) for f in (min, max))
        return NS(boundingBox=NS(minPoint=lo, maxPoint=hi), vertices=_Coll([NS(geometry=p) for p in pts]), pointOnFace=None,
                  geometry=NS(objectType='adsk::core::Plane'), evaluator=NS(getNormalAtPoint=lambda _p: (True, _pt(*way))))
    floor = face([(0, 0, -DEEP), (2, 0, -DEEP), (2, 12, -DEEP), (0, 12, -DEEP)], out)
    wall = face([(0, 0, 0), (0, 12, 0), (0, 12, -DEEP), (0, 0, -DEEP)], (0, -1, 0))
    design = _part([_Rolled([floor, wall])])
    sketch, = design.rootComponent.sketches
    base = at(0, 0)

    def to_sketch(p):
        d = [10 * getattr(p, k) - b for k, b in zip('xyz', base)]
        return _pt(3 + d[1] / 10, 3 + sum(
            a * (b - c) for a, b, c in zip(d, at(0, 1), base)) / 10, 0)
    sketch.modelToSketchSpace = to_sketch
    sketch.sketchToModelSpace = lambda p: _pt(*[c / 10 for c in at(10 * (p.x - 3), 10 * (p.y - 3), 2.0)])      # a sketch 2 mm off the face
    sketch.xDirection, sketch.yDirection = _pt(0, 1, 0), _pt(*[a - b for a, b in zip(at(0, 1), base)])
    line = NS(evaluator=NS(getParameterExtents=lambda: (True, 0.0, 1.0), getPointAtParameter=lambda t: (True, _pt(3 + .2 * t, 3 + 1.2 * t, 0))))
    sketch.sketchTexts[0].asCurves = lambda: [line]
    note, = fusion_read.letters(design)[1]
    assert note['depth'] == pytest.approx(DEEP, abs=1e-3) and not note['raised'] and note['toward'] == pytest.approx(list(out), abs=1e-5)
    for p, q in zip(note['rim'], [(0, 0), (2, 0), (2, 12), (0, 12)]):
        assert p == pytest.approx(list(at(*q)), abs=1e-3)
