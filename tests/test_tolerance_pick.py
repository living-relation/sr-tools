"""ADR-388: the engineer picks the drawing's tolerance block on the Sheet tab and sees a sample of each one first."""
import pytest

from sheet2d import annotate as A
from sheet2d import processes as P
from sheet2d import tolblock as T
from sheet2d.commands import execute
from sheet2d.model import DrawingDocument, process_problem, props_with_process, resolved_title


def drawing(note='', units='in', **props):
    doc = execute(execute(None, 'add_sheet', {'id': 's1'})['document'], 'set_title', {'field': 'units', 'value': units})['document']
    if note:
        doc = execute(doc, 'set_process', {'text': note, 'confirm': True})['document']
    doc['properties'].update(props)
    return doc


def pick(doc, key):
    return execute(doc, 'set_tolerance_block', {'block': key})['document']


def prints(doc):
    d = DrawingDocument.from_dict(doc)
    return resolved_title(d, d.sheets[0], 1, len(d.sheets))['tol']


def rows(doc):
    return [(c[0], c[3]) for c in T.summary(DrawingDocument.from_dict(doc))['choices']]


def test_every_block_of_the_table_can_be_picked():
    """A row or a process added to the table later must get a line in the list too."""
    used = {c for _k, _g, _l, note, material, t in T.CHOICES if note != 'WIRE HARNESS'
            for axis in ('xy', 'z') for c in P.tol_classes(note, material, t, axis)}
    assert used == set(P.TOL_STD)
    named = {k for c in T.CHOICES for k in P.keys(c[3])}
    same = {'turn': 'mill', 'co2_laser': 'laser'}           # one line for both: they hold the same
    assert named | set(same) == set(P.TOL_CLASS) - {'generic'} | {'harness'}
    assert all(P.TOL_CLASS[a] == P.TOL_CLASS[b] and P.THICK_CUT.get(a) == P.THICK_CUT.get(b) for a, b in same.items())
    for _k, _g, _l, note, _m, _t in T.CHOICES:
        assert len(P.keys(note)) == (1 if note else 0), note        # one way of making, read as that one


@pytest.mark.parametrize('units', ['in', 'mm'])
@pytest.mark.parametrize('choice', T.CHOICES, ids=lambda c: c[0])
def test_a_pick_prints_what_its_process_prints_and_what_the_sample_showed(choice, units):
    key, _group, _label, note, material, t_mm = choice
    doc = drawing('CNC MILLED', units)
    sample = dict(rows(doc))[key]
    after = pick(doc, key)
    assert prints(after) == sample == A.block_text({'units': units, 'process': note, 'material': material, 'thin_mm': t_mm})
    assert DrawingDocument.from_dict(after).to_dict()['properties']['tol_block'] == key     # kept in the file


def test_the_pick_stays_when_the_process_changes_and_empty_follows_it_again():
    doc = pick(drawing('CNC MILLED'), 'waterjet')
    assert '\u00b1.010' in prints(doc)
    doc = execute(doc, 'set_process', {'text': 'PLASMA CUT', 'confirm': True})['document']
    assert '\u00b1.010' in prints(doc) and '\u00b1.030' not in prints(doc)
    doc = pick(doc, '')
    assert '\u00b1.030' in prints(doc) and 'tol_block' not in DrawingDocument.from_dict(doc).to_dict()['properties']


def test_a_size_takes_its_tolerance_from_the_pick():
    props = props_with_process(DrawingDocument.from_dict(pick(drawing('CNC MILLED'), 'large_weldment')))
    assert A.block_value(props, 3) == .063 and A.block_value(dict(props, tol_block=None), 3) == .005


def test_an_assembly_can_have_another_block_too():
    doc = drawing()
    doc['bom'] = [{'item': 1, 'pn': 'A', 'desc': 'A', 'qty': 2}, {'item': 2, 'pn': 'B', 'desc': 'B', 'qty': 1}]
    assert '\u00b1.005' in prints(doc) and '\u00b1.063' in prints(pick(doc, 'large_weldment'))


def test_a_pick_takes_the_place_of_rows_typed_before():
    doc = execute(drawing('CNC MILLED'), 'set_tolerance_tiers', {'tiers': [{'decimals': 2, 'value': .5}], 'angle': 3})['document']
    now = T.summary(DrawingDocument.from_dict(doc))
    assert now['now'] == T.OWN and now['choices'][0][3] == prints(doc) and '\u00b1.5' in prints(doc)
    doc = pick(doc, 'press_brake')
    assert '\u00b1.5' not in prints(doc) and 'ANGLES \u00b11\u00b0' in prints(doc)
    assert T.summary(DrawingDocument.from_dict(doc))['now'] == 'press_brake'


def test_how_the_part_is_made_is_still_asked():
    """The pick fills the block; the process note and the kind of weldment stay the engineer's to say (ADR-301, ADR-378)."""
    doc = drawing(process_confirmed=False)
    assert 'NOT SET' in prints(doc) and 'block is empty' in process_problem(DrawingDocument.from_dict(doc))
    doc = pick(doc, 'mill_metal')
    line = process_problem(DrawingDocument.from_dict(doc))
    assert '\u00b1.005' in prints(doc) and 'Save to vault stops' in line and 'empty' not in line
    welded = pick(drawing('WELDED'), 'welded_sheet')
    line = process_problem(DrawingDocument.from_dict(welded))
    assert '\u00b1.030' in prints(welded) and 'which kind' in line and 'empty' not in line


def test_engraved_marks_keep_their_row():
    assert 'ENGRAVED MARKS' in prints(pick(drawing('CNC MILLED, LASER ENGRAVED'), 'waterjet'))


def test_build_direction_follows_the_block_in_force():
    doc = pick(drawing('CNC MILLED'), 'mjf')
    doc = execute(doc, 'set_build_direction', {'axis': '+Z'})['document']
    assert 'XY' in prints(doc) and '\u00b1.020' in prints(doc) and '\u00b1.030' in prints(doc)
    assert dict(rows(doc))['mjf'] == prints(doc)
    assert 'XY' not in prints(pick(doc, 'waterjet'))


def test_a_pick_nobody_knows_is_refused_and_one_from_a_newer_version_is_no_pick():
    with pytest.raises(ValueError, match='tolerance block'):
        execute(drawing(), 'set_tolerance_block', {'block': 'titanium'})
    newer = drawing('PLASMA CUT', tol_block='from_later')
    assert '\u00b1.030' in prints(newer) and T.summary(DrawingDocument.from_dict(newer))['now'] == ''


def test_sheet_metal_keeps_its_long_bend_angle_and_an_as_modeled_part_takes_no_pick(monkeypatch):
    from sheet2d import sheetmetal
    facts = {'cut': 'laser', 'bends': 1, 't_mm': 2.0, 'angle': 2.0, 'override': None}
    monkeypatch.setattr(sheetmetal, 'block_facts', lambda _props: facts)
    doc = pick(drawing(), 'waterjet')
    assert '\u00b1.010' in prints(doc) and 'ANGLES \u00b12\u00b0' in prints(doc)
    facts['override'] = 'NO TOLERANCES'
    assert T.summary(DrawingDocument.from_dict(doc))['locked'] == T.AS_MODELED and prints(doc) == 'NO TOLERANCES'
    with pytest.raises(ValueError, match='as modeled'):
        pick(doc, 'pcb')


def test_the_editor_runs_it_in_one_undo_step_and_offers_it_on_the_sheet_tab():
    import os
    from drawing_editor.session import Session
    ses = Session(drawing('CNC MILLED'))
    ses.command('set_tolerance_block', {'block': 'plasma'})
    assert ses.scene()['tolerance']['now'] == 'plasma'
    ses.command('undo', {})
    assert ses.scene()['tolerance']['now'] == ''
    static = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), 'SRDrawing', 'drawing_editor', 'static')
    html, js = (open(os.path.join(static, n), encoding='utf-8').read() for n in ('index.html', 'editor.js'))
    sheet_tab = html.split('data-pane="sheet"')[1].split('</section>')[0]
    assert 'id="tol-pick"' in sheet_tab and 'id="tol-sample"' in sheet_tab and "run('set_tolerance_block'" in js
