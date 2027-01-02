"""Assemblies and sub-assemblies get no tolerances: their block says REFER TO COMPONENT DRAWINGS (handbuilt-cad DRAWING-RULES 58e, ADR-399).

Daniel, 2027-01-02: "Assembly and sub-assemblies all get the same "refer to component drawings" note in their tolerance block. Assemblies and
sub-assemblies can't get tolerances because of stack up. Cables and diagrams do get their own tolerance blocks"."""
import pytest

from sheet2d import annotate as A
from sheet2d import tolblock as T
from sheet2d.commands import execute
from sheet2d.model import DrawingDocument, props_with_process, resolved_title

SCREW = {'pn': 'SHC-M5x0.8 x 20 18-8 SS', 'desc': 'Screw, M5x0.8 x 20, 18-8 SS'}
MILLED, PRINTED = {'mat': 'CNC MILLED 6061'}, {'mat': 'PA12, MJF'}


def assembly(*rows, units='mm', note='', **props):
    doc = execute(execute(None, 'add_sheet', {'id': 's1'})['document'], 'set_title', {'field': 'units', 'value': units})['document']
    if note:
        doc = execute(doc, 'set_process', {'text': note, 'confirm': True})['document']
    doc['bom'] = [dict({'key': 'k%d' % i, 'item': i, 'qty': 1, 'pn': 'P-%d' % i, 'desc': 'PLATE', 'mat': ''}, **row) for i, row in enumerate(rows, 1)]
    doc['properties'].update(props)
    return doc


def prints(doc):
    d = DrawingDocument.from_dict(doc)
    return resolved_title(d, d.sheets[0], 1, len(d.sheets))['tol']


def refers(unit='MILLIMETERS'):
    return 'DIMENSIONS ARE IN %s\nTOLERANCES:\n  REFER TO COMPONENT DRAWINGS\nINTERPRET PER ASME Y14.5-2018' % unit


@pytest.mark.parametrize('doc', [
    assembly(MILLED, dict(SCREW, qty=8)), assembly(MILLED, PRINTED), assembly({'sub': 1}), assembly(dict(MILLED, qty=2)), assembly(MILLED, PRINTED, note='CNC MILLED'),
    assembly(MILLED, {'desc': 'PCBA, CONTROL'}, note='PCB'), assembly(note='PCB'),
    assembly(MILLED, PRINTED, tol_block='mill_metal'), assembly(MILLED, PRINTED, tol='TYPED BY HAND'),
    assembly(MILLED, PRINTED, tol_tiers=[{'decimals': 1, 'value': .1}], tol_angle=3, tol_own_units='in')],
    ids=['screws', 'mixed', 'one sub-assembly', 'two of a part', 'a note', 'board in it', 'a board', 'a pick before', 'words before', 'numbers before'])
def test_every_assembly_prints_the_same_block(doc):
    assert prints(doc) == refers()
    props = props_with_process(DrawingDocument.from_dict(doc))
    assert A.block_tiers(props) == [] and A.block_value(props, 1) is None


def test_the_unit_stays_the_models():
    assert prints(assembly(MILLED, PRINTED, units='in')) == refers('INCHES')
    assert prints(assembly(MILLED, PRINTED, units='')) .startswith('UNITS NOT SET: SEE MODEL\nTOLERANCES:\n  REFER TO')


def test_a_harness_a_part_and_a_weldment_keep_their_own_block():
    wires = prints(assembly({'desc': 'CONNECTOR'}, {'desc': 'WIRE', 'qty': 4}, note='WIRE HARNESS'))
    assert 'REFER TO' not in wires and wires == prints(assembly(note='WIRE HARNESS'))
    assert '\u00b10.13' in prints(assembly(MILLED, note='CNC MILLED')) and 'REFER TO' not in prints(assembly(MILLED, note='CNC MILLED'))
    welded = assembly(MILLED, MILLED, note='LARGE WELDMENT')
    assert 'REFER TO' in prints(welded) and 'REFER TO' not in prints(dict(welded, properties=dict(welded['properties'], weldment={'rows': []})))


def test_the_sheet_tab_has_nothing_to_pick_or_change_there():
    from drawing_editor.session import Session
    doc = assembly(MILLED, PRINTED)
    shown = Session(doc).scene()['tolerance']
    assert [c[:3] for c in shown['choices']] == [['', '', 'Refer to component drawings']] and shown['choices'][0][3] == refers() and shown['numbers'] is None
    for name, args in (('set_tolerance_block', {'block': 'mill_metal'}), ('change_tolerance_block', {'rows': [1, 1, 1], 'angle': 1}), ('set_tolerance_tiers', {'angle': 2})):
        with pytest.raises(ValueError, match='an assembly gets no tolerances'):
            execute(doc, name, args)
    assert len(T.summary(DrawingDocument.from_dict(assembly(note='WIRE HARNESS')))['choices']) > 5


def test_nothing_asks_how_its_parts_are_made():
    from drawing_editor.session import Session
    ses = Session(assembly({'mat': '6061-T6'}, {'mat': 'A36'}))
    assert not [t for t in ses.part_checks() + [c['text'] for c in ses.scene()['sheet_checks']] if 'made' in t or 'olerance' in t]
