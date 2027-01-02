"""Balloon leaders of an exploded view keep off the other parts where a free place exists, balloons spread as far as the paper goes, and a view's
own scale stands right under it (handbuilt-cad DRAWING-RULES 24a, 27a, 44a; ADR-398)."""
import math

import pytest

from sheet2d.callouts import CLEAR, bends, settle
from sheet2d.model import DrawingDocument
from test_exploded_views import _variant, boxes  # noqa: F401  (fixture)
from test_first_explode import _new, _plan


@pytest.fixture
def made(boxes, tmp_path, monkeypatch):  # noqa: F811
    ses = _new(boxes, tmp_path, monkeypatch)
    _plan(ses, _variant(), dict(_variant(), id='parts'))
    view = next(el for el in ses.doc['sheets'][1]['elements'] if el['type'] == 'view')
    return ses, view


def _across(ses, view, **extra):
    """The pin's balloon at the far side of the view, so that its leader runs over the block."""
    pin = next(el for el in ses.doc['sheets'][1]['elements'] if el['type'] == 'balloon' and 'PRT-0102' in el['bom_key'])
    block = next(el for el in ses.doc['sheets'][1]['elements'] if el['type'] == 'balloon' and 'PRT-0101' in el['bom_key'])
    from sheet2d.partpick import balloon_tip
    from drawing_editor.offparts import over_parts
    doc = DrawingDocument.from_dict(ses.doc)
    tip = balloon_tip(doc, pin)
    for k in range(-60, 61, 5):
        pin.update(x=view['x'] - 12.0, y=tip[1] + k, **extra)
        if pin['id'] in over_parts(ses.step, ses.doc, view['id']) and math.dist((pin['x'], pin['y']), (block['x'], block['y'])) > 15:
            return pin
    raise AssertionError('no place whose leader runs over the block')


def test_a_leader_over_another_part_gets_a_free_place(made):
    from drawing_editor.offparts import keep_off, over_parts
    from drawing_editor.viewroom import crossed
    ses, view = made
    pin = dict(_across(ses, view))
    doc = keep_off(ses, ses.doc, view['id'])
    now = next(el for el in doc['sheets'][1]['elements'] if el['id'] == pin['id'])
    assert (now['x'], now['y']) != (pin['x'], pin['y']) and now['link']['solid'] == pin['link']['solid']       # still on its own part
    assert not over_parts(ses.step, doc, view['id']) and not crossed(doc, view['id'])
    assert keep_off(ses, doc, view['id']) is doc                                                              # nothing left to move


def test_the_engineers_own_balloon_and_those_not_named_stay(made):
    from drawing_editor.offparts import keep_off
    ses, view = made
    pin = _across(ses, view)
    assert keep_off(ses, ses.doc, view['id'], only=[]) is ses.doc
    pin['by_hand'] = True
    assert keep_off(ses, ses.doc, view['id']) is ses.doc


def test_a_new_exploded_view_has_no_leader_over_a_part_it_can_keep_off(made):
    from drawing_editor.offparts import over_parts
    ses, view = made
    assert not over_parts(ses.step, ses.doc, view['id'])


def test_a_balloon_goes_as_far_as_the_paper_when_nothing_is_free_near_by():
    # two tables with a slot between them that a line fits in and a balloon does not, for more than 60 mm each way
    tables = [(20.0, 20.0, 190.0, 146.0), (20.0, 154.0, 190.0, 290.0)]
    p = (112.0, 151.0, 100.0, 148.0)
    got, = settle([p], None, tables, (420.0, 297.0), CLEAR, frame=(0, 0, 1, 1), outline=[(99, 147), (101, 147), (101, 149), (99, 149)])
    assert got[0] - 190.0 >= CLEAR and got[2:] == p[2:] and bends(got)
    shut = tables + [(192.0, 20.0, 418.0, 290.0)]
    assert settle([p], None, shut, (420.0, 297.0), CLEAR, frame=(0, 0, 1, 1), outline=[(99, 147), (101, 147), (101, 149), (99, 149)]) == [p]


def test_the_scale_stands_right_under_the_view_and_balloons_below_it():
    from sheet2d.commands import execute
    from sheet2d.layoutcheck import caption_box
    doc = execute(DrawingDocument().to_dict(), 'add_sheet', {'size': 'B'})['document']
    doc = execute(doc, 'bom_from_components', {'components': [{'component_name': n, 'qty': 1} for n in 'ABCD']})['document']
    sid = doc['sheets'][0]['id']
    doc['sheets'][0]['scale'] = '1:2'
    doc = execute(doc, 'place_view', {'sheet': sid, 'id': 'v', 'x': 100, 'y': 120, 'w': 60, 'h': 40, 'kind': 'exploded', 'scale': '1:5'})['document']
    keys = [row['key'] for row in doc['bom']]
    tips = {k: {'x': 110 + 12 * i, 'y': 122} for i, k in enumerate(keys)}
    doc = execute(doc, 'auto_balloons', {'sheet': sid, 'view': 'v', 'tips': tips, 'layout': 'square'})['document']
    drawing = DrawingDocument.from_dict(doc)
    sheet = drawing.sheets[0]
    words = caption_box(drawing, sheet, next(e for e in sheet['elements'] if e['id'] == 'v'))
    assert words and 120 - words[3] < 2.0
    low = [e for e in sheet['elements'] if e['type'] == 'balloon' and e['y'] < 120]
    assert low and all(e['y'] + 4.0 < words[1] for e in low)
