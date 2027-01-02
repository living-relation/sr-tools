"""ADR-389: the engineer picks a finish on the Sheet tab and fills in its details; it prints as one numbered note, FINISH: ..."""
import os
import re

import pytest

from sheet2d import drawingdiff
from sheet2d import finishnote as F
from sheet2d.commands import execute
from sheet2d.model import DrawingDocument, sheet_notes

STANDARD = re.compile(r'MIL-(?:STD|DTL|PRF|A|C)-\d+|TT-C-\d+|AMS(?:-[A-Z]+)*-(?:[A-Z]-)?\d+|AMS \d+|ASTM [A-Z]\d+')


def drawing(*notes):
    doc = execute(None, 'add_sheet', {'id': 's1'})['document']
    for text in notes:
        doc = execute(doc, 'add_note', {'text': text, 'sheet': 's1'})['document']
    return doc


def put(doc, **args):
    return execute(doc, 'set_finish', args)['document']


def of(doc):
    return DrawingDocument.from_dict(doc)


def full(row):
    """Every detail of a finish given: its first choice, else words of the engineer's own."""
    return {f['name']: f['choices'][0][0] if f['choices'] else 'as typed 7' for f in row[4]}


def test_every_standard_named_has_what_was_read_and_none_carries_a_revision_letter():
    named = set()
    for _key, _group, _label, pieces, fields in F.FINISHES:
        for text in pieces + [c[0] for f in fields for c in f['choices']]:
            found = STANDARD.findall(text)
            named.update(found)
            assert not re.search(r'(MIL-[A-Z]+-\d+|AMS \d+)[A-Z]', text), text
            assert text in found or len(re.findall(r'\bPER\b', text)) == len(found) + text.count('PER {spec}'), text
    assert named == set(F.SOURCES)
    assert not [text for text in (str(row) for row in F.FINISHES) if 'ALODINE' in text]      # a brand name: in the list only


@pytest.mark.parametrize('row', F.FINISHES, ids=lambda r: r[0])
def test_a_finish_asks_for_what_it_must_have_and_prints_every_detail_given(row):
    key, _group, _label, pieces, fields = row
    assert {f['name'] for f in fields} == set(re.findall(r'\{(\w+)\}', ''.join(pieces)))
    empty = F.words(key)
    assert empty['missing'] == [f['label'] for f in fields if f['must']]
    assert all('[%s]' % label.upper() in empty['text'] for label in empty['missing'])
    said, values = F.words(key, full(row)), full(row)
    assert said['missing'] == [] and '[' not in said['text'] and said['text'] == said['text'].upper().strip()
    assert said['text'].startswith('FINISH: ') and all(v.upper() in said['text'] for v in values.values())
    must = {f['name']: values[f['name']] for f in fields if f['must']}
    assert not re.search(r', ,|,$|\{|  ', F.words(key, must)['text'])


@pytest.mark.parametrize('key, values, text', [
    ('powder', {'color': 'BLACK', 'gloss': 'SEMIGLOSS'}, 'FINISH: POWDER COAT, COLOR BLACK, SEMIGLOSS'),
    ('powder_mil', {'type': 'TYPE III', 'class': 'CLASS 3', 'color': 'BLACK NO. 37038 PER AMS-STD-595', 'prep': 'ABRASIVE BLAST'},
     'FINISH: ABRASIVE BLAST, THEN POWDER COAT PER MIL-PRF-24712, TYPE III, CLASS 3, COLOR BLACK NO. 37038 PER AMS-STD-595'),
    ('anodize_color', {'color': 'blue', 'mask': 'threaded holes'},
     'FINISH: ANODIZE PER MIL-PRF-8625, TYPE II, CLASS 2, COLOR BLUE, KEEP THREADED HOLES FREE OF FINISH'),
    ('chem_clear', {'type': 'TYPE II', 'class': 'CLASS 3'}, 'FINISH: CHEMICAL CONVERSION COAT PER MIL-DTL-5541, TYPE II, CLASS 3, COLORLESS'),
    ('black_oxide', {'class': 'CLASS 1'}, 'FINISH: BLACK OXIDE PER MIL-DTL-13924, CLASS 1'),
    ('other', {'words': 'tumble to a matte finish'}, 'FINISH: TUMBLE TO A MATTE FINISH')])
def test_the_words(key, values, text):
    assert F.words(key, values) == {'text': text, 'missing': []}
    doc = put(drawing(), key=key, values=values)
    assert [n['text'] for n in sheet_notes(of(doc), 's1')] == [text]
    got = F.summary(of(doc))
    assert (got['text'], got['key'], got['own']) == (text, key, False) and set(got['values']) == set(values)


def test_nothing_is_picked_by_itself_and_a_note_with_a_hole_in_it_is_refused():
    assert F.summary(of(drawing()))['text'] == '' and F.summary(of(drawing()))['key'] == ''
    with pytest.raises(ValueError, match='Color'):
        put(drawing(), key='powder')
    with pytest.raises(ValueError, match='Dye color'):
        put(drawing(), text='FINISH: ANODIZE, COLOR [Dye color]')
    with pytest.raises(ValueError, match='no finish'):
        F.words('gold_leaf')


def test_one_note_is_replaced_typed_over_and_taken_off():
    doc = put(drawing('FIRST', 'finish: black anodize', 'LAST'), key='anodize')
    assert [n['text'] for n in doc['notes']] == ['FIRST', 'FINISH: ANODIZE PER MIL-PRF-8625, TYPE II, CLASS 1', 'LAST']
    doc = put(doc, text='Anodize per Customer Spec 12, Type II', key='anodize')
    assert doc['notes'][1]['text'] == 'FINISH: Anodize per Customer Spec 12, Type II'        # typed words stay as typed (ADR-180)
    assert F.summary(of(doc))['key'] == ''              # these are no longer the words of the pick
    doc = put(doc, text='')
    assert [n['text'] for n in doc['notes']] == ['FIRST', 'LAST']
    assert put(doc, text='FINISH:')['notes'] == doc['notes']


def test_a_note_about_finishing_is_not_the_finish_note_and_a_text_note_is_changed_where_it_stands():
    assert F.summary(of(drawing('FINISH MACHINE AFTER WELDING')))['text'] == ''
    doc = execute(drawing(), 'place_text_note', {'sheet': 's1', 'x': 50, 'y': 50, 'text': 'FINISH: PAINT RED'})['document']
    got = F.summary(of(doc))
    assert got['own'] and got['text'] == 'FINISH: PAINT RED'
    with pytest.raises(ValueError, match='text note'):
        put(doc, key='anodize')


def test_the_note_prints_on_the_sheet_with_the_general_notes():
    doc = put(drawing(), key='electropolish')
    assert [el['type'] for el in doc['sheets'][0]['elements']] == ['notes']
    doc = execute(execute(drawing('GENERAL'), 'add_sheet', {'id': 's2'})['document'], 'add_note', {'text': 'OWN', 'sheet': 's2'})['document']
    doc = put(doc, key='electropolish')
    assert [n['text'] for n in sheet_notes(of(doc), 's1')] == ['GENERAL', 'FINISH: ELECTROPOLISH PER ASTM B912']


def test_another_finish_takes_a_full_letter_without_a_question():
    then, now = put(drawing(), key='anodize'), put(drawing(), key='hard')
    for a, b in ((then, now), (drawing(), now), (then, drawing())):
        assert drawingdiff.compare(of(a), of(b)) == {'reasons': ['finish'], 'words': []}
    assert drawingdiff.compare(of(then), of(then)) == {'reasons': [], 'words': []}


def test_the_editor_runs_it_in_one_undo_step_and_offers_it_on_the_sheet_tab():
    from drawing_editor.session import Session
    ses = Session(drawing())
    said = ses.command('finish_words', {'key': 'powder', 'values': {}})
    assert said['missing'] == ['Color'] and not ses.dirty and ses.scene()['finish']['text'] == ''
    ses.command('set_finish', {'key': 'powder', 'values': {'color': 'RAL 5015'}})
    assert ses.scene()['finish']['text'] == 'FINISH: POWDER COAT, COLOR RAL 5015'
    ses.command('undo', {})
    assert ses.scene()['finish']['text'] == ''
    static = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), 'SRDrawing', 'drawing_editor', 'static')
    html, js = (open(os.path.join(static, n), encoding='utf-8').read() for n in ('index.html', 'editor.js'))
    sheet_tab = html.split('data-pane="sheet"')[1].split('</section>')[0]
    assert all('id="fin-%s"' % n in sheet_tab for n in ('pick', 'fields', 'text', 'use', 'back', 'off'))
    assert "run('set_finish'" in js and "post('finish_words'" in js
