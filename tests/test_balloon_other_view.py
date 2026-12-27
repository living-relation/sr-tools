"""A balloon whose leader still crosses goes to another view with room (ADR-358, second half; handbuilt-cad DRAWING-RULES 27a)."""
from test_exploded_views import boxes  # noqa: F401  (fixture)
from test_part_balloons import _session


def _crossing(ses, view='top', other='front', own=()):
    """Block and Pin on view `view` with crossed leaders, the Plate clear of both; `other` has no balloon."""
    from drawing_editor import links
    from drawing_editor.grown import _tips
    for name, x in ((view, 110.0), (other, 290.0)):
        made = ses.command('place_model_view', {'view': name, 'x': x, 'y': 160.0})
        links.find_view(ses.doc, made['id'])[1]['id'] = 'v_' + name
    keys = [row['key'] for row in ses.doc['bom']]
    tips = _tips(ses.step, ses.doc, 'v_' + view)
    plate, block, pin = keys
    a, b = tips[block], tips[pin]
    top = max(a['y'], b['y']) + 45
    at = {plate: (tips[plate]['x'], tips[plate]['y'] - 45), block: (b['x'] + 15, top), pin: (a['x'] - 15, top)}
    els = ses.doc['sheets'][0]['elements']
    for i, key in enumerate(keys):
        els.append({'id': 'b%d' % i, 'type': 'balloon', 'bom_key': key, 'view': 'v_' + view, 'auto': key not in own,
                    'x': at[key][0], 'y': at[key][1], 'ax': tips[key]['x'], 'ay': tips[key]['y']})
    return keys


def _on(doc):
    return sorted((el['bom_key'], el['view']) for s in doc['sheets'] for el in s['elements'] if el['type'] == 'balloon')


def test_one_of_two_crossed_balloons_goes_to_the_view_with_room(boxes, tmp_path, monkeypatch):    # noqa: F811
    from drawing_editor import links, viewroom
    ses = _session(boxes, tmp_path, monkeypatch)
    plate, block, pin = _crossing(ses)
    assert set(viewroom.crossed(ses.doc, 'v_top')) == {'b1', 'b2'}
    doc = viewroom.share(ses, ses.doc)
    on = _on(doc)
    assert [k for k, _v in on] == sorted((plate, block, pin))                   # every item keeps exactly one balloon
    assert (plate, 'v_top') in on and [v for _k, v in on].count('v_front') == 1  # one move is enough, the clear one stays
    assert not viewroom.crossed(doc, 'v_top') and not viewroom.crossed(doc, 'v_front')
    moved = next(el for el in doc['sheets'][0]['elements'] if el['type'] == 'balloon' and el['view'] == 'v_front')
    view = links.find_view(doc, 'v_front')[1]
    assert view['x'] <= moved['ax'] <= view['x'] + view['w'] and view['y'] <= moved['ay'] <= view['y'] + view['h']
    assert moved['auto'] and moved['link']['view'] == 'v_front'


def test_the_engineers_own_balloons_stay(boxes, tmp_path, monkeypatch):    # noqa: F811
    from drawing_editor import viewroom
    ses = _session(boxes, tmp_path, monkeypatch)
    keys = [row['key'] for row in ses.doc['bom']]
    _crossing(ses, own=keys)
    before = _on(ses.doc)
    assert viewroom.crossed(ses.doc, 'v_top') and _on(viewroom.share(ses, ses.doc)) == before


def test_what_no_other_view_takes_keeps_its_balloon_and_its_line_in_checks(boxes, tmp_path, monkeypatch):    # noqa: F811
    from drawing_editor import viewroom
    ses = _session(boxes, tmp_path, monkeypatch)
    _crossing(ses)
    ses.doc['sheets'][0]['elements'] = [el for el in ses.doc['sheets'][0]['elements'] if el.get('id') != 'v_front']
    doc = viewroom.share(ses, ses.doc)
    assert {v for _k, v in _on(doc)} == {'v_top'} and len(_on(doc)) == 3
    assert set(viewroom.crossed(doc, 'v_top')) == {'b1', 'b2'}


def test_the_assembled_view_is_the_last_choice(boxes, tmp_path, monkeypatch):    # noqa: F811
    from drawing_editor import links, viewroom
    ses = _session(boxes, tmp_path, monkeypatch)
    _crossing(ses)
    made = ses.command('place_model_view', {'view': 'trimetric', 'x': 200.0, 'y': 60.0})
    links.find_view(ses.doc, made['id'])[1]['id'] = 'v_trimetric'
    assert 'v_trimetric' not in {v for _k, v in _on(viewroom.share(ses, ses.doc))}
    ses.doc['sheets'][0]['elements'] = [el for el in ses.doc['sheets'][0]['elements'] if el.get('id') != 'v_front']
    assert 'v_trimetric' in {v for _k, v in _on(viewroom.share(ses, ses.doc))}


def test_only_the_balloons_named_may_go(boxes, tmp_path, monkeypatch):    # noqa: F811
    # a Rebuild moves the new items' balloons only: what was on the drawing stays put
    from drawing_editor import viewroom
    ses = _session(boxes, tmp_path, monkeypatch)
    plate, block, pin = _crossing(ses)
    assert _on(viewroom.share(ses, ses.doc, only=[])) == _on(ses.doc)
    on = _on(viewroom.share(ses, ses.doc, only=['b2']))
    assert (pin, 'v_front') in on and (block, 'v_top') in on


def test_a_view_with_nothing_crossed_is_left_as_it_is(boxes, tmp_path, monkeypatch):    # noqa: F811
    from drawing_editor import viewroom
    ses = _session(boxes, tmp_path, monkeypatch)
    _crossing(ses)
    ses.doc['sheets'][0]['elements'] = [el for el in ses.doc['sheets'][0]['elements'] if el.get('id') != 'b2']
    assert viewroom.share(ses, ses.doc) is ses.doc
