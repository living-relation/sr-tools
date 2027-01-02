"""No dimension names or describes what it measures (handbuilt-cad DRAWING-RULES 51, ADR-391): the program prints none, and Checks lists one the engineer typed."""
import pytest

from sheet2d import draftcheck
from sheet2d.commands import execute
from sheet2d.model import DrawingDocument


def said(own=None, note=None, ax=None):
    doc = execute(None, 'add_sheet', {'id': 's1'})['document']
    if own:
        doc['sheets'][0]['elements'].append({'id': 'd1', 'type': 'dim', 'measure': 'linear', 'orient': 'h', 'x1': 50.0, 'y1': 50.0, 'x2': 90.0, 'y2': 50.0, 'offset': 10.0, **own})
    if note:
        doc['sheets'][0]['elements'].append({'id': 'n1', 'type': 'text_note', 'x': 60, 'y': 60, 'paras': [{'runs': [{'t': note}]}], **({'ax': ax, 'ay': 40} if ax else {})})
    return [p[0] for p in draftcheck.problems(DrawingDocument.from_dict(doc), lambda *_a: 'x') if 'its size alone' in p[0]]


@pytest.mark.parametrize('own, word', [({'after': 'SLOT'}, 'SLOT'), ({'before': 'Top face'}, 'TOP'), ({'after': 'left'}, 'LEFT'), ({'after': 'CUT-OUT'}, 'CUT-OUT'),
                                       ({'after': 'TYP'}, ''), ({'after': 'REF'}, ''), ({'before': '2X'}, '')])
def test_typed_words_beside_a_size(own, word):
    assert said(own) == (['x: leave %s out, a dimension is its size alone' % word] if word else [])


def test_a_note_with_an_arrow_and_a_size_is_a_dimension_too_but_plain_notes_are_not():
    assert len(said(note='⌀6 HOLE', ax=40)) == 1
    assert said(note='⌀6 HOLE') == [] and said(note='DEBUR THE INSIDE OF THE SLOT', ax=40) == [] and said(note='⌀6 THRU', ax=40) == []
