"""ADR-392: the engineer changes the numbers of the tolerance block for one drawing; the block itself never changes."""
import copy
import os

import pytest

from sheet2d import annotate as A
from sheet2d import processes as P
from sheet2d import tolblock as T
from sheet2d.commands import execute
from sheet2d.drawingdiff import _block
from sheet2d.model import DrawingDocument, props_with_process, resolved_title, tol_mismatch_text


def drawing(note='CNC MILLED', units='in', block=''):
    doc = execute(execute(None, 'add_sheet', {'id': 's1'})['document'], 'set_title', {'field': 'units', 'value': units})['document']
    doc = execute(doc, 'set_process', {'text': note, 'confirm': True})['document']
    return execute(doc, 'set_tolerance_block', {'block': block})['document'] if block else doc


def change(doc, **args):
    return execute(doc, 'change_tolerance_block', args)['document']


def prints(doc):
    d = DrawingDocument.from_dict(doc)
    return resolved_title(d, d.sheets[0], 1, len(d.sheets))['tol']


def numbers(doc):
    return T.numbers(DrawingDocument.from_dict(doc))


def summary(doc):
    return T.summary(DrawingDocument.from_dict(doc))


def test_the_change_prints_here_and_nowhere_else():
    table, other, before = copy.deepcopy((P.TOL_STD, P.HARNESS_LEN)), drawing(block='waterjet'), prints(drawing(block='waterjet'))
    doc = change(drawing(block='waterjet'), rows=[.1, .02, .004], angle=.5)
    assert '.XXX  \u00b1.004' in prints(doc) and 'ANGLES \u00b1.5' in prints(doc).replace('0.5', '.5')
    assert prints(other) == before and (P.TOL_STD, P.HARNESS_LEN) == table
    shown = summary(doc)
    assert shown['now'] == T.OWN and shown['choices'][0][2] == 'Changed here: Waterjet cut, any thickness'
    assert dict((c[0], c[3]) for c in shown['choices'])['waterjet'] == before       # the sample of the block stays the block's


def test_the_standard_numbers_stay_beside_the_changed_ones():
    doc = change(drawing(), rows=[.1, .01, .002], angle=1)
    now = numbers(doc)
    assert [r[:3] for r in now['rows']] == [['.X', .1, .1], ['.XX', .01, .01], ['.XXX', .005, .002]] and now['angle'] == [1, 1] and now['changed']


def test_sizes_take_the_changed_row():
    props = props_with_process(DrawingDocument.from_dict(change(drawing(), rows=[.1, .01, .002], angle=1)))
    assert A.block_value(props, 3) == .002 and A.block_value(props, 2) == .01


def test_back_to_the_standard_block_keeps_the_pick():
    doc = drawing(block='waterjet')
    back = change(change(doc, rows=[.2, .1, .05], angle=3), standard=True)
    assert prints(back) == prints(doc) and summary(back)['now'] == 'waterjet' and not numbers(back)['changed']


def test_the_standard_numbers_typed_again_are_no_change():
    doc = drawing()
    same = change(doc, rows=['.1', '.01', '0.005'], angle='1')
    assert summary(same)['now'] == '' and prints(same) == prints(doc)


def test_picking_another_block_takes_the_changes_away():
    doc = execute(change(drawing(), rows=[.2, .1, .05], angle=3), 'set_tolerance_block', {'block': 'plasma'})['document']
    assert prints(doc) == prints(drawing(block='plasma')) and not set(DrawingDocument.from_dict(doc).properties) & {'tol_tiers_xy', 'tol_harness', 'tol_own_units'}


def test_a_3d_print_keeps_its_two_columns():
    doc = execute(drawing('SLS'), 'set_build_direction', {'axis': '+Z'})['document']
    doc = change(doc, xy=[.1, .03, .011], rows=[.1, .04, .022], angle=1)
    row = [line for line in prints(doc).split('\n') if '.XXX' in line][0]
    assert row.index('.011') < row.index('.022') and numbers(doc)['xy'][2][1:3] == [.012, .011]
    assert 'OR \u00b10.3% OF SIZE IF LARGER' in prints(doc)            # only numbers change: the line for a large print stays
    with pytest.raises(ValueError, match='every row'):
        change(doc, rows=[.1, .04, .022], angle=1)


def test_a_harness_has_a_number_for_each_length():
    doc = drawing('WIRE HARNESS')
    assert [r[1] for r in numbers(doc)['harness']] == [1, 2, 4, 6, 5]
    doc = change(doc, harness=[1, 3, 4, 6, 7])
    assert 'TO 60 +3' in prints(doc) and '+7%' in prints(doc) and 'NEVER SHORT' in prints(doc)
    assert prints(change(doc, standard=True)) == prints(drawing('WIRE HARNESS'))


@pytest.mark.parametrize('bad', [[.1, .01], [.1, .01, 0], [.1, .01, -1], [.1, .01, 'x'], [.1, .01, 'nan'], [.1, .01, ''], None])
def test_a_wrong_number_changes_nothing(bad):
    with pytest.raises(ValueError, match='tolerance block'):
        change(drawing(), rows=bad, angle=1)
    with pytest.raises(ValueError, match='angle'):
        change(drawing(), rows=[.1, .01, .004], angle=200)


def test_no_numbers_to_change_before_the_process_is_picked():
    doc = execute(None, 'add_sheet', {'id': 's1'})['document']
    doc = execute(doc, 'set_title', {'field': 'units', 'value': 'in'})['document']
    doc['properties']['process_confirmed'] = False
    assert numbers(doc) is None
    with pytest.raises(ValueError, match='Pick how the part is made'):
        change(doc, rows=[.1, .01, .004], angle=1)


def test_numbers_typed_in_the_other_unit_never_ship():
    doc = change(drawing(), rows=[.1, .01, .002], angle=1)
    doc = execute(doc, 'set_title', {'field': 'units', 'value': 'mm'})['document']
    props = DrawingDocument.from_dict(doc).properties
    assert A.tol_units_mismatch(props) == {'in'} and 'type the values again' in tol_mismatch_text(props)      # Save to vault stops on this
    assert [r[2] for r in numbers(doc)['rows']] == [r[1] for r in numbers(doc)['rows']]


def test_it_is_another_tolerance_so_a_released_drawing_takes_a_letter():
    was, now = (DrawingDocument.from_dict(d) for d in (drawing(), change(drawing(), rows=[.1, .01, .002], angle=1)))
    assert _block(was) != _block(now)


def test_it_is_kept_in_the_drawing_file_and_undone_in_one_step():
    from drawing_editor.session import Session
    ses = Session(drawing())
    ses.command('change_tolerance_block', {'rows': [.1, .01, .002], 'angle': 1})
    assert prints(DrawingDocument.from_dict(ses.doc).to_dict()) == prints(ses.doc) and '.002' in prints(ses.doc)
    ses.command('undo', {})
    assert ses.scene()['tolerance']['now'] == ''


def test_the_sheet_tab_has_the_boxes():
    static = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), 'SRDrawing', 'drawing_editor', 'static')
    html, js = (open(os.path.join(static, n), encoding='utf-8').read() for n in ('index.html', 'editor.js'))
    sheet_tab = html.split('data-pane="sheet"')[1].split('</section>')[0]
    assert 'Change for this drawing only' in sheet_tab and 'Back to the standard block' in sheet_tab and "run('change_tolerance_block'" in js
