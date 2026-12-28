"""ADR-386, Daniel 2026-12-28: a circuit board is one item. One part number and one file; the chips and connectors on it stay
inside it, not numbered and not split."""
import json

import pytest

import drawing_job
import generate_sheet
import lifecycle_fusion as lf
from sheet2d.meshparts import says_board
from sheet2d.model import DrawingDocument, process_text
from srdp_lifecycle import bom_list, flow, handover, materials, part_numbers, processnote
from srdp_lifecycle.imported import boards
from test_rename_in_fusion import _Comp, _Design, _Items

BOARD, CHIP, BOX = (100, 60, 1.6), (10, 10, 1.4), (120, 80, 30)


@pytest.mark.parametrize('text', ['CTRL PCB', 'PCBA, MOTOR DRIVER', 'PRT-0012 CIRCUIT BOARD', 'Main_PCB v3', 'PCB, POWER BOX', 'printed circuit board'])
def test_a_name_that_says_circuit_board(text):
    assert says_board(text)


@pytest.mark.parametrize('text', ['PCB BRACKET', 'PCB MOUNTING PLATE', 'COVER, PCB', 'PRT-0003 BRACKET FOR PCB', 'PCB_ENCLOSURE', 'CIRCUIT BREAKER', 'CLIPBOARD', ''])
def test_a_name_that_says_something_else(text):
    assert not says_board(text)


def _solid(size):
    ends = [type('P', (), dict(zip('xyz', p)))() for p in ((0, 0, 0), [s / 10 for s in size])]
    return type('Body', (), {'name': 'Body1', 'isSolid': True, 'boundingBox': type('B', (), {'minPoint': ends[0], 'maxPoint': ends[1]})()})()


def _comp(cid, name, *sizes, inside=(), number=''):
    comp = _Comp(cid, name, list(inside), number=number)
    comp.bRepBodies = _Items([_solid(s) for s in sizes])
    return comp


def _design(*inside, name='CTRL PCB', linked=()):
    design = _Design(inside=list(inside))
    design.rootComponent.name, design.rootComponent.partNumber = name, ''

    def walk(occs, above):
        for occ in occs:
            occ.assemblyContext = above
            occ.isReferencedComponent = occ.component.id in linked
            occ.childOccurrences = occ.component.occurrences
            occ.fullPathName = (above.fullPathName + '+' if above else '') + occ.component.name + ':1'
            walk(occ.component.occurrences, occ)
    walk(design.rootComponent.occurrences, None)
    return design


def _on_board():
    return [_comp('pcb', 'Board', BOARD)] + [_comp('c%d' % i, 'R%d' % i, CHIP) for i in range(28)]


def test_a_board_opened_on_its_own_takes_one_number_and_is_never_split():
    records = lf.component_records(_design(*_on_board()))
    assert [r['id'] for r in records] == ['r'] and records[0]['board'] and len(records[0]['holds']) == 29
    assert [(r['id'], r['kind']) for r in part_numbers.plan(part_numbers.with_name_fields(records))] == [('r', 'PRT')]
    assert drawing_job.split_parts(records) == [] and flow.mixed(records) == []
    assert not any('only inside' in line or 'component of' in line for line in flow.vault_blockers({'records': records}))
    assert materials.missing(records) == []                # no one material is the board's
    assert processnote.chosen(records[0]) == 'PROCESS: PCB'


def test_a_board_inside_an_assembly_is_one_row_and_one_file():
    design = _design(_comp('b', 'CTRL PCB', inside=_on_board()), _comp('p', 'BASE', BOX), name='CONTROLLER')
    records = lf.component_records(design)
    assert [r['id'] for r in records] == ['r', 'b', 'p'] and not records[0].get('board')
    assert [p['id'] for p in drawing_job.split_parts(records)] == ['b', 'p']            # the board as one, nothing on it
    assert [r['kind'] for r in part_numbers.plan(part_numbers.with_name_fields(records))] == ['ASY', 'PRT', 'PRT']
    rows = bom_list.build_rows(bom_list.tidy(lf.placements(design), records), 'parts')
    assert [(r['name'], r['qty']) for r in rows] == [('CTRL PCB', 1), ('BASE', 1)]
    assert [what for row, what in bom_list.missing(rows) if row['id'] == 'b'] == ['part number', 'description']


def test_a_board_from_its_own_file_and_one_with_its_makers_number():
    for number, source in (('PRT-0007', 'made'), ('ARD-UNO-R4', 'bought')):
        board = _comp('b', 'CTRL PCB', inside=_on_board(), number=number)
        records = lf.component_records(_design(board, _comp('p', 'BASE', BOX), name='CONTROLLER', linked=('b',)))
        assert [r['id'] for r in records] == ['r', 'b', 'p']
        assert part_numbers.classify(records[1])['source'] == source


def test_the_board_is_all_the_design_holds():
    """An imported STEP: the file opens with one component, and only that one says it is a board."""
    records = lf.component_records(_design(_comp('b', 'MAIN PCB', inside=_on_board()), name='CTRL-7'))
    assert [r['id'] for r in records] == ['r'] and records[0]['board']


def test_a_board_whose_solids_sit_in_one_component():
    records = lf.component_records(_design(_comp('b', 'CTRL PCB', BOARD, CHIP, CHIP), _comp('p', 'BASE', BOX), name='CONTROLLER'))
    assert records[1]['board'] and records[1]['holds'] == [] and materials.missing(records[1:2]) == []


def _ids(design):
    return [r['id'] for r in lf.component_records(design)]


def test_what_is_not_one_board_stays_an_assembly():
    # a box named after the board in it: the box is larger than the board
    assert _ids(_design(_comp('b', 'Board', BOARD), _comp('x', 'Shell', BOX), name='PCB UNIT')) == ['r', 'b', 'x']
    # the same with a finished board in it: that one is the item
    assert _ids(_design(_comp('b', 'CTRL PCB', inside=_on_board()), _comp('x', 'Shell', BOX), name='PCB UNIT')) == ['r', 'b', 'x']
    # two boards and what holds them together
    two = [_comp(k, 'PCB ' + k, inside=[_comp(k + '1', 'Board', BOARD), _comp(k + '2', 'U1', CHIP)]) for k in 'ab']
    assert _ids(_design(*two, name='PCB STACK')) == ['r', 'a', 'b']
    # nothing says board
    assert len(_ids(_design(*_on_board(), name='CTRL'))) == 30


def test_a_part_of_ours_or_a_screw_on_the_board_is_never_hidden():
    recs = [dict(id='r', name='CTRL PCB', is_root=True), dict(id='b', name='Board'), dict(id='s', name='Sink', is_linked=True, part_number='PRT-0004')]
    sizes = {'b': [BOARD], 's': [CHIP]}
    assert boards(recs, [['b'], ['s']], sizes) == {}
    recs[2] = dict(id='s', name='Screw', fastener_pn='SSH-M4-12-SS')
    assert boards(recs, [['b'], ['s']], sizes) == {}
    recs[2] = dict(id='s', name='Sink', part_number='PRT-0004')             # numbered by an earlier click, not a file: still the board's
    assert boards(recs, [['b'], ['s']], sizes) == {'r': ['b', 's']}


def test_the_drawing_and_the_save_have_one_item(tmp_path):
    design = _design(*_on_board())
    records = lf.component_records(design)
    flow.write_work(str(tmp_path), {'records': records})
    parts = [{'occ': o.fullPathName, 'pieces': 1, 'ids': [o.component.id]} for o in design.rootComponent.allOccurrences]
    rows = generate_sheet.model_bom_rows(str(tmp_path), {'parts': parts})
    assert [(r['component_name'], r['qty'], r['material']) for r in rows] == [('CTRL PCB', 1, '')]
    assert generate_sheet.is_part_drawing(rows, records)
    assert [r['id'] for r in bom_list.build_rows(bom_list.tidy(lf.placements(design), records))] == ['r']

    step, bom = tmp_path / 'm.step', tmp_path / 'm.bom.json'
    step.write_text("ISO-10303-21;\nHEADER;\nFILE_SCHEMA(('AP214'));\nENDSEC;\nEND-ISO-10303-21;\n")
    bom.write_text(json.dumps({'components': [{'id': 'c1', 'name': 'R1', 'occurrences': ['R1:1'], 'part_number': ''}]}))
    records[0].update(part_number='PRT-0001', description='CONTROLLER PCB')
    record = flow.handover_record({'records': records, 'step': str(step), 'bom_json': str(bom)}, finished=False)
    assert record['kind'] == 'PRT' and record['children'] == [] and record['purchased'] == []


def test_a_board_row_of_an_assembly_goes_over_as_a_part():
    side = {'components': [{'id': 'b', 'name': 'PRT-0002 PCB', 'part_number': '', 'is_assembly': True, 'occurrences': ['PRT-0002 PCB:1']}]}
    kid, = handover.children_from_sidecar(side, {'b': {'board': True}})
    assert (kid['part_number'], kid['kind'], kid['source']) == ('PRT-0002', 'PRT', 'made')


def test_a_boards_drawing_shows_all_of_it_with_overall_sizes_only(tmp_path):
    pytest.importorskip('OCP')
    from circuit_boards import parts
    from thread_parts import write_tree
    step = str(tmp_path / 'model.step')
    write_tree(step, [('CTRL PCB', parts())])
    records = lf.component_records(_design(*_on_board()))
    (tmp_path / 'occurrences.json').write_text(json.dumps({'document': 'CTRL PCB', 'parts': [], 'placements': [], 'bodies': [], 'length_units': 'mm'}))
    flow.write_work(str(tmp_path), {'records': records, 'step': step})
    doc = generate_sheet.build_drawing(str(tmp_path))
    assert len(doc['sheets']) == 1 and not doc.get('bom')
    kinds = [e['type'] for e in doc['sheets'][0]['elements']]
    assert kinds.count('view') == 4 and kinds.count('dim') == 3 and 'balloon' not in kinds
    assert process_text(DrawingDocument.from_dict(doc))[0] == 'PROCESS: PCB'
    assert 'boards_drawn' not in doc['properties']          # nothing is left out on its own drawing
