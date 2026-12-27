"""Where a parts list lands when the engineer drags it (ADR-370): anywhere on the sheet, lined up when it comes near the border or
the title block, and it grows with new rows where it was put."""
import pytest

import os

from sheet2d.bomplace import SNAP, dropped
from sheet2d.commands import execute
from sheet2d.model import FRAME_MARGIN, DrawingDocument, layout_bom


def _components(n):
    return [{'description': 'Part %03d' % i, 'part_number': 'PRT-%04d' % i, 'qty': 1} for i in range(n)]


def _list(n=9):
    doc = execute(None, 'add_sheet', {'id': 's1', 'name': 'Sheet 1'})['document']
    return execute(doc, 'bom_from_components', {'sheet': 's1', 'components': _components(n), 'anchor': 'above_title'})['document']


def _seg(doc, at=0):
    seg = layout_bom(DrawingDocument.from_dict(doc))['segments'][at]
    return round(seg['x1'], 2), round(seg['bottom'], 2), round(seg['ytop'], 2), len(seg['rows'])


def _el(doc, eid='bom'):
    return next(e for s in doc['sheets'] for e in s['elements'] if e.get('id') == eid)


def _drag(doc, x1, ytop, eid='bom', **more):
    return execute(doc, 'move_bom', dropped(doc, dict({'id': eid, 'x1': x1, 'ytop': ytop}, **more)))['document']


def test_it_goes_anywhere_on_the_sheet():
    doc = _list()
    _x, bottom, top, rows = _seg(doc)
    moved = _drag(doc, 250.0, 180.0)
    assert _seg(moved) == (250.0, round(180.0 - (top - bottom), 2), 180.0, rows)
    assert _el(moved)['anchor'] == 'free'


def test_near_the_border_or_the_title_block_it_lines_up():
    doc = _list()
    x1, bottom, top, rows = _seg(doc)
    high = top - bottom
    assert _seg(_drag(doc, x1 - SNAP + 0.5, top + SNAP - 0.5)) == (x1, bottom, top, rows)               # back on the title block
    left = _drag(doc, 150.0, FRAME_MARGIN + high + 3.0)
    assert _seg(left)[1] == FRAME_MARGIN                                                                 # on the bottom border
    far = _drag(doc, x1 - SNAP - 1.0, top + SNAP + 1.0)
    assert _seg(far)[:3] == (round(x1 - SNAP - 1.0, 2), round(bottom + SNAP + 1.0, 2), round(top + SNAP + 1.0, 2))


def test_its_left_edge_lines_up_with_the_left_border():
    doc = _list()
    from sheet2d.scene import piece_geometry
    piece = piece_geometry(doc, 's1')[0]
    wide = piece['x1'] - piece['x0']
    moved = _drag(doc, FRAME_MARGIN + wide + 2.5, 200.0)
    assert _seg(moved)[0] == round(FRAME_MARGIN + wide, 2)


def test_alt_turns_the_line_up_off():
    doc = _list()
    x1, bottom, top, _rows = _seg(doc)
    moved = _drag(doc, x1 - 1.5, top + 2.0, free=True)
    assert _seg(moved)[:3] == (round(x1 - 1.5, 2), round(bottom + 2.0, 2), round(top + 2.0, 2))


def test_set_down_where_the_program_puts_it_it_is_the_programs_again():
    doc = _list()
    x1, _bottom, top, _rows = _seg(doc)
    back = _drag(_drag(doc, 250.0, 180.0), x1 + 2.0, top - 3.0)
    assert _el(back)['anchor'] == 'above_title' and _seg(back) == _seg(doc)


def test_a_dragged_list_grows_upward_with_new_rows():
    """Seen 2026-12-26: a dragged list of 9 rows kept its height, and a tenth part went alone onto a new sheet."""
    moved = _drag(_list(), 250.0, 180.0)
    _x, bottom, top, _rows = _seg(moved)
    out = execute(moved, 'refresh_bom', {'components': _components(12)})
    grown = out['document']
    assert not out['result']['added_sheets'] and len(grown['sheets']) == 1
    x1, b2, t2, rows = _seg(grown)
    assert (x1, b2, rows) == (250.0, bottom, 12) and t2 > top
    fewer = execute(grown, 'refresh_bom', {'components': _components(4)})['document']
    assert _seg(fewer)[:2] == (250.0, bottom) and _seg(fewer)[3] == 4


def test_a_piece_cut_off_by_split_keeps_its_height():
    doc = _list()
    key = doc['bom'][5]['key']
    split = execute(doc, 'split_table', {'row': key, 'where': 'above', 'anchor': 'free', 'x1': 250.0, 'ytop': 245.0, 'max_height': 60.0})['document']
    piece = next(e for s in split['sheets'] for e in s['elements'] if e.get('type') == 'bom' and e.get('start_key'))
    moved = _drag(split, 200.0, 150.0, eid=piece['id'])
    el = _el(moved, piece['id'])
    assert el['max_height'] == 60.0 and el.get('ybase') is None and (el['x1'], el['ytop']) == (200.0, 150.0)


def test_a_new_sheet_size_carries_a_dragged_list():
    """ADR-228: it keeps its distance from the nearest corner of the sheet, here the top right one."""
    moved = _drag(_list(), 380.0, 240.0)
    was = _el(moved)
    out = execute(moved, 'set_sheet_size', {'size': 'C'})['document']
    el = _el(out)
    assert el.get('ytop') is None and (el['x1'], el['ybase']) == (round(was['x1'] + 558.8 - 431.8, 4), round(was['ybase'] + 431.8 - 279.4, 4))


def test_the_editor_takes_a_drag_this_way():
    from drawing_editor.session import Session
    ses = Session(_list())
    x1, _bottom, top, _rows = _seg(ses.doc)
    ses.command('move_bom', {'id': 'bom', 'x1': 250.0, 'ytop': 180.0})
    assert _el(ses.doc).get('ybase') is not None and _el(ses.doc).get('max_height') is None
    ses.command('move_bom', {'id': 'bom', 'x1': x1 - 1.0, 'ytop': top + 1.0})
    assert _el(ses.doc)['anchor'] == 'above_title'
    page = open(os.path.join(os.path.dirname(__file__), '..', 'SRDrawing', 'drawing_editor', 'static', 'editor.js'), encoding='utf-8').read()
    assert "run('move_bom', {id: done.id, x1: done.x1 + dx, ytop: done.ytop + dy, free: e.altKey})" in page


def test_the_page_gets_what_it_needs_to_show_where_the_list_will_land():
    """The ghost of a drag is drawn from the table's own box and the engine's lines, so page and engine line up alike."""
    import json
    import re
    from sheet2d.bomplace import lines
    from sheet2d.scene import piece_geometry, render_svg
    doc = _list()
    piece = piece_geometry(doc, 's1')[0]
    model = DrawingDocument.from_dict(doc)
    assert piece['lines'] == lines(model, model.sheets[0]) and piece['lines']['snap'] == SNAP
    x1, bottom, top, _rows = _seg(doc)
    assert piece['lines']['right'][0] == x1 and piece['lines']['base'][0] == bottom                 # where the program puts it
    svg = render_svg([], 431.8, 279.4, [piece])
    box = [float(v) for v in re.search(r'data-box="([^"]+)"', svg).group(1).split()]
    assert [round(v, 2) for v in box] == [round(piece['x0'], 2), bottom, x1, top]
    assert json.loads(re.search(r'data-lines="([^"]+)"', svg).group(1).replace('&quot;', '"')) == piece['lines']
    page = open(os.path.join(os.path.dirname(__file__), '..', 'SRDrawing', 'drawing_editor', 'static', 'editor.js'), encoding='utf-8').read()
    assert "if (drag.mode === 'bom' && drag.moved) bomGhost(e.currentTarget, drag, e);" in page and 'e.altKey ? -1 : (to.snap || 0)' in page


def test_a_table_saved_with_a_top_and_a_height_stays_as_it_is():
    doc = _list()
    old = execute(doc, 'move_bom', {'id': 'bom', 'x1': 200.0, 'ytop': 180.0, 'max_height': 120.0})['document']
    assert _seg(old)[0] == 200.0 and _seg(old)[2] == 180.0 and _el(old).get('ybase') is None


def _split_session():
    from drawing_editor.session import Session
    doc = _list()
    for i, (x, y, w, h) in enumerate(((40, 60, 120, 60), (290, 170, 120, 75))):        # the second one stands where a new piece used to land
        doc = execute(doc, 'place_view', {'id': 'v%d' % i, 'sheet': 's1', 'x': x, 'y': y, 'w': w, 'h': h})['document']
    return Session(doc)


def _pieces(ses):
    from sheet2d.scene import piece_geometry
    return {p['id']: p for p in piece_geometry(ses.doc, 's1')}


def _pick(ses, key):
    ses.command('select_bom_row', {'key': key})
    return ses.scene()['selection']


@pytest.mark.parametrize('where', ['above', 'below'])
def test_a_split_goes_where_the_button_says_and_the_piece_lands_on_free_paper(where):
    """It landed on the 3D view (full run in Fusion, 2026-12-27)."""
    ses = _split_session()
    key = ses.doc['bom'][3]['key']
    whole = next(iter(_pieces(ses).values()))
    level = {r['key']: r['y0'] for r in whole['rows']}
    ses.command('split_table', {'row': key, 'where': where})
    old, new = _pieces(ses)['bom'], next(p for i, p in _pieces(ses).items() if i != 'bom')
    split_off = {r['key'] for p in (old, new) if key not in {r['key'] for r in p['rows']} for r in p['rows']}
    assert split_off == {k for k, y in level.items() if (y > level[key] if where == 'above' else y < level[key])}
    assert len(old['rows']) + len(new['rows']) == len(whole['rows'])
    boxes = [(e['x'], e['y'], e['x'] + e['w'], e['y'] + e['h']) for e in ses.doc['sheets'][0]['elements'] if e['type'] == 'view']
    for b in boxes + [tuple(old[k] for k in ('x0', 'y0', 'x1', 'y1'))]:
        assert new['x1'] <= b[0] or new['x0'] >= b[2] or new['y1'] <= b[1] or new['y0'] >= b[3]


@pytest.mark.parametrize('where', ['above', 'below'])
def test_a_split_table_joins_again_from_the_rows_at_its_cut(where):
    """Only Undo put the two together (full run in Fusion, 2026-12-27)."""
    ses = _split_session()
    before, other = _pieces(ses)['bom'], {'above': 'below', 'below': 'above'}[where]
    keys = [r['key'] for r in sorted(before['rows'], key=lambda r: r['y0'])]
    assert _pick(ses, keys[3])['join'] == {'above': None, 'below': None}
    ses.command('split_table', {'row': keys[3], 'where': where})
    beside = keys[4] if where == 'above' else keys[2]
    here, there = _pick(ses, keys[3])['join'], _pick(ses, beside)['join']
    assert here[where] and here[where] == there[other] and not here[other] and not there[where]
    assert _pick(ses, keys[0])['join'] == {'above': None, 'below': None}
    ses.command('merge_tables', {'id': here[where]})
    assert _pieces(ses) == {'bom': before}
