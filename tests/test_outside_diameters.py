"""An outside diameter is called out on its full circle and nowhere else, or on its profile in a section along it where no end view shows the circle; the
chamfer round its end is called out in the side view (handbuilt-cad DRAWING-RULES 49a, 50b, ADR-394)."""
import os
import re

import pytest

pytest.importorskip('OCP')

from OCP.BRepAlgoAPI import BRepAlgoAPI_Fuse  # noqa: E402
from OCP.BRepPrimAPI import BRepPrimAPI_MakeCone, BRepPrimAPI_MakeCylinder  # noqa: E402
from OCP.gp import gp_Ax2, gp_Dir, gp_Pnt  # noqa: E402

import bent_parts as B  # noqa: E402
import thread_parts as tp  # noqa: E402
from sheet2d import draftcheck, partdims  # noqa: E402
from sheet2d import anchors as A  # noqa: E402
from sheet2d.commands import execute  # noqa: E402
from sheet2d.model import DrawingDocument, find_element  # noqa: E402
from sheet2d.render import render_sheets  # noqa: E402
from sheet2d.viewsheet import build_step_sheet, clear_view_geometry  # noqa: E402

pytestmark = pytest.mark.skipif(os.name != 'nt' and not os.environ.get('DISPLAY'), reason='needs a display')

D = '\u2300'
WAYS = {'x': (1, 0, 0), 'y': (0, 1, 0), 'z': (0, 0, 1)}
frame = lambda at, way: gp_Ax2(gp_Pnt(*at), gp_Dir(*WAYS[way]))
cyl = lambda at, way, r, h: BRepPrimAPI_MakeCylinder(frame(at, way), r, h).Shape()
cone = lambda at, way, r1, r2, h: BRepPrimAPI_MakeCone(frame(at, way), r1, r2, h).Shape()


def add(body, *more):
    for s in more:
        body = BRepAlgoAPI_Fuse(body, s).Shape()
    return body


hub = lambda: add(B.box(0, 0, 0, 80, 50, 12), cyl((40, 25, 12), 'z', 15, 18.5), cone((40, 25, 30.5), 'z', 15, 13.5, 1.5))
shaft = lambda: add(cyl((0, 0, 0), 'x', 20, 30), cyl((30, 0, 0), 'x', 12, 39), cone((69, 0, 0), 'x', 12, 11, 1))
pocket = lambda: add(B.cut(B.box(0, 0, 0, 80, 60, 30), B.box(10, 10, 10, 60, 40, 21)), cyl((40, 30, 10), 'z', 8, 12))
below = lambda: add(B.cut(B.box(0, 0, 0, 80, 60, 30), B.box(10, 10, -1, 60, 40, 21)), cyl((40, 30, 8), 'z', 8, 12))


def bar(way, *steps):
    """A turned part: [(radius, length)] one after the other along an axis."""
    at, parts = 0.0, []
    for r, h in steps:
        parts.append(cyl(tuple(at * c for c in WAYS[way]), way, r, h))
        at += h
    return add(*parts)


def grooved(r=14, way='x'):
    at = lambda t: tuple(t * c for c in WAYS[way])
    return B.cut(cyl(at(0), way, 22, 60), cyl(at(-1), way, 10, 62), cyl(at(24), way, r, 12))


def draw(tmp_path, shape, before=None, **props):
    step = str(tmp_path / 'part.step')
    tp.write_step(step, [(shape, 'part')])
    if before:
        return execute(before, 'update_views', {'step': step})['document']
    clear_view_geometry()
    doc, _r = build_step_sheet(step, 'PART', key='part', mode='exact', small_pct=0, **props)
    return execute(doc, 'part_dimensions', {'step': step, 'overall': True})['document']


def printed(doc):
    """[the texts of each sheet]."""
    return [[str(it[3]) for it in c.items if it[0] == 'tx'] for c in render_sheets(DrawingDocument.from_dict(doc))]


def words(doc):
    return [t for texts in printed(doc) for t in texts]


def in_section(doc, text):
    """For each sheet that prints this: does it hold a section?"""
    return [any(t.startswith('SECTION') for t in texts) for texts in printed(doc) if text in texts]


def checks(doc):
    return partdims.warnings(DrawingDocument.from_dict(doc))


def lines(doc):
    return [p[0] for p in draftcheck.problems(DrawingDocument.from_dict(doc), lambda *_a: 'x') if 'how many decimals' not in p[0]]


def circles(doc):
    """{view: [the callouts on its circles]}."""
    d = DrawingDocument.from_dict(doc)
    return {view['id'][2:]: said for _el, view, _p, what in partdims._all_parts(d)
            for said in [[re.sub(r'\.0$', '', n[0]) for n in partdims.round_notes(what, 'mm') if D in n[0]]] if said}


def callout(doc):
    """{text size: element} of the callouts in the sections."""
    return {round(e['dia'], 2): e for s in doc['sheets'] for e in s['elements'] if e['type'] == 'hole' and (e.get('feature') or {}).get('land')}


def test_a_post_its_chamfer_and_both_its_ends_are_sized(tmp_path):
    doc = draw(tmp_path, hub())
    said = words(doc)
    assert said.count(D + '30') == 1 and said.count('1.5 X 45\u00b0') == 1 and {'12', '32'} <= set(said)
    assert circles(doc) == {'top': [D + '30']}                    # on the circle, never in a side view
    assert not {'26.5', '30.5', D + '27'} & set(said)             # where the chamfer starts and ends is no size of its own
    assert checks(doc) == []


def test_a_turned_part_says_its_largest_diameter_once_and_gets_no_section(tmp_path):
    doc = draw(tmp_path, shaft())
    said = words(doc)
    assert said.count(D + '40') == 1 and said.count(D + '24') == 1 and not {'40', '20', '69'} & set(said)
    assert {'0', '30', '70'} <= set(said) and not any('SECTION' in t for t in said) and checks(doc) == []


def test_equal_posts_are_counted_and_placed(tmp_path):
    doc = draw(tmp_path, add(B.box(0, 0, 0, 100, 60, 8), *[cyl((x, y, 8), 'z', 5, 12) for x in (15, 85) for y in (10, 50)]))
    assert circles(doc) == {'top': ['4X %s10' % D]} and checks(doc) == []
    assert {'15', '85', '10', '50', '8', '20'} <= {t.split('X ')[-1] for t in words(doc)}


def test_a_post_down_in_a_pocket_is_sized_where_it_shows(tmp_path):
    assert circles(draw(tmp_path, pocket())) == {'top': [D + '16']}


def test_a_post_only_the_view_from_below_shows_gets_that_view(tmp_path):
    doc = draw(tmp_path, below())
    assert circles(doc) == {'bottom': [D + '16']} and not any('outside diameter' in w for w in checks(doc))


@pytest.mark.parametrize('way', ['x', 'y', 'z'])
def test_a_neck_no_end_view_shows_is_sized_in_a_section_along_it(tmp_path, way):
    doc = draw(tmp_path, bar(way, (20, 20), (12, 20), (20, 20)))
    said = words(doc)
    assert said.count(D + '40') == 1 and '2X %s40' % D not in said           # two equal ends on one axis are one circle
    assert said.count(D + '24') == 1 and in_section(doc, D + '24') == [True] and in_section(doc, D + '40') == [False]
    assert checks(doc) == [] and lines(doc) == []
    call = callout(doc)[24.0]
    sheet, view = find_element(DrawingDocument.from_dict(doc), call['view'])
    place = A.view_place(DrawingDocument.from_dict(doc), sheet, view)
    tip, ext = A.to_model(place, call['ax'], call['ay']), place['geom']['extent']
    off = sorted([abs(tip[0] - (ext[0] + ext[1]) / 2), abs(tip[1] - (ext[2] + ext[3]) / 2)])
    assert off == pytest.approx([0, 12], abs=0.05)                # on the edge of its profile, halfway along it


@pytest.mark.parametrize('steps', [((21, 20), (12, 20), (18, 20)), ((30, 20), (8, 6), (30, 20))])
def test_the_leader_of_a_neck_comes_off_it_at_an_angle(tmp_path, steps):
    from sheet2d import leads
    doc = DrawingDocument.from_dict(draw(tmp_path, bar('x', *steps)))
    paths = [path for sheet in doc.sheets for el, path in leads.of_sheet(doc, sheet) if el.get('type') == 'hole' and el['feature'].get('land')]
    assert len(paths) == 1 and leads.problem(paths[0]) is None and leads.angle(*paths[0][:2]) <= leads.GOOD[1] + 0.1


def test_equal_necks_are_counted_in_one_section(tmp_path):
    doc = draw(tmp_path, bar('x', (12, 6), (11, 2), (12, 64), (11, 2), (12, 6)))
    said = words(doc)
    assert said.count('2X %s22' % D) == 1 and said.count(D + '24') == 1 and sum(t.startswith('SECTION') for t in said) == 1 and checks(doc) == []


def test_necks_of_two_sizes_share_one_section(tmp_path):
    doc = draw(tmp_path, bar('x', (15, 20), (12, 4), (15, 4), (11, 4), (15, 20)))
    assert words(doc).count(D + '22') == words(doc).count(D + '24') == 1 and sum(t.startswith('SECTION') for t in words(doc)) == 1
    a, b = (callout(doc)[k] for k in (24.0, 22.0))
    assert b['x'] - a['x'] > 12 and checks(doc) == []             # one text does not stand on the other


@pytest.mark.parametrize('way', ['x', 'z'])
def test_a_groove_inside_a_bore_gets_its_diameter_and_both_ends_in_a_section(tmp_path, way):
    doc = draw(tmp_path, grooved(way=way))
    said = words(doc)
    assert in_section(doc, D + '28') == [True] and in_section(doc, '24') == in_section(doc, '36') == [True]
    assert {D + '20 THRU', D + '44'} <= set(said) and not {'22', '44'} & set(said)          # the bore stands on the part's own axis
    assert checks(doc) == []


def test_the_section_follows_the_model(tmp_path):
    doc = draw(tmp_path, bar('x', (15, 20), (12, 20), (15, 20)))
    call = callout(doc)[24.0]
    doc = draw(tmp_path, bar('x', (15, 20), (10, 20), (15, 20)), before=doc)
    assert {k: e['id'] for k, e in callout(doc).items()} == {20.0: call['id']} and D + '24' not in words(doc) and checks(doc) == []
    doc = draw(tmp_path, bar('x', (15, 20), (10, 10), (15, 10), (11, 10), (15, 20)), before=doc)
    assert sorted(callout(doc)) == [20.0, 22.0] and checks(doc) == []
    doc = draw(tmp_path, bar('x', (15, 20), (10, 20)), before=doc)
    assert callout(doc) == {} and not any('SECTION' in t for t in words(doc)) and checks(doc) == []


def test_a_callout_the_engineer_deleted_stays_deleted_and_checks_says_so(tmp_path):
    shape = bar('x', (15, 20), (12, 20), (15, 20))
    doc = draw(tmp_path, shape)
    doc = execute(doc, 'delete_hole_callout', {'id': callout(doc)[24.0]['id']})['document']
    doc = draw(tmp_path, shape, before=doc)
    assert callout(doc) == {} and [w for w in checks(doc) if D + '24' in w]


def say(doc, name, at, text):
    """The engineer's words with a leader to this place of the model, in a view of the Dimensions sheet."""
    d = DrawingDocument.from_dict(doc)
    sheet, view = find_element(d, 'd_' + name)
    place = A.view_place(d, sheet, view)
    _toward, right, up = A.view_basis(place)
    x, y = A.to_sheet(place, *(sum(a * b for a, b in zip(at, way)) for way in (right, up)))
    return execute(doc, 'place_text_note', {'sheet': sheet['id'], 'text': text, 'x': x + 20, 'y': y + 15, 'ax': x, 'ay': y})['document']


def test_words_of_the_engineer_are_not_said_twice_and_a_diameter_from_the_side_is_listed(tmp_path):
    doc = draw(tmp_path, hub())
    side = lambda doc: [t for t in lines(doc) if 'from the side' in t]
    top = say(doc, 'top', (40, 40, 32), D + '30 h7')
    assert words(top).count(D + '30 h7') == 1 and D + '30' not in words(top) and side(top) == [] and checks(top) == []
    front = say(doc, 'front', (55, 25, 20), D + '30 h7')
    assert side(front) == ['x gives a diameter from the side: put it on the full circle, or in a section along it']


def test_two_half_cylinders_are_one_post_and_a_rounded_edge_is_none(tmp_path):
    halves = add(B.cut(cyl((0, 0, 0), 'z', 10, 30), B.box(-20, -20, -1, 40, 20, 40)), B.cut(cyl((0, 0, 0), 'z', 10, 30), B.box(-20, 0, -1, 40, 20, 40)))
    assert words(draw(tmp_path, halves)).count(D + '20') == 1
    half = add(B.box(-10, -20, 0, 20, 20, 30), cyl((0, 0, 0), 'z', 10, 30))
    assert not any(D in t for t in words(draw(tmp_path, half)))
