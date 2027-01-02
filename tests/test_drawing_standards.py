"""ADR-393: the official tolerance blocks and sheet templates are the vault's. This PC keeps a copy; a drawing keeps the ones it was made
with until a Rebuild; a new block needs no SR Tools update."""
import copy
import itertools
import json

import pytest

from sheet2d import blocks as B, processes as P, standards as S
from sheet2d.annotate import in_force, sample_text
from sheet2d.bomplace import lines
from sheet2d.commands import execute, take_new_words
from sheet2d.drawingfile import file_dict
from sheet2d.formats import add_box, clean_template, default_template, resize_box, sheet_format
from sheet2d.layoutcheck import keepouts
from sheet2d.model import DrawingDocument, resolved_title, title_height
from sheet2d.savedwords import older
from sheet2d.tolblock import summary


@pytest.fixture(autouse=True)
def pc(tmp_path, monkeypatch):
    monkeypatch.setenv('SR_DRAWING_FORMATS', str(tmp_path / 'pc'))
    return tmp_path


def block(key='plasma', rev='B', **change):
    return {'kind': 'block', 'key': key, 'rev': rev, 'content': dict(copy.deepcopy(B.built_in().get(key) or dict(B.built_in()['general'], process=[])), key=key, **change)}


def template(rev='B', key='B', **change):
    size, _, more = key.partition(':')
    return {'kind': 'template', 'key': key, 'rev': rev, 'content': dict(default_template(size, bool(more)), **change)}


def drawing(process, units='in', sheets=1):
    doc = None
    for i in range(sheets):
        doc = execute(doc, 'add_sheet', {'size': 'B'})['document']
    doc['properties'].update(units=units, part_type='part')
    return execute(doc, 'set_process', {'text': process})['document']


def prints(doc):
    doc = DrawingDocument.from_dict(doc)
    return resolved_title(doc, doc.sheets[0], 1, len(doc.sheets))['tol']


NOTES = ('', 'CNC MILLED', 'TURNED', 'SAWN', 'LASER CUT', 'CO2 LASER', 'PUNCHED', 'PRESS BRAKE', 'WELDED SHEET METAL', 'LARGE WELDMENT', 'MJF', 'SLA',
         'FDM', '3D PRINTED', 'PCB', 'WATERJET CUT', 'PLASMA CUT', 'ENGRAVED', 'PA12', 'LASER CUT TUBE', 'PRESS BRAKE DIE', 'ANODIZED')


def test_the_built_in_blocks_say_what_the_process_table_says():
    for a, b in itertools.product(NOTES, NOTES):
        note = ', '.join(x for x in (a, b) if x)
        for material, t_mm, axis in itertools.product(('', 'NYLON', 'ABS'), (None, 1, 3.302, 6.35, 10), ('xy', 'z')):
            found = B.auto(note, material, t_mm)
            assert tuple(B.rows(found, False, axis == 'z')) == P.mm_rows(note, material, t_mm, axis), (note, material, t_mm)
            assert ''.join(B.percent_lines(found)) == ('OR \u00b1%g%% OF SIZE IF LARGER' % P.percent([(note, material)]) if P.percent([(note, material)]) else '')
            assert tuple(B.rows(found, True, axis == 'z')) == P.dec_rows(note, material, t_mm, axis), (note, material, t_mm)
    covered = {k for b in B.built_in().values() for k in b['process']}
    assert covered == set(P.PROCESSES) - {'weldment'}       # welded with no kind has none: the engineer says which
    for b in B.built_in().values():
        assert B.clean(json.loads(json.dumps(b))) == b and not [d for d in B.doubts(b, B.built_in().values()) if d[1]]


def test_a_new_rev_prints_on_a_new_drawing_and_an_older_one_keeps_its_own_until_a_rebuild():
    assert S.keep([block(rev='A')])
    old = drawing('PLASMA CUT')
    assert '\u00b1.030' in prints(old) and old['properties']['tol_blocks']['plasma']['rev'] == 'A'
    wider = {'in': [.2, .09, .05], 'mm': [5, 2.3, 1.27]}
    assert S.keep([block(rev='B', **wider)])
    assert '\u00b1.050' in prints(drawing('PLASMA CUT')) and '\u00b1.030' in prints(old)
    edited = execute(old, 'set_title', {'field': 'title', 'value': 'PLATE'})['document']        # an edit is no Rebuild
    assert '\u00b1.030' in prints(edited) and older(edited) and S.newer(edited)[0][3:] == ('A', 'B')
    doc = DrawingDocument.from_dict(edited)
    take_new_words(doc)
    new = doc.to_dict()
    assert '\u00b1.050' in prints(new) and not older(new)
    assert S.taken(edited, new) == ['The tolerance block Plasma cut, any thickness is Rev B now.']


def test_the_file_keeps_the_template_and_block_on_a_pc_that_has_neither(pc, monkeypatch):
    tall = resize_box(default_template('B'), 'logo', 178.0, 20.0)
    S.keep([block(rev='C', **{'in': [.2, .09, .05]}), template(rev='D', boxes=tall['boxes'])])
    doc = drawing('PLASMA CUT', sheets=2)
    assert doc['formats']['B']['rev'] == 'D' and 'B:continuation' not in doc['formats']
    path = pc / 'x.srdrawing.json'
    path.write_text(json.dumps(file_dict(doc)), encoding='utf-8')
    monkeypatch.setenv('SR_DRAWING_FORMATS', str(pc / 'another'))
    back = json.loads(path.read_text(encoding='utf-8'))['document']
    assert '\u00b1.050' in prints(back)
    assert next(b for b in sheet_format(DrawingDocument.from_dict(back), 'B')['boxes'] if b['id'] == 'logo')['h'] == 20.0


def test_the_sheet_follows_the_templates_own_sizes():
    """A parts list stands on the title block the template has, wherever its top and left end are."""
    plain = DrawingDocument.from_dict(drawing('CNC MILLED', sheets=2))
    was, base, strip = title_height(plain, plain.sheets[0]), lines(plain, plain.sheets[0])['base'][0], title_height(plain, plain.sheets[1])
    taller = add_box(default_template('B'), 'static', 'CAGE CODE', x=243.8, y=62.0, w=178.0, h=9.0, text='1ABC2')
    S.keep([template(boxes=taller['boxes'])])
    doc = DrawingDocument.from_dict(drawing('CNC MILLED', sheets=2))
    assert was == 52.0 and title_height(doc, doc.sheets[0]) == 61.0
    assert title_height(doc, doc.sheets[1]) == strip
    assert lines(doc, doc.sheets[0])['base'][0] == base + 9.0
    assert dict(keepouts(doc, doc.sheets[0], 0, 431.8, 279.4))['the title block'][3] == 71.0


def test_a_block_sr_tools_never_heard_of():
    """A new way of making parts is a new file in the vault: in the list, and by the words it gives."""
    S.keep([block('wire_edm', name='Wire EDM', words=['wire edm', 'edm'], group='Machined', **{'in': [.1, .005, .0005], 'mm': [.5, .13, .013]}, rev='A')])
    doc = drawing('WIRE EDM')
    assert '.XXX  \u00b1.0005' in prints(doc)
    assert [b['key'] for b in in_force({'process': 'WIRE EDM, CNC MILLED'})] == ['wire_edm', 'mill_metal']      # the loosest of both
    assert ['wire_edm', 'Machined', 'Wire EDM'] in [c[:3] for c in summary(DrawingDocument.from_dict(doc))['choices']]
    assert '\u00b1.0005' in prints(execute(drawing('CNC MILLED'), 'set_tolerance_block', {'block': 'wire_edm'})['document'])


def test_a_parts_block_is_kept_with_the_assembly_and_its_percent_is_the_owners():
    assert S.keep([block('mjf', rev='A', percent=0.8, mm=[3, 2, 1])])
    doc = execute(None, 'add_sheet', {'size': 'B'})['document']
    doc['bom'] = [{'key': 'k%d' % i, 'item': i, 'qty': 1, 'pn': 'P-%d' % i, 'desc': 'PLATE', 'mat': mat} for i, mat in enumerate(('CNC MILLED', 'MJF'), 1)]
    doc = execute(doc, 'set_title', {'field': 'units', 'value': 'mm'})['document']
    assert doc['properties']['tol_blocks']['mjf']['rev'] == 'A'
    assert '\u00b11' in prints(doc) and 'OR \u00b10.8% OF SIZE IF LARGER' in prints(doc)
    assert S.keep([block('mjf', rev='B')]) and '0.8%' in prints(doc)          # until a Rebuild


def test_a_retired_block_leaves_the_list_and_old_drawings_keep_it():
    S.keep([block(rev='A')])
    old = drawing('PLASMA CUT')
    S.keep([dict(block(rev='B'), retired=True)])
    assert '\u00b1.030' in prints(old)
    assert '\u00b1.005' in prints(drawing('PLASMA CUT'))        # the general one
    assert 'plasma' not in [c[0] for c in summary(DrawingDocument.from_dict(drawing('CNC MILLED')))['choices']]


def test_a_damaged_copy_or_a_bad_item_changes_nothing(pc):
    S.keep([block(rev='A', **{'in': [.2, .09, .05]})])
    assert S.keep([dict(block(rev='B'), content={'name': ''}), {'kind': 'x'}, None])
    assert S.blocks()['plasma']['rev'] == 'A'                   # the copy it had stays
    (pc / 'pc' / 'standards.json').write_text('not json')
    assert S.have_all() == {} and '\u00b1.030' in prints(drawing('PLASMA CUT'))
    assert not S.keep(None)


@pytest.mark.parametrize('change, words', [
    ({'name': ' '}, 'Name'), ({'in': [.1, '', .01]}, 'Values in inches'), ({'mm': [1, 2]}, 'Values in millimeters'),
    ({'in': [.1, -1, .01]}, 'over 0'), ({'angle': 200}, '180'), ({'lines': {'in': ['A'], 'mm': []}}, 'millimeters'),
    ({'in_height': [.1, .1, .1]}, 'Height in millimeters')])
def test_what_an_owner_types_is_checked_in_plain_words(change, words):
    with pytest.raises(ValueError, match=words):
        B.clean(dict(B.built_in()['plasma'], **change))


def test_two_blocks_never_claim_the_same_drawing():
    have = list(B.built_in().values())
    twin = dict(B.built_in()['plasma'], key='plasma2', name='Plasma, again')
    assert any(stop and 'Plasma cut' in text for text, stop in B.doubts(twin, have))
    words = dict(twin, process=[], words=['EDM'])
    assert not [d for d in B.doubts(words, have) if d[1]]
    assert any(stop for _t, stop in B.doubts(words, have + [dict(words, key='edm3', name='EDM')]))
    assert any(stop and 'box' in text for text, stop in B.doubts(dict(words, lines={'in': ['WORD ' * 90], 'mm': ['WORD ' * 90]}), have))
    assert any('meant to differ' in text for text, _stop in B.doubts(dict(words, mm=[2, 1.5, .5]), have))


def test_a_template_never_brings_its_own_logo():
    """ADR-204: the Spark logo stays locked."""
    assert clean_template(dict(default_template('B'), logo={'data': '<svg/>'}))['logo'] is None
    with pytest.raises(ValueError):
        clean_template(dict(default_template('B'), size='Z'))
    assert 'GROUND SURFACES' in sample_text(B.built_in()['brake_die'], 'in') and 'ENGRAVED' in sample_text(B.built_in()['engraved'], 'mm')


# ---- the owner's screen in the editor ----
@pytest.fixture
def editor():
    from drawing_editor.session import Session
    from standards_vault import StandardsVault
    ses = Session(drawing('PLASMA CUT'))
    ses.vault_client = StandardsVault()
    return ses


def step(ses, what, key='plasma', kind='block', **a):
    if what in ('approve', 'send_back'):        # the page sends the submission it shows
        a.setdefault('version', ses.command('standards_open', {'kind': kind, 'key': key})['version'])
    return ses.command('standards_step', dict(a, step=what, kind=kind, key=key))['open']


def test_an_owner_changes_a_block_and_a_drawing_takes_it_once_it_is_approved(editor):
    before = copy.deepcopy(editor.doc)
    got = step(editor, 'start')
    assert got['state'] == 'editing' and got['mine'] and got['next'] == 'A'
    typed = dict(got['typed'], **{'in': ['.1', '.09', '.05']})
    looks = editor.command('standards_look', {'kind': 'block', 'key': 'plasma', 'content': typed})
    assert ['.XXX in', '\u00b10.03', '\u00b10.05'] in looks['changes'] and '\u00b1.050' in looks['pictures'][0][1]
    step(editor, 'save', content=typed)
    assert '\u00b1.030' in prints(drawing('PLASMA CUT'))                    # not in use before the approval
    with pytest.raises(ValueError, match='what changed and why'):
        step(editor, 'submit', content=typed)
    assert step(editor, 'submit', content=typed, note='The shop holds .050')['may_approve']
    assert step(editor, 'approve')['rev'] == 'A'
    assert '\u00b1.050' in prints(drawing('PLASMA CUT'))
    assert editor.doc == before and not editor.undo_stack                   # the open drawing is never touched
    rows = editor.command('standards_history', {'kind': 'block', 'key': 'plasma'})['rows']
    assert [(r['rev'], r['by'], r['approved_by'], r['note']) for r in rows] == [('A', 'dan', 'dan', 'The shop holds .050')]
    step(editor, 'start')
    with pytest.raises(ValueError, match='Nothing is changed'):
        step(editor, 'submit', content=typed, note='again')


def test_nobody_approves_a_submission_they_did_not_see(editor):
    typed = step(editor, 'start')['typed']
    seen = step(editor, 'submit', content=dict(typed, angle=2), note='one')['version']
    step(editor, 'send_back', reason='Not 2')
    step(editor, 'submit', content=dict(typed, angle=3), note='two')
    with pytest.raises(ValueError, match='since you opened it'):
        step(editor, 'approve', version=seen)
    assert step(editor, 'approve')['rev'] == 'A'


def test_who_may_do_what_is_sparkcads_word(editor):
    step(editor, 'start')
    editor.vault_client.me = 'rob'
    seen = editor.command('standards_open', {'kind': 'block', 'key': 'plasma'})
    assert seen['state'] == 'editing' and not seen['mine'] and not seen['may_approve']
    with pytest.raises(ValueError, match='dan is changing it'):
        step(editor, 'start')
    editor.vault_client.me = 'ann'              # an engineer, no owner
    listed = editor.command('standards_list', {})
    assert not listed['owner'] and len(listed['rows']) == len(B.built_in()) + 18
    with pytest.raises(ValueError, match='app owner'):
        step(editor, 'start', 'saw')


def test_a_new_block_and_a_retired_one(editor):
    got = step(editor, 'new', 'mill_metal', name='Wire EDM')
    assert got['key'] == 'wire_edm' and got['typed']['process'] == [] and got['typed']['in'] == B.built_in()['mill_metal']['in']
    step(editor, 'submit', 'wire_edm', content=dict(got['typed'], words=['WIRE EDM']), note='New machine')
    step(editor, 'approve', 'wire_edm')
    assert [b['key'] for b in in_force({'process': 'WIRE EDM'})] == ['wire_edm']
    assert step(editor, 'new', 'mill_metal', name='Wire EDM')['key'] == 'wire_edm_2'
    assert editor.command('standards_step', {'step': 'drop', 'kind': 'block', 'key': 'wire_edm_2'})['open'] is None
    gone = dict(step(editor, 'start', 'wire_edm')['typed'], retired=True)
    step(editor, 'submit', 'wire_edm', content=gone, note='Machine sold')
    assert step(editor, 'approve', 'wire_edm')['retired'] and [b['key'] for b in in_force({'process': 'WIRE EDM'})] == ['general']


def test_a_template_with_a_box_missing_or_over_another_is_not_submitted(editor):
    typed = step(editor, 'start', 'B', 'template')['typed']
    for boxes, words in (([b for b in typed['boxes'] if b['id'] != 'rev'], 'Rev box is missing'),
                         ([dict(b, x=b['x'] - 30) if b['id'] == 'rev' else b for b in typed['boxes']], 'lies over'),
                         ([dict(b, x=b['x'] + 30) if b['id'] == 'material' else b for b in typed['boxes']], 'over the border')):
        with pytest.raises(ValueError, match=words):
            step(editor, 'submit', 'B', 'template', content=dict(typed, boxes=boxes), note='x')
    step(editor, 'submit', 'B', 'template', content=typed, note='Rev A, as it is')       # a built-in one may become Rev A unchanged
    assert step(editor, 'approve', 'B', 'template')['rev'] == 'A' and drawing('SAWN')['formats']['B']['rev'] == 'A'


def test_a_server_without_it_says_so(editor, monkeypatch):
    monkeypatch.setattr(editor.vault_client, 'drawing_standards', lambda: None)
    with pytest.raises(ValueError, match='does not keep'):
        editor.command('standards_list', {})


@pytest.fixture
def tool():
    import importlib.util
    import os
    path = os.path.join(os.path.dirname(__file__), '..', 'tools', 'standards', 'load_rev_a.py')
    spec = importlib.util.spec_from_file_location('load_rev_a', path)
    tool = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(tool)
    return tool


def test_rev_a_is_loaded_once_and_changes_no_drawing(editor, tool):
    vault, before = editor.vault_client, {note: prints(drawing(note)) for note in NOTES}
    editor.command('standards_step', {'step': 'start', 'kind': 'block', 'key': 'saw'})
    everything = len(B.built_in()) + 18
    assert tool.load(vault, say=lambda _t: None) == everything - 1 and not vault.drawing_standards()['items']
    assert tool.load(vault, True, say=lambda _t: None) == everything - 1
    assert tool.load(vault, True, say=lambda _t: None) == 0                 # a second run finds nothing to do
    editor.command('standards_list', {})
    assert S.blocks()['plasma']['rev'] == 'A' and {note: prints(drawing(note)) for note in NOTES} == before


def test_newer_built_in_values_follow_until_a_person_makes_a_rev(editor, tool, monkeypatch):
    """Until the cutoff handbuilt-cad owns the values (Daniel 2027-01-02, ADR-393)."""
    vault, said = editor.vault_client, []
    tool.load(vault, True, say=lambda _t: None)
    step(editor, 'start', 'saw')
    step(editor, 'submit', 'saw', content=dict(B.built_in()['saw'], angle=2), note='Our saw')
    step(editor, 'approve', 'saw')
    newer = {k: dict(b, angle=3) if k in ('saw', 'plasma') else b for k, b in B.built_in().items() if k != 'punch_thin'}
    monkeypatch.setattr(B, 'built_in', lambda: newer)
    assert tool.load(vault, True, say=said.append) == 2
    assert said == ['left alone, a person made its newest rev: block saw', 'loaded block plasma, after Rev A', 'loaded block punch_thin, after Rev A']
    now = {r['key']: r for r in vault.drawing_standards()['items']}
    assert (now['plasma']['rev'], now['plasma']['content']['angle'], now['punch_thin']['content']['retired'], now['saw']['content']['angle']) == ('B', 3, True, 2)
    assert tool.load(vault, True, say=lambda _t: None) == 0
