"""A press brake punch or die, the tool itself, has its own tolerance block (handbuilt-cad DRAWING-RULES 58d, ADR-391)."""
import pytest

from sheet2d import annotate as A
from sheet2d import draftcheck
from sheet2d import processes as P
from sheet2d import tolblock as T
from sheet2d.commands import execute
from sheet2d.model import DrawingDocument
from test_tolerance_pick import drawing, pick, prints

LINE = {'in': '  GROUND SURFACES ±.0008', 'mm': '  GROUND SURFACES ±0.02'}


@pytest.mark.parametrize('note', ['brake_die', 'press brake die', 'PRESS BRAKE PUNCH, 4140, milled and ground', 'press_brake_punch', 'Press-brake tooling', 'brake_die, CNC milled'])
def test_a_punch_or_die_is_a_machined_part_with_one_more_line(note):
    assert P.is_brake_die(note) and P.kind(note) == 'machined' and not {'punch', 'press_brake'} & set(P.keys(note))
    for units in ('in', 'mm'):
        lines = A.block_text({'units': units, 'process': note}).split('\n')
        assert lines.pop(-3) == LINE[units] and '\n'.join(lines) == A.block_text({'units': units, 'process': 'CNC MILLED'})


@pytest.mark.parametrize('note, kind', [('press_brake', 'bent'), ('LASER CUT, PRESS BRAKE', 'bent'), ('laser cut, bent in press brake die V12', 'bent'),
                                        ('press brake die, WELDED SHEET METAL', 'welded'), ('PUNCHED', 'cut'), ('CNC MILLED', 'machined')])
def test_a_part_made_on_a_press_brake_keeps_its_block(note, kind):
    assert P.kind(note) == kind and not P.is_brake_die(note) and 'GROUND' not in A.block_text({'units': 'in', 'process': note}) and P.die_unsaid(note, '') == []


def test_a_laser_cut_die_has_the_line_too():
    assert P.kind('LASER CUT, PRESS BRAKE DIE') == 'cut' and LINE['in'] in A.block_text({'units': 'in', 'process': 'LASER CUT, PRESS BRAKE DIE'})


def test_what_the_notes_leave_out_is_said_and_never_filled_in():
    assert P.die_unsaid('brake_die', '') == ['its hardness', 'which surfaces are ground', 'its largest load']
    assert P.die_unsaid('brake_die', 'GRIND V FACES. 52 HRC MIN. MAX LOAD 20 TONS/FT.') == [] and P.die_unsaid('brake_die', 'GRIND V FACES. 52 HRC MIN.') == ['its largest load']


@pytest.mark.parametrize('units', ['in', 'mm'])
def test_the_engineer_can_pick_it_from_the_list(units):
    doc = pick(drawing('CNC MILLED', units), 'brake_die')
    assert LINE[units] in prints(doc) and [c[0] for c in T.CHOICES].count('brake_die') == 1


def test_checks_says_what_the_notes_leave_out():
    said = lambda doc: [p[0] for p in draftcheck.problems(DrawingDocument.from_dict(doc), lambda *_a: 'x') if 'press brake tool' in p[0]]
    doc = drawing('PRESS BRAKE DIE')
    assert said(drawing('CNC MILLED')) == [] and len(said(doc)) == 1 and 'its hardness, which surfaces are ground, its largest load' in said(doc)[0]
    doc = execute(doc, 'add_note', {'text': 'HARDEN TO 52 HRC MIN. GRIND V FACES.'})['document']
    assert said(doc)[0].endswith('do not say its largest load: add what you know in a note')
