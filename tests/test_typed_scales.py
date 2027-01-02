"""ADR-357: the engineer types any scale, for the sheet or for one view; it prints where it is used and a Rebuild keeps it."""
import pytest

from drawing_editor import links
from sheet2d.commands import execute
from sheet2d.drawingfile import read_drawing_file, write_drawing_file
from test_grown import ALL, OLD, _balloons, _drawing, _rebuild, _wrong, models  # noqa: F401 - models is the fixture
from test_sheet_scale import _box, _go, _view

TYPED = ('1:7', '1:12.5', '1:33.3333', '1:300', '1:1000', '1:30000', '25:1', '7:3', '3:4', '2:4', '1:3.14159', '1 : 40', '1/8')


def _caption(doc, vid):
    return execute(doc, 'view_caption', {'id': vid})['result']['caption']


@pytest.mark.parametrize('text', TYPED)
def test_any_ratio_prints_in_the_box_and_on_the_label(text, tmp_path):
    shown = {'1 : 40': '1:40', '1/8': '1:8'}.get(text, text)
    doc = _view(_view(_go(None, 'add_sheet', id='s1'), 's1', 'v1', 'front'), 's1', 'v2')
    path = str(tmp_path / 'typed.srdrawing')
    write_drawing_file(path, _go(doc, 'set_sheet_scale', sheet='s1', scale=text))
    one = read_drawing_file(path)['document']
    assert _box(one, 's1') == shown and _caption(one, 'v1') == []
    write_drawing_file(path, _go(doc, 'set_view_scale', id='v2', scale=text))
    two = read_drawing_file(path)['document']
    assert _box(two, 's1') == '1:1' and _caption(two, 'v2')[-1] == 'SCALE ' + shown


@pytest.mark.parametrize('text', ('12', '0.125', '1:0', '0:1', 'AS SHOWN', '1:', '1:2:3', '-1:2', '1;30'))
def test_anything_but_a_ratio_is_refused(text):
    doc = _view(_go(None, 'add_sheet', id='s1'), 's1', 'v1', 'front')
    for command, args in (('set_sheet_scale', {'sheet': 's1'}), ('set_view_scale', {'id': 'v1'})):
        with pytest.raises(ValueError, match='ratio'):
            execute(doc, command, dict(args, scale=text))


def test_projected_views_and_a_detail_print_it_as_typed_too():
    doc = _view(_view(_go(None, 'add_sheet', id='s1'), 's1', 'v1', 'front'), 's1', 'v2', 'front')
    doc = _go(_go(doc, 'set_view_scale', id='v2', scale='3:4'), 'add_detail_view', sheet='s1', parent='v1', cx=60, cy=80, r=5, scale='7:3', x=200, y=100, w=30, h=30)
    detail = next(e for e in doc['sheets'][0]['elements'] if e.get('kind') == 'detail')
    assert _caption(doc, 'v2')[-1] == 'SCALE 3:4' and _caption(doc, detail['id'])[-1] == 'SCALE 7:3'
    assert _box(links.set_view_scale(_view(_go(None, 'add_sheet', id='s1'), 's1', 'v', 'front'), 'v', '3:4')[0], 's1') == '3:4'


@pytest.mark.parametrize('metres, scale', [(40, '1:200'), (100, '1:500'), (400, '1:2000'), (5000, '1:50000')])
def test_an_assembly_of_any_size_has_its_views(tmp_path, metres, scale):
    from sheet2d.viewsheet import build_step_sheet
    from test_balloons_follow_parts import _model
    size = metres * 1000.0
    step = _model(tmp_path / 'giant.step', ('Base', (0, 0, 0, size, size * .2, size * .05)), ('Mast', (0, 0, size * .05, size * .05, size * .05, size * .3)))
    doc, _report = build_step_sheet(step, 'GIANT', units='mm')
    assert _box(doc, 's1') == scale == links.shown_scales(doc)['v_front']
    front = links.find_view(doc, 'v_front')[1]
    assert front['w'] > 40.0


@pytest.mark.parametrize('sheet, view', [(None, '1:6'), ('1:7', '1:6'), ('1:7', None), ('1:3.3', '1:2.7')])
def test_a_new_scale_leaves_no_line_crossed_or_straight_and_a_rebuild_keeps_it(models, tmp_path, monkeypatch, sheet, view):  # noqa: F811
    ses, lock = _drawing(models, tmp_path, monkeypatch)
    if sheet:
        ses.command('set_sheet_scale', {'sheet': 's1', 'scale': sheet})
    if view:
        ses.command('set_view_scale', {'id': 'v_trimetric', 'scale': view})
    assert _wrong(ses) == []
    _rebuild(ses, lock, models['more'], ALL)
    now = links.shown_scales(ses.doc)
    assert now['v_trimetric'] == view or sheet and not view and now['v_trimetric'] == sheet
    assert now['v_front'] == sheet or not sheet
    assert _caption(ses.doc, 'v_trimetric') == (['SCALE ' + view] if view else []) and _wrong(ses) == [] and len(_balloons(ses)) == 5


def _room(ses):
    return [c['text'] for c in ses.scene()['sheet_checks'] if 'has no room at scale' in c['text']]


@pytest.mark.parametrize('model, names, line', [
    ('was', OLD, 'TRIMETRIC has no room at scale 2:1: the largest that fits is 1:1'),
    ('more', ALL, 'TRIMETRIC has no room at scale 2:1: the largest that fits is 1:1.5')])
def test_a_typed_scale_with_no_room_stays_and_checks_names_the_largest_that_fits(models, tmp_path, monkeypatch, model, names, line):  # noqa: F811
    ses, lock = _drawing(models, tmp_path, monkeypatch)
    ses.command('set_view_scale', {'id': 'v_trimetric', 'scale': '2:1'})
    _rebuild(ses, lock, models[model], names)
    now = links.shown_scales(ses.doc)
    assert now['v_trimetric'] == '2:1' and _room(ses) == [line]
    assert now['v_front'] == ('1:1' if model == 'was' else '1:2')           # nobody gave the sheet a scale: it still takes one that fits
    ses.command('set_view_scale', {'id': 'v_trimetric', 'scale': line.split()[-1]})
    assert _room(ses) == []


def test_a_typed_sheet_scale_stays_when_the_model_outgrows_it(models, tmp_path, monkeypatch):  # noqa: F811
    ses, lock = _drawing(models, tmp_path, monkeypatch)
    ses.command('set_sheet_scale', {'sheet': 's1', 'scale': '1:1'})
    assert _room(ses) == []
    _rebuild(ses, lock, models['more'], ALL)
    assert _box(ses.doc, 's1') == '1:1' == links.shown_scales(ses.doc)['v_front']
    assert any(t.startswith('FRONT has no room at scale 1:1') for t in _room(ses)) and len(_room(ses)) <= 2


def test_a_smaller_sheet_leaves_an_exploded_views_typed_scale():
    doc = _view(_go(_go(None, 'add_sheet', id='s1'), 'add_sheet', id='s2'), 's2', 'e')
    doc = links.set_view_scale(doc, 'e', '3:1')[0]
    e = next(x for x in doc['sheets'][1]['elements'] if x['id'] == 'e')
    e['own_scale'] = True
    doc = _go(doc, 'set_sheet_size', size='A')
    assert links.shown_scales(links.fit_lone_views(doc)[0])['e'] == '3:1'
    del next(x for x in doc['sheets'][1]['elements'] if x['id'] == 'e')['own_scale']
    assert links.shown_scales(links.fit_lone_views(doc)[0])['e'] != '3:1'


def test_balloons_of_an_exploded_view_stand_round_it_at_every_scale(tmp_path, monkeypatch):
    """Seen in work Fusion 2027-01-02: 1:2 to 1:12.5 in one step piled the balloons up, and back at 1:2 they stood far out."""
    import math

    import test_grown as grown
    from sheet2d.model import DrawingDocument
    from sheet2d.partpick import balloon_tip
    plates = [('Q%d' % i, (0, 0, 12 * i, 90 - 8 * i, 60 - 5 * i, 12 * i + 10)) for i in range(7)]
    monkeypatch.setattr(grown, 'OLD', tuple(n for n, _box_ in plates))
    monkeypatch.setattr(grown, 'NUMBERS', {n: 'PRT-%04d' % i for i, (n, _box_) in enumerate(plates)})
    monkeypatch.setattr(grown, 'LIFTS', {n: 40 * i for i, (n, _box_) in enumerate(plates)})
    ses, _lock = _drawing({'was': grown._model(tmp_path / 'stack.step', *plates)}, tmp_path, monkeypatch, exploded=True)
    sheet, vid = next((s['id'], el['id']) for s in ses.doc['sheets'] for el in s['elements'] if el.get('kind') == 'exploded')

    def longest():
        doc = DrawingDocument.from_dict(ses.doc)
        return max(math.dist((b['x'], b['y']), balloon_tip(doc, b)) for s in ses.doc['sheets'] for b in s['elements']
                   if b['type'] == 'balloon' and b['view'] == vid)
    for scale, far in (('1:2', 80), ('1:12.5', 45), ('1:2', 80)):           # mm: they stood 122 mm out
        ses.command('set_sheet_scale', {'sheet': sheet, 'scale': scale})
        assert _wrong(ses) == [] and longest() < far
