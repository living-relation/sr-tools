"""An assembly's tolerance block is never tighter than a part in it (handbuilt-cad DRAWING-RULES 58e, ADR-395)."""
import pytest

from sheet2d import annotate as A
from sheet2d import blocks as B
from sheet2d import draftcheck
from sheet2d import processes as P
from sheet2d.commands import execute
from sheet2d.model import DrawingDocument, props_with_process


def assembly(*rows, units='mm', **props):
    doc = execute(execute(None, 'add_sheet', {'id': 's1'})['document'], 'set_title', {'field': 'units', 'value': units})['document']
    doc['bom'] = [dict({'key': 'k%d' % i, 'item': i, 'qty': 1, 'pn': 'P-%d' % i, 'desc': 'PLATE', 'mat': ''}, **row) for i, row in enumerate(rows, 1)]
    doc['properties'].update(props)
    return DrawingDocument.from_dict(doc)


def values(doc):
    return [t['value'] for t in A.block_tiers(props_with_process(doc))]


def block(doc):
    return A.block_text(props_with_process(doc))


def unsaid(doc):
    return [line for line, _s, _e in draftcheck.problems(doc, lambda *_a: 'x') if 'does not say how' in line]


SCREW = {'pn': 'SHC-M5x0.8 x 20 18-8 SS', 'desc': 'Screw, M5x0.8 x 20, 18-8 SS'}


@pytest.mark.parametrize('note', sorted(P.TOL_CLASS))
@pytest.mark.parametrize('material', [None, 'PA12', '6061-T6'])
def test_no_part_is_looser_than_its_assembly(note, material):
    for t_mm in (None, 50.0):
        assert all(a >= p for a, p in zip(B.rows(B.of_parts([('CNC MILLED', None), (note, material)]), False), P.mm_rows(note, material, t_mm)))


def test_a_part_nobody_said_how_counts_as_bent_and_is_listed():
    doc = assembly({'mat': '6061-T6'}, {'mat': 'A36'}, SCREW)
    assert values(doc) == list(P.TOL_STD['BENT'])
    assert unsaid(doc) == ['the parts list does not say how items 1, 2 are made, so the tolerance block takes the numbers of bent sheet metal: pick the block of '
                           'the loosest part on the Sheet tab']
    assert 'ANGLES \u00b11\u00b0' in block(doc) and 'OF SIZE' not in block(doc)
    assert values(assembly({'mat': 'ASSEMBLY', 'sub': 1}, {'mat': 'CNC MILLED 6061'})) == list(P.TOL_STD['BENT'])       # the word says nothing about its parts (ADR-398)
    assert values(assembly({'mat': 'KNOTS STEEL', 'sub': 1}, {'mat': 'OTS'}, {'mat': 'CNC MILLED 6061'})) == list(P.TOL_STD['BENT'])


def test_fasteners_bought_parts_and_a_harness_set_nothing():
    doc = assembly({'mat': 'CNC MILLED 6061'}, dict(SCREW, qty=8), {'mfr': 'ABC-1'}, {'mat': 'PURCHASED'}, {'desc': 'WIRE HARNESS, MAIN'}, {'desc': 'PCBA, CONTROL'})
    assert values(doc) == list(P.TOL_STD['CAD']) and unsaid(doc) == []


def test_words_in_the_material_say_how_a_part_is_made():
    doc = assembly({'mat': 'CNC MILLED 6061'}, {'mat': 'PA12, MJF'})
    assert values(doc) == [.5, .4, .3] and 'OR \u00b10.3% OF SIZE IF LARGER' in block(doc) and unsaid(doc) == []
    assert values(assembly({'mat': 'FR4'}, {'mat': 'CNC MILLED 6061'})) == list(P.TOL_STD['BENT'])      # what it is of, not how it is made


def test_the_engineers_pick_answers_it_and_is_never_tighter_than_a_part_that_is_known():
    rows = ({'mat': '6061-T6'}, {'mat': 'FDM, PETG'})
    assert values(assembly(*rows, tol_block='large_weldment')) == list(P.TOL_STD['LARGE WELDMENT'])
    picked = assembly(*rows, tol_block='mill_metal')
    assert values(picked) == list(P.TOL_STD['LAYER Z']) and unsaid(picked) == []
    assert values(assembly({'mat': '6061-T6'}, {'mat': 'A36'}, tol_block='mill_metal')) == list(P.TOL_STD['CAD'])


def test_a_part_and_a_drawing_with_its_own_rows_are_left_alone():
    one = assembly({'mat': '6061-T6'})
    assert values(one) == list(P.TOL_STD['CAD']) and unsaid(one) == []
    own = assembly({'mat': '6061-T6'}, {'mat': 'A36'}, tol_tiers=[{'decimals': 1, 'value': .1}])
    assert values(own) == [.1] and unsaid(own) == []


def test_inches_are_the_same_rows_converted():
    assert values(assembly({'mat': '6061-T6'}, {'mat': 'A36'}, units='in')) == pytest.approx([.1, .02, .010])
