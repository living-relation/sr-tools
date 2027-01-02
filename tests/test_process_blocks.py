"""One simple tolerance block for every process (ADR-218, handbuilt-cad DRAWING-RULES 58)."""
import pytest

from sheet2d import annotate as A
from sheet2d import processes as P
from sheet2d.canvas import tol_lines, tol_max_lines
from sheet2d.commands import execute
from sheet2d.model import DrawingDocument, props_with_process


@pytest.mark.parametrize('note, keys, kind, plate', [
    ('PROCESS: MJF, PA12', ['mjf', 'printed'], 'printed', False), ('PROCESS: FFF, PLA', ['fdm'], 'printed', False),
    ('printed circuit board', ['pcb'], 'pcb', False), ('CABLE ASSEMBLY', ['harness'], 'harness', False),
    ('CNC ROUTED', ['router'], 'cut', True), ('CO2 LASER CUT', ['co2_laser'], 'cut', True),
    ('CNC PLASMA CUT', ['plasma'], 'cut', True), ('TUBE LASER CUT', ['laser'], 'machined', False),
    ('LASER CUT, CNC MACHINED', ['laser', 'mill'], 'machined', True),
    ('CNC MACHINED, LASER ENGRAVED', ['mill', 'laser_engrave'], 'machined', False),
    ('LASER CUT, PRESS BRAKE', ['laser', 'press_brake'], 'bent', True),
    ('PLASMA CUT, BENT, WELDED', ['plasma', 'press_brake', 'weldment'], 'welded', False),
    ('LASER CUT, WELDED SHEET METAL', ['laser', 'welded_sheet'], 'welded', False), ('sheet metal weldment', ['welded_sheet'], 'welded', False),
    ('LARGE WELDMENT, A36', ['large_weldment'], 'welded', False),
    ('LASER ENGRAVED', ['laser_engrave'], 'generic', False), ('INJECTION MOLDED', [], '', False), (None, [], '', False)])
def test_the_note_names_its_processes(note, keys, kind, plate):
    assert (P.keys(note), P.kind(note), P.is_plate_cut(note)) == (keys, kind, plate)


A_, Y, C, V = (.1, .01, .005), (.1, .02, .017), (.1, .02, .012), (.1, .04, .035)     # CAD, the heights of nylon, MJF and FDM in inches (ADR-385, ADR-395)
T, N, R, L = (.1, .02, .010), (.1, .02, .015), (.1, .06, .030), (.2, .13, .063)   # cut, bent and sawn, punch, rough, large weldment (ADR-378, ADR-390)


@pytest.mark.parametrize('note, material, t_mm, rows', [
    (None, None, None, A_), ('ASSEMBLY', None, None, A_), ('CNC MILLED', '6061-T6', None, A_), ('CNC TURNED', None, None, A_), ('SAW CUT', None, None, T), ('CNC MILLED', 'DELRIN', None, T),
    (None, 'BIRCH PLYWOOD', None, T), ('PCB', None, None, A_), ('PCB', 'FR4', None, A_), ('WATERJET', None, 2.0, T), ('LASER CUT', None, 2.0, A_),
    ('LASER CUT', None, 6.34, A_), ('LASER CUT', None, 6.35, T), ('CO2 LASER CUT', None, 6.35, T), ('PUNCHED', None, 3.302, A_), ('PUNCHED', None, 3.4, N),
    ('CNC ROUTED', None, 12.0, A_), ('LASER CUT, CNC MILLED', None, 10.0, T), ('LASER CUT, CNC MILLED', None, 2.0, A_), ('CNC MILLED', '6061-T6', 10.0, A_), ('LASER CUT, PRESS BRAKE', None, 2.0, T), ('SAW CUT, PRESS BRAKE', None, None, T),
    ('MJF, PA12', None, None, C), ('SLS', 'Nylon 12', None, Y), ('3D PRINTED', 'POLYAMIDE', None, Y), ('MJF', None, None, C), ('MJF', 'TPU', None, C), ('FDM', 'PA6', None, V), ('FDM', None, None, V), ('PLASMA CUT', None, 6.0, R), ('WELDED SHEET METAL', None, None, R),
    ('PLASMA CUT, LARGE WELDMENT', None, None, L), ('LASER CUT, BENT, WELDED SHEET METAL', None, None, R)])
def test_each_process_has_its_row_values_and_several_take_the_loosest(note, material, t_mm, rows):
    assert P.dec_rows(note, material, t_mm) == pytest.approx(rows)


def test_every_block_reads_the_same():
    assert A.block_text({'units': 'in'}).split('\n') == [
        'DIMENSIONS ARE IN INCHES', 'TOLERANCES:', '  .X    \u00b1.1', '  .XX   \u00b1.01', '  .XXX  \u00b1.005',
        '  ANGLES \u00b11\u00b0', A.ASME_LINE]
    assert A.block_text({'units': 'mm'}).split('\n') == [
        'DIMENSIONS ARE IN MILLIMETERS', 'TOLERANCES:', '  X     \u00b10.5', '  X.X   \u00b10.25', '  X.XX  \u00b10.13',
        '  ANGLES \u00b11\u00b0', A.ASME_LINE]
    assert A.block_text({'units': 'in', 'process': 'FDM'}).split('\n')[2:5] == [
        '  .X    \u00b1.1', '  .XX   \u00b1.04', '  .XXX  \u00b1.035']
    # the mm block prints its own values, each with its row's decimals
    assert A.block_text({'units': 'mm', 'process': 'LARGE WELDMENT'}).split('\n')[2:5] == [
        '  X     \u00b15', '  X.X   \u00b13.2', '  X.XX  \u00b11.60']
    assert A.block_text({'units': 'mm', 'process': 'SLS', 'material': 'PA12'}).split('\n')[2:5] == ['  X     \u00b11', '  X.X   \u00b10.6', '  X.XX  \u00b10.42']
    assert A.block_text({'units': 'mm', 'process': 'PCB'}) == A.block_text({'units': 'mm'})        # an assembled board is an assembly (ADR-390)
    for note in (None, 'FDM', 'PCB', 'MJF', 'MJF, PA12', 'SAWN', 'WELDED SHEET METAL', 'LARGE WELDMENT', 'PLASMA CUT', 'LASER CUT, PRESS BRAKE', 'WATERJET'):
        for units in ('in', 'mm'):
            values = [t['value'] for t in A.block_tiers({'units': units, 'process': note})]
            assert values == sorted(set(values), reverse=True)          # no two rows share a value; finer is tighter
    for units in ('in', 'mm'):
        for note in (None, 'FDM', 'PCB', 'WIRE HARNESS', 'MJF', 'PLASMA CUT, BENT, LARGE WELDMENT', 'CNC MILLED, LASER ENGRAVED'):
            props = {'units': units, 'process': note}
            text = A.block_text(props)
            assert 'ISO' not in text and A.tol_units(text) == {units} and text.endswith(A.ASME_LINE)
            assert tol_lines(text) == text.split('\n') and len(tol_lines(text)) <= tol_max_lines()
            assert 'ANGLES \u00b13\u00b0' in A.block_text(dict(props, tol_angle=3)) or note == 'WIRE HARNESS'
            assert '  .XX   \u00b1.02\n  ANGLES' in A.block_text(dict(props, units='in', tol_tiers=[{'decimals': 2, 'value': .02}]))


@pytest.mark.parametrize('note', ['WELDED', 'PLASMA CUT, BENT, WELDED', 'WELDMENT'])
def test_welded_without_its_kind_has_no_rows_and_stops_the_save(note):
    """ADR-378: the two kinds have different blocks, so the program asks and never guesses."""
    from drawing_editor.session import Session
    from drawing_editor.sheetchecks import vault_stops
    doc = execute(execute(None, 'add_sheet', {'id': 's1'})['document'], 'set_title', {'field': 'units', 'value': 'in'})['document']
    ses = Session(execute(doc, 'set_process', {'text': note, 'confirm': True})['document'])

    def now():
        d = DrawingDocument.from_dict(ses.doc)
        return A.block_text(props_with_process(d)), [t for t in vault_stops(d) if 'Welded' in t], ses.scene()['process']
    block, stops, process = now()
    assert 'PROCESS NOT PICKED' in block and '\u00b1' not in block and len(stops) == 1 and process['ask']
    assert [c[0] for c in process['choices'][:2]] == ['WELDED SHEET METAL', 'LARGE WELDMENT'] and not {'WELDED', 'WELDMENT'} & set(process['steps'])
    ses.command('set_process', {'processes': process['steps'] + ['LARGE WELDMENT'], 'confirm': True})
    block, stops, process = now()
    assert '\u00b1.063' in block and not stops and not process['ask']


def test_the_rows_in_force_follow_the_process():
    assert A.block_tiers({'units': 'in', 'process': 'FDM'}) == [
        {'decimals': 1, 'value': .1}, {'decimals': 2, 'value': .04}, {'decimals': 3, 'value': .035}]
    assert A.block_tiers({'units': 'mm', 'process': 'PLASMA CUT'}) == [
        {'decimals': 0, 'value': 2.0}, {'decimals': 1, 'value': 1.5}, {'decimals': 2, 'value': .76}]
    assert A.block_value({'units': 'mm'}, 1) == .25 and A.block_value({'units': 'mm'}, 0) == .5
    assert A.block_tiers({'process': 'FDM'}) == []          # no unit read: no rows, no guess
    assert A.block_tiers({'units': 'in', 'part_type': 'print_mjf'})[2]['value'] == .012     # an older drawing's part type


@pytest.mark.parametrize('units, first, last', [('in', 'TO 12 +1  TO 60 +2', 'OVER 300 +5%'),
                                                ('mm', 'TO 300 +25  TO 1500 +50', 'OVER 7500 +5%')])
def test_a_harness_has_its_own_length_rows(units, first, last):
    props = {'units': units, 'process': 'WIRE HARNESS'}
    text = A.block_text(props).split('\n')
    assert text[1:5] == ['HARNESS TOLERANCES:', '  LENGTH (NEVER SHORT): ' + first, text[3],
                         '  POSITIONS: \u00b1 HALF THE LENGTH TOLERANCE'] and text[3].endswith(last)
    assert not any('ANGLES' in line for line in text) and A.block_tiers(props) == []


def test_engraved_marks_add_one_row():
    text = A.block_text({'units': 'in', 'process': 'CNC MACHINED, LASER ENGRAVED'}).split('\n')
    assert text[-2:] == ['ENGRAVED MARKS: POSITION \u00b1.020', A.ASME_LINE]
    assert 'POSITION \u00b10.5' in A.block_text({'units': 'mm', 'process': 'LASER ENGRAVED'})
    assert 'ENGRAVED' not in A.block_text({'process': 'LASER ENGRAVED'})        # no unit read, no length
    assert 'ENGRAVED' not in A.block_text({'units': 'in', 'process': 'WIRE HARNESS, LASER MARKED'})


def test_an_assembly_refers_to_its_parts_drawings():
    def block(note, bom):
        doc = execute(None, 'add_sheet', {'id': 's1'})['document']
        doc = execute(doc, 'set_title', {'field': 'units', 'value': 'in'})['document']
        doc = dict(execute(doc, 'set_process', {'text': note})['document'], bom=bom)
        return A.block_text(props_with_process(DrawingDocument.from_dict(doc)))
    one = {'item': 1, 'pn': 'A', 'qty': 1}
    rows = [one, dict(one, item=2, pn='B')]
    assert '\u00b1.012' in block('MJF, PA12', [one]) and '\u00b1.012' in block('MJF, PA12', [])
    assert all('REFER TO COMPONENT DRAWINGS' in block('MJF, PA12', bom) for bom in ([dict(one, qty=2)], rows))        # ADR-399
    assert 'HARNESS TOLERANCES' in block('WIRE HARNESS', rows)
