"""ADR-357: the engineer types any scale, for the sheet or for one view; it prints where it is used and a Rebuild keeps it."""
import pytest

from drawing_editor import links
from sheet2d.commands import execute
from sheet2d.drawingfile import read_drawing_file, write_drawing_file
from test_grown import ALL, OLD, _balloons, _drawing, _rebuild, _wrong, models  # noqa: F401 - models is the fixture
from test_sheet_scale import _box, _go, _view

TYPED = ('1:7', '1:12.5', '1:33.3333', '1:300', '1:1000', '1:30000', '25:1', '7:1', '1 : 40', '1/8', '0.125')


def _caption(doc, vid):
    return execute(doc, 'view_caption', {'id': vid})['result']['caption']


@pytest.mark.parametrize('text', TYPED)
def test_any_ratio_prints_in_the_box_and_on_the_label(text, tmp_path):
    shown = {'1 : 40': '1:40', '1/8': '1:8', '0.125': '1:8'}.get(text, text)
    doc = _view(_view(_go(None, 'add_sheet', id='s1'), 's1', 'v1', 'front'), 's1', 'v2')
    path = str(tmp_path / 'typed.srdrawing')
    write_drawing_file(path, _go(doc, 'set_sheet_scale', sheet='s1', scale=text))
    one = read_drawing_file(path)['document']
    assert _box(one, 's1') == shown and _caption(one, 'v1') == []
    write_drawing_file(path, _go(doc, 'set_view_scale', id='v2', scale=text))
    two = read_drawing_file(path)['document']
    assert _box(two, 's1') == '1:1' and _caption(two, 'v2')[-1] == 'SCALE ' + shown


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


def test_a_typed_scale_with_no_place_left_steps_down_and_checks_says_so(models, tmp_path, monkeypatch):  # noqa: F811
    ses, lock = _drawing(models, tmp_path, monkeypatch)
    ses.command('set_view_scale', {'id': 'v_trimetric', 'scale': '2:1'})
    _rebuild(ses, lock, models['was'], OLD)
    assert _wrong(ses) == [] and links.shown_scales(ses.doc)['v_trimetric'] == '1:1'
    assert _caption(ses.doc, 'v_trimetric') == []
    assert any('from scale 2:1 to 1:1' in c['text'] for c in ses.scene()['sheet_checks'])
