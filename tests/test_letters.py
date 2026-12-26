"""Letters cut into a part get no sizes, and what is no letter keeps its own (ADR-341); the text is one note (ADR-351)."""
import json
import os
from types import SimpleNamespace as NS

import pytest

pytest.importorskip('OCP')

from OCP.BRepPrimAPI import BRepPrimAPI_MakeCylinder  # noqa: E402
from OCP.gp import gp_Ax2, gp_Dir, gp_Pnt  # noqa: E402

import bent_parts as B  # noqa: E402
import fusion_read  # noqa: E402
import thread_parts as tp  # noqa: E402
from sheet2d import letters, partdims  # noqa: E402
from sheet2d.commands import execute  # noqa: E402
from sheet2d.model import DrawingDocument  # noqa: E402
from sheet2d.tapped import with_threads  # noqa: E402
from test_tapped_and_hidden import _Coll, _pt, stub  # noqa: E402, F401
from vieweng.features3d import model_features  # noqa: E402
from vieweng.holes import step_faces_of  # noqa: E402

needs_screen = pytest.mark.skipif(os.name != 'nt' and not os.environ.get('DISPLAY'), reason='needs a display')
# "LI." 0.8 deep in the top of a 100 x 60 x 12 plate: an L of two strokes, an I and a round dot
TEXT = [[30, 30, 11.2, 40, 42, 12], [44, 30, 11.2, 46.5, 42, 12], [49, 30, 11.2, 52, 33, 12]]
SAYS = {'text': 'LI.', 'box': [30, 30, 11.2, 52, 42, 12], 'toward': [0, 0, 1], 'depth': 0.8, 'raised': False}


def cyl(x, y, z, r, h):
    return BRepPrimAPI_MakeCylinder(gp_Ax2(gp_Pnt(x, y, z), gp_Dir(0, 0, 1)), r, h).Shape()


def plate(tmp_path):
    """The plate with its text, a pocket 4 deep from x = 70 on, and two holes."""
    step = str(tmp_path / 'plate.step')
    shape = B.cut(B.box(0, 0, 0, 100, 60, 12), B.box(30, 30, 11.2, 2.5, 12, 2), B.box(30, 30, 11.2, 10, 2.5, 2), B.box(44, 30, 11.2, 2.5, 12, 2),
                  cyl(50.5, 31.5, 11.2, 1.5, 2), B.box(70, 20, 8, 31, 20, 5), cyl(15, 15, -1, 3.3, 14), cyl(15, 45, -1, 3.3, 14))
    tp.write_step(step, [(shape, 'plate')])
    return step


def test_a_letters_faces_and_rings_are_left_out_of_what_the_model_gives(tmp_path):
    step = plate(tmp_path)
    before, after = step_faces_of(step), step_faces_of(step, letters=TEXT)
    gone = [tuple(s) for s in before if s not in after]
    assert {(0, 30.0), (0, 32.5), (0, 40.0), (0, 44.0), (0, 46.5), (1, 30.0), (1, 32.5), (1, 42.0), (2, 11.2)} == set(gone)
    assert [0, 70.0] in after and [2, 8.0] in after and [2, 12.0] in after
    read = model_features(step)
    assert sorted(round(h['dia'], 2) for h in read['holes']) == [3.0, 6.6, 6.6]
    kept = with_threads(read, {'letters': TEXT})
    assert [round(h['dia'], 2) for h in kept['holes']] == [6.6, 6.6] and len(kept['bores']) == 2
    assert with_threads(read, {}) is read


def test_a_hole_drilled_inside_a_letter_is_still_a_hole():
    hole = {'dir': [0, 0, 1], 'dia': 2.0}
    read = {'holes': [hole], 'bores': [[[35, 36, 0], [35, 36, 12]]]}
    assert letters.without(read, {'letters': [[30, 30, 11.2, 40, 42, 12]]}) is read


def ordinates(doc):
    out = {}
    for (el, axis), rows in partdims.ordinates(partdims._all_parts(DrawingDocument.from_dict(doc))).items():
        out[axis] = out.get(axis, set()) | {round(r['at'], 2) for r in rows if not r['hidden']}
    return out


@needs_screen
def test_the_dimensions_sheet_sizes_the_part_and_not_its_text(tmp_path):
    from sheet2d.viewsheet import build_step_sheet
    step = plate(tmp_path)
    doc, _report = build_step_sheet(step, 'PLATE')
    plain = execute(doc, 'part_dimensions', {'step': step})['document']
    doc['properties']['letters'] = TEXT
    said = execute(doc, 'part_dimensions', {'step': step})['document']
    before, after = ordinates(plain), ordinates(said)
    assert {30.0, 44.0, 46.5} & before['u'] and not {30.0, 32.5, 40.0, 44.0, 46.5} & after['u'] and 70.0 in after['u']
    assert not {42.0, 32.5, 11.2} & after['v'] and 8.0 in after['v']
    d = DrawingDocument.from_dict(said)
    assert not partdims.missing_sizes(d)                                            # and Checks asks for none of them
    assert ordinates(json.loads(json.dumps(said))) == after


def _notes(doc):
    d = DrawingDocument.from_dict(doc)
    return {el['view']: [t for t, *_x in partdims._round_notes(what, 'mm', None, el, d.properties) if t.startswith('TEXT')]
            for el, _v, _p, what in partdims._all_parts(d)}, partdims.unsaid_texts(d, partdims._all_parts(d))


@needs_screen
def test_a_text_is_one_note_on_the_view_that_faces_it(tmp_path):
    """handbuilt-cad DRAWING-RULES 50d (ADR-351)."""
    from sheet2d.viewsheet import build_step_sheet
    step = plate(tmp_path)
    doc, _report = build_step_sheet(step, 'PLATE')
    doc['properties'].update(letters=TEXT, texts=[SAYS])
    said = execute(doc, 'part_dimensions', {'step': step})['document']
    notes, unsaid = _notes(said)
    assert [t for rows in notes.values() for t in rows] == ['TEXT "LI." 0.8 DEEP'] and not unsaid
    d = DrawingDocument.from_dict(said)
    sheet = partdims.dims_sheets(d)[0]
    (_text, tip, _at, _size), = [c for rows in partdims._callouts(d, sheet, partdims._sheet_parts(d, sheet)).values() for c in rows if c[0].startswith('TEXT')]
    place, = [p for el, _v, p, what in partdims._all_parts(d) if what['texts']]
    from sheet2d.anchors import to_sheet
    (x0, y0), (x1, y1) = to_sheet(place, 30, 30), to_sheet(place, 52, 42)
    assert x0 - 0.1 <= tip[0] <= x1 + 0.1 and y0 - 0.1 <= tip[1] <= y1 + 0.1       # the leader ends on a letter
    # another depth, a text gone, and one the model has no depth for
    said['properties']['texts'] = [dict(SAYS, depth=1.0, raised=True)]
    assert [t for rows in _notes(execute(said, 'part_dimensions', {'step': step})['document'])[0].values() for t in rows] == ['TEXT "LI." 1.0 HIGH']
    said['properties'].update(texts=[], letters=[])
    gone = execute(said, 'part_dimensions', {'step': step})['document']
    assert not any(_notes(gone)[0].values()) and 30.0 in ordinates(gone)['u']
    said['properties'].update(texts=[{'text': 'LI.', 'box': SAYS['box']}], letters=TEXT)
    notes, unsaid = _notes(execute(said, 'part_dimensions', {'step': step})['document'])
    assert not any(notes.values()) and len(unsaid) == 1 and 'no one depth' in unsaid[0]
    said['notes'] = [{'text': 'ENGRAVE LI. 0.8 DEEP'}]
    assert not _notes(said)[1]


@needs_screen
def test_a_text_underneath_brings_the_view_from_below(tmp_path):
    from sheet2d.viewsheet import build_step_sheet
    step = str(tmp_path / 'under.step')
    tp.write_step(step, [(B.cut(B.box(0, 0, 0, 100, 60, 12), B.box(30, 30, -1, 2.5, 12, 1.8)), 'plate')])
    doc, _report = build_step_sheet(step, 'PLATE')
    box = [30, 30, 0, 32.5, 42, 0.8]
    doc['properties'].update(letters=[box], texts=[{'text': 'I', 'box': box, 'toward': [0, 0, -1], 'depth': 0.8, 'raised': False}])
    notes, unsaid = _notes(execute(doc, 'part_dimensions', {'step': step})['document'])
    assert notes[partdims.IDENTS['bottom']] == ['TEXT "I" 0.8 DEEP'] and sum(map(len, notes.values())) == 1 and not unsaid


def _face(*box, way=None):
    """A letter's face: a wall, or its flat end that looks along Z (way 1 up, -1 down)."""
    return NS(boundingBox=NS(minPoint=_pt(*box[:3]), maxPoint=_pt(*box[3:])), pointOnFace=None, geometry=NS(objectType='adsk::core::Plane'),
              evaluator=NS(getNormalAtPoint=lambda _p: (True, _pt(0, 0, way) if way else _pt(1, 0, 0))))


def _feature(kind, faces, **more):
    return NS(objectType='adsk::fusion::' + kind, isSuppressed=False, faces=_Coll(faces), **more)


class _Rolled:
    """An extrude whose profile Fusion gives only with the timeline rolled back."""
    objectType, isSuppressed = 'adsk::fusion::ExtrudeFeature', False

    def __init__(self, faces):
        self.faces = _Coll(faces)

    @property
    def profile(self):
        raise RuntimeError('roll the timeline back')


def _part(extrudes, embosses=(), places=()):
    """A component with one text, 1 cm up in its sketch: its letters stand from 3,3 to 5,4 cm."""
    line = NS(evaluator=NS(getParameterExtents=lambda: (True, 0.0, 1.0), getPointAtParameter=lambda t: (True, _pt(3 + 2 * t, 3 + t, 0))))
    sketch = NS(sketchTexts=_Coll([NS(asCurves=lambda: [line], text='SPARK')]), modelToSketchSpace=lambda p: _pt(p.x, p.y, p.z - 1.2),
                xDirection=_pt(1, 0, 0), yDirection=_pt(0, 1, 0))
    comp = NS(id='c1', bRepBodies=NS(count=1), sketches=_Coll([sketch]), features=NS(extrudeFeatures=_Coll(extrudes), embossFeatures=_Coll(embosses)))
    if not places:
        comp.allOccurrences = _Coll()
        return NS(rootComponent=comp)
    root = NS(id='r', bRepBodies=NS(count=0), sketches=_Coll(), features=NS(extrudeFeatures=_Coll()))
    root.allOccurrences = _Coll([NS(component=comp, transform2=NS(asArray=lambda m=m: m)) for m in places])
    return NS(rootComponent=root)


def _boxes(design):
    return fusion_read.letters(design)[0]


def test_fusion_names_the_faces_of_a_text(stub):  # noqa: F811
    text = NS(objectType='adsk::fusion::SketchText', text='SPARK', parentSketch=NS(xDirection=_pt(1, 0, 0), yDirection=_pt(0, 1, 0)))
    shape = NS(objectType='adsk::fusion::Profile')
    letter, pocket = _face(3, 3, 1.1, 4, 4, 1.2), _face(3.2, 3.2, 0.5, 3.8, 3.8, 1.2)
    boxes = [[30, 30, 11, 40, 40, 12]]
    assert _boxes(_part([_feature('ExtrudeFeature', [letter], profile=text), _feature('ExtrudeFeature', [pocket], profile=shape)])) == boxes
    several = NS(objectType='adsk::core::ObjectCollection', count=2, item=lambda i: text)
    assert _boxes(_part([_feature('ExtrudeFeature', [letter], profile=several)])) == boxes
    turned = (0, -1, 0, 10, 1, 0, 0, 0, 0, 0, 1, 0, 0, 0, 0, 1)
    assert _boxes(_part([_feature('ExtrudeFeature', [letter], profile=text)], places=[turned])) == [[60, 30, 11, 70, 40, 12]]


def test_a_feature_with_no_named_text_counts_by_its_place_on_the_text(stub):  # noqa: F811
    on, beside = _face(3, 3, 1.1, 4, 4, 1.2), _face(3, 3, 1.1, 7, 4, 1.2)
    assert _boxes(_part([_Rolled([on, beside])], [_feature('EmbossFeature', [on, beside])])) == [[30, 30, 11, 40, 40, 12]] * 2


@pytest.mark.parametrize('end, way, says', [(1.1, 1, dict(toward=[0, 0, 1], depth=1.0, raised=False)), (1.2, 1, dict(toward=[0, 0, 1], depth=1.0, raised=True)),
                                            (1.2, -1, dict(toward=[0, 0, -1], depth=1.0, raised=False)), (1.1, -1, dict(toward=[0, 0, -1], depth=1.0, raised=True))])
def test_the_model_gives_a_texts_depth_and_way(stub, end, way, says):  # noqa: F811
    """The flat end of a cut letter lies at the bottom of its walls, that of a raised one on top of them (ADR-351)."""
    faces = [_face(3, 3, 1.1, 3, 4, 1.2), _face(4, 3, 1.1, 4, 4, 1.2), _face(3, 3, end, 4, 4, end, way=way)]
    assert fusion_read.letters(_part([_Rolled(faces)]))[1] == [dict(says, text='SPARK', box=[30, 30, 11, 40, 40, 12])]


def test_a_text_cut_through_or_with_uneven_walls_has_no_depth(stub):  # noqa: F811
    wall, longer, end = _face(3, 3, 0, 3, 4, 1.2), _face(4, 3, -1, 4, 4, 1.2), _face(3, 3, 0, 4, 4, 0, way=1)
    for faces in ([wall], [wall, longer, end]):
        note, = fusion_read.letters(_part([_Rolled(faces)]))[1]
        assert set(note) == {'text', 'box'}
