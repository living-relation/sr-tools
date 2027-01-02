"""Every annotation leader leaves its feature at an angle and ends in a level line to the side of its text, balloon or flag (ADR-354,
handbuilt-cad DRAWING-RULES 108a). Read from the lines that print."""
import json
import math
import random

import pytest

import test_leader_arrows as K
from sheet2d import canvas, leads
from sheet2d.commands import execute
from sheet2d.drawingfile import read_drawing_file, write_drawing_file
from sheet2d.model import DrawingDocument
from sheet2d.render import render_sheets
from test_outline_and_layout import _crowd
from test_part_dimensions import _drawing, _hole

KINDS = {'balloon': K._balloon, 'flag': K._flag, 'hole': K._hole, 'chamfer': K._chamfer, 'note on an edge': K._note('edge'), 'note on a face': K._note('point'),
         'problem': K._problem}


def printed(sh):
    """[(tip, knee, end)] of the leaders on a canvas: the lines that start at an arrowhead and are no dimension's or section's."""
    heads = [it[1][0] for it in sh.items if it[0] == 'tri']
    return [tuple(reversed(it[1])) for it in sh.items if it[0] == 'pl' and len(it[1]) in (2, 3) and it[2] == 'dim'
            and any(math.dist(it[1][-1], h) < 1e-6 for h in heads)]


def is_bent(path):
    return len(path) == 3 and path[1][1] == pytest.approx(path[2][1]) and leads.problem(path) is None


@pytest.mark.parametrize('kind', list(KINDS))
@pytest.mark.parametrize('style', ['bent', 'straight'])
def test_every_kind_of_leader_ends_level_and_a_drawing_not_rebuilt_keeps_its_own(kind, style):
    sh = canvas.Sheet()
    sh.leads = style
    KINDS[kind](sh)
    path, = printed(sh)
    assert math.dist(path[0], K.TIP) < 1e-6
    assert is_bent(path) if style == 'bent' else len(path) == 2 or kind.startswith('note')


@pytest.mark.parametrize('measure', ['diameter', 'radius'])
@pytest.mark.parametrize('tx, ty', [(90.0, 70.0), (20.0, 70.0), (95.0, 20.0), (25.0, 15.0)])
def test_a_round_sizes_leader_points_at_the_middle_from_the_rim(measure, tx, ty):
    sh = canvas.Sheet()
    canvas.draw_radial_dimension(sh, {'x1': 60.0, 'y1': 40.0, 'r': 8.0, 'tx': tx, 'ty': ty, 'measure': measure}, '\u230016.00')
    (tip, knee, end), = printed(sh)
    assert is_bent((tip, knee, end)) and end == (tx, ty) and math.dist(tip, (60, 40)) == pytest.approx(8.0)
    assert (knee[0] - 60) * (tip[1] - 40) == pytest.approx((knee[1] - 40) * (tip[0] - 60))
    assert (knee[0] - 60) * (tip[0] - 60) > 0


@pytest.mark.parametrize('text', ['4X \u230010.00 THRU', 'A\nB\nC'])
@pytest.mark.parametrize('x', [90.0, 30.0])
def test_the_level_line_meets_the_side_of_the_text_at_its_middle(text, x):
    sh = canvas.Sheet()
    canvas.draw_hole_callout(sh, {'x': x, 'y': 70.0, 'ax': 60.0, 'ay': 40.0}, text.split('\n'))
    (_tip, knee, end), = printed(sh)
    side = 1 if x > 60 else -1
    x0, y0, x1, y1 = canvas.side_box(x, 70.0, text, side)
    assert (x0 if side > 0 else x1) == end[0] and (knee[0] - end[0]) * side < 0 and (y0 + y1) / 2 == pytest.approx(end[1])


def test_a_balloons_line_comes_into_its_side():
    sh = canvas.Sheet()
    canvas.draw_balloon(sh, 90.0, 70.0, 60.0, 40.0, 7)
    (_tip, _knee, end), = printed(sh)
    assert end == pytest.approx((90.0 - canvas.balloon_radius(7), 70.0))


def _assembly(tips, view):
    doc = execute(None, 'add_sheet', {'id': 's1'})['document']
    doc = execute(doc, 'place_view', dict(zip('xywh', view), sheet='s1', id='v', label=''))['document']
    doc = execute(doc, 'bom_from_components', {'components': [{'description': 'PART %d' % i} for i in range(len(tips))]})['document']
    return execute(doc, 'auto_balloons', {'sheet': 's1', 'view': 'v', 'tips': dict(zip([r['key'] for r in doc['bom']], tips)), 'skip_untargeted': True})['document']


@pytest.mark.parametrize('seed', range(6))
def test_automatic_balloons_leave_room_for_the_bend(seed):
    r = random.Random(seed)
    x, y, w, h = view = (110.0, 70.0, 200.0, 130.0)
    doc = _assembly([{'x': r.uniform(x, x + w), 'y': r.uniform(y, y + h)} for _ in range(14)], view)
    found = [p for sh in render_sheets(DrawingDocument.from_dict(doc)) for p in printed(sh)]
    assert len(found) == 14 and all(is_bent(p) and not leads.doubles_back(p) for p in found)


@pytest.mark.parametrize('units', ['mm', 'in'])
def test_automatic_hole_callouts_and_round_notes_leave_room_for_the_bend(units):
    doc = _drawing('bent-' + units, holes=[_hole(10, 10, 5.0), _hole(30, 20, 5.0), _hole(60, 15, 8.0, depth=6.0), _hole(75, 40, 3.3)], units=units)
    found = [p for sh in render_sheets(doc if isinstance(doc, DrawingDocument) else DrawingDocument.from_dict(doc)) for p in printed(sh)]
    assert len(found) >= 3 and all(is_bent(p) for p in found)


def test_a_saved_drawing_keeps_its_straight_leaders_until_a_rebuild(tmp_path):
    view, tips = _crowd(9, 12)
    path = str(tmp_path / 'saved.srdrawing')
    write_drawing_file(path, _assembly(tips, view))
    with open(path, encoding='utf-8') as handle:
        data = json.load(handle)
    assert data['words'].pop(leads.KEY) == ['bent']         # what a version before ADR-354 did not write
    with open(path, 'w', encoding='utf-8') as handle:
        json.dump(data, handle)

    def shapes(doc):
        return {len(p) for sh in render_sheets(DrawingDocument.from_dict(doc)) for p in printed(sh)}
    old = read_drawing_file(path)['document']
    assert shapes(old) == {2}
    write_drawing_file(path, old)
    again = read_drawing_file(path)['document']
    assert shapes(again) == {2}                             # a save in between changes nothing
    again.pop('words')                                      # what Rebuild and Update views do
    assert shapes(again) == {3}


def test_checks_names_a_leader_with_no_room_to_bend_and_no_other():
    doc = execute(None, 'add_sheet', {'id': 's1'})['document']
    for ident, at in (('level', (90.0, 101.5)), ('steep', (60.0, 140.0)), ('good', (90.0, 130.0))):
        doc = execute(doc, 'place_text_note', {'sheet': 's1', 'id': ident, 'text': ident.upper(), 'x': at[0], 'y': at[1], 'ax': 60.0, 'ay': 100.0})['document']
    from drawing_editor.session import Session
    said = [c['text'] for c in Session(doc).scene()['sheet_checks'] if 'does not read well' in c['text']]
    assert len(said) == 2 and not any('GOOD' in t for t in said)
    assert [t for t in said if 'LEVEL' in t and 'higher or lower' in t] and [t for t in said if 'STEEP' in t and 'to one side' in t]
