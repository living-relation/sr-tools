"""Two leaders that touch or lie on each other read as one line, so they count as two that cross (ADR-358, handbuilt-cad rule 27a)."""
import os
import sys

import pytest

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, '..', 'SRDrawing'))
sys.path.insert(0, HERE)

from sheet2d.callouts import FACE, balloon_counts, bends, faces, meet, path_of, settle, tangled  # noqa: E402


def _pair(gap):
    """Two balloons side by side whose level ends stand `gap` mm apart; one leader goes down, the other up."""
    return (100.0, 150.0, 115.0, 130.0), (118.4 + gap, 150.0, 103.4 + gap, 170.0)


@pytest.mark.parametrize('gap, together', [(-1.0, True), (0.0, True), (0.4, True), (0.6, False), (2.0, False)])
def test_level_ends_that_meet_count_as_a_crossing(gap, together):
    a, b = _pair(gap)
    assert bends(a) and bends(b) and path_of(b)[1][0] - path_of(a)[1][0] == pytest.approx(gap)
    assert balloon_counts([a, b], 5.2)['crossings'] == together == tangled(a, b, 0.0) == tangled(b, a, 0.0)
    assert faces(a, b)


def test_leaders_that_meet_on_purpose_do_not_count():
    tip = [(10.0, 10.0), (20.0, 20.0), (26.0, 20.0)]
    assert not meet(tip, [(10.0, 10.0), (0.0, 20.0), (-6.0, 20.0)])                 # one tip
    assert not meet(tip, [(40.0, 10.0), (32.0, 20.0), (26.2, 20.0)])                # one text
    assert meet(tip, [(15.0, 15.3), (5.0, 25.0), (0.0, 25.0)])                      # a tip on the other's line
    assert meet(tip, [(12.0, 12.3), (19.7, 20.0), (26.0, 24.0)])                    # along the other's line
    assert meet(tip, [(10.0, 10.0), (20.0, 26.0), (22.0, 14.0)])                    # one tip, and crossed further on


def test_balloons_whose_leaders_touch_get_new_places_and_the_others_stay():
    frame = (90.0, 125.0, 130.0, 175.0)
    a, b = settle(_pair(0.2), None, [], (400.0, 280.0), 6.4, frame)
    assert (a, b) != _pair(0.2) and not tangled(a, b, 6.4) and not faces(a, b) and bends(a) and bends(b)
    assert tuple(settle(_pair(2.0), None, [], (400.0, 280.0), 6.4, frame)) == _pair(2.0)       # neither crossed nor touching: as it was
    assert not faces(*_pair(FACE + 0.1)) and faces(*_pair(FACE - 0.1))


def test_checks_tells_lines_that_touch_and_callouts_too():
    from test_sheet_checks import _session
    from sheet2d.commands import execute
    ses = _session([('v_front', 80, 120, 60, 60)])
    sheet = ses.doc['sheets'][0]['id']
    doc = execute(ses.doc, 'load_bom_components', {'components': [
        {'component_name': n, 'description': n, 'part_number': n, 'qty': 1} for n in ('A 1', 'B 2')]})['document']
    for ident, (x, y, ax, ay), row in zip(('b1', 'b2'), _pair(0.2), doc['bom']):
        doc = execute(doc, 'place_balloon', {'sheet': sheet, 'id': ident, 'bom_key': row['key'], 'x': x, 'y': y, 'ax': ax, 'ay': ay, 'view': 'v_front'})['document']

    def said(doc):
        return [c['text'] for c in type(ses)(doc).scene()['sheet_checks'] if 'runs over' in c['text']]
    assert said(doc) == ['The line of balloon 2 runs over the line of balloon 1']
    apart = execute(doc, 'move_balloon', {'id': 'b2', 'x': 170, 'y': 200})['document']
    assert said(apart) == []
    for ident, y in (('n1', 60), ('n2', 100)):
        apart = execute(apart, 'place_text_note', {'sheet': sheet, 'id': ident, 'text': 'NOTE ' + ident, 'x': 260, 'y': y, 'ax': 220, 'ay': 160 - y})['document']
    assert len(said(apart)) == 1 and 'note n2' in said(apart)[0].lower() and 'the line of note' in said(apart)[0].lower()
