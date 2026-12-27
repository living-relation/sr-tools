"""ADR-368 (Daniel 2026-12-26: "in the past typically no one really used that properly. I'm looking to enforce using that
properly in the future ... if you're not sure just ask"): a made part's material counts once an engineer confirmed it in SR
Tools. Fusion cannot say who set a material, so SR Tools keeps its own record on the part and asks whenever the part has no
record or another material than the recorded one. Many parts are confirmed in one window; the Save to vault window shows the
material at every save, and a change there goes into the Fusion model first."""
import os
import re

import pytest

import drawing_job
import lifecycle_fusion as lf
from srdp_lifecycle import bom_list, flow, materials, part_numbers, preflight, sr_fasteners
from test_confirm_before_save import Named, NamedFusion, _press, _saved, _window, part      # noqa: F401 (part is a fixture)
from test_missing_material import _Design, _part, fusion       # noqa: F401 (fusion is a fixture)
from test_rename_in_fusion import _open, _pick, _valid, dialog      # noqa: F401 (dialog is a fixture)

STATIC = os.path.join(os.path.dirname(__file__), '..', 'SRDrawing', 'drawing_editor', 'static')


def _rec(**kw):
    return dict(dict(id='b', name='PRT-0001 BRACKET', part_number='PRT-0001', description='BRACKET', material='Aluminum 6061',
                     material_soft=False, material_count=1, material_confirmed=False, is_root=False, has_children=False), **kw)


# ---- the rule ---------------------------------------------------------------------------------------------------------

def test_a_material_nobody_confirmed_does_not_count():
    """Fusion gives every new body and every imported STEP its default of that day, so a name in the file proves nothing."""
    new, yes, old_read = _rec(), _rec(id='y', material_confirmed=True), _rec(id='o')
    del old_read['material_confirmed'], old_read['material_count']        # a read from before this rule says nothing: as before
    assert [r['id'] for r in materials.missing([new, yes, old_read])] == ['b']
    assert materials.lacks(new) == 'nobody confirmed its material Aluminum 6061 yet' and materials.has(new) == 'Aluminum 6061'
    assert part_numbers.bom_cells(new)['mat'] == 'Aluminum 6061', 'the drawing prints the model\'s material (ADR-367); the save waits'
    assert flow.vault_blockers({'records': [new]}) == ['PRT-0001 BRACKET: nobody confirmed its material Aluminum 6061 yet']
    assert flow.vault_blockers({'records': [dict(new, is_linked=True)]})[0].endswith('; open its own design and click SR Drawing')
    assert [p['problem'] for p in preflight.check([new])] == ['nobody confirmed its material Aluminum 6061 yet']
    said, = [p['problem'] for p in preflight.check([dict(new, is_linked=True)])]          # Checks says where, as the save does (work Fusion)
    assert said == 'nobody confirmed its material Aluminum 6061 yet; open its own design and click SR Drawing'
    assert flow.fix_note({'records': [dict(new, is_root=True)]}).startswith('Confirm the material in Save to vault, or click SR Drawing')
    assert flow.fix_note({'records': [new]}) == 'Click SR Drawing in Fusion again and confirm the material in the window that opens'


def test_hardware_and_assemblies_are_never_asked_for_a_material():
    bought = _rec(id='s', name='SHCS_M4x12', part_number='91290A140')
    assembly = _rec(id='a', name='ASY-0001 FRAME', part_number='ASY-0001', has_children=True)
    assert materials.missing([bought, assembly]) == []


def test_several_materials_in_one_part_stop_the_save():
    two = _rec(material='Nylon 6 / Brass', material_count=2, material_confirmed=False)
    assert materials.missing([two]) == [two] and materials.has(two) == ''
    line, = flow.vault_blockers({'records': [two]})
    assert line == 'PRT-0001 BRACKET: its solids have 2 materials (Nylon 6 / Brass); one part has one material'
    assert line in bom_list.checks([two])


# ---- a question, never a stop: the description names another material -----------------------------------------------------

@pytest.mark.parametrize('description, material, named', [
    ('PLATE, SIDE, STEEL', 'Aluminum 6061', 'steel'),
    ('SPACER, STEEL FRAME', 'Aluminum 6061', 'steel'),          # may be right: only the engineer can say
    ('COVER, ALUMINUM', 'Steel, Mild', 'aluminum'),
    ('SHIM, STAINLESS STEEL', 'Steel', 'stainless steel'),
    ('GUARD, POLYCARBONATE', 'Acrylic, Clear', 'polycarbonate')])
def test_a_description_that_names_another_material_asks_and_never_stops(description, material, named):
    rec = _rec(description=description, material=material, material_confirmed=True)
    asked = materials.says_another(rec)
    assert asked == 'the description says %s, the material in Fusion is %s: check which is right' % (named, material)
    assert flow.vault_blockers({'records': [rec]}) == []
    assert [(p['problem'], p['level']) for p in preflight.check([rec])] == [(asked, preflight.WARN)]


@pytest.mark.parametrize('description, material', [
    ('PLATE, SIDE, STEEL', 'Steel, Mild'), ('SHIM, STAINLESS STEEL', 'Stainless Steel AISI 304'), ('BRACKET, MOTOR', 'Aluminum 6061'),
    ('PLATE 304', 'Aluminum 6061'),             # a bare number may be a size or a job number
    ('COVER, 6061', 'Aluminum 6061'), ('BLOCK, DELRIN', 'Acetal Resin, Black')])
def test_a_description_that_fits_or_names_no_material_asks_nothing(description, material):
    assert materials.says_another(_rec(description=description, material=material, material_confirmed=True)) == ''


def test_the_file_name_is_not_read_for_a_material():
    """PRT-1018 is a number, not a steel (the lesson of ADR-347)."""
    assert materials.says_another(_rec(name='PRT-1018 STEEL BRACKET', description='BRACKET', material_confirmed=True)) == ''


# ---- an SR Fastener is what its number says ---------------------------------------------------------------------------

def _screw(material, finish='18-8 Stainless Steel'):
    return dict(id='s', name='SSH-M6-1 x 16 18-8 SS', part_number='SSH-M6-1 x 16 18-8 SS', fastener_pn='SSH-M6-1 x 16 18-8 SS',
                description='Socket Head Screw, M6 x 1 mm, 18-8 Stainless Steel', finish=finish, material=material, material_soft=False,
                is_root=False, has_children=False)


def test_an_sr_fastener_with_a_changed_material_stops_the_save():
    plate, screw = _rec(material_confirmed=True), _screw('Aluminum 6061')
    line = 'SSH-M6-1 x 16 18-8 SS: its material in Fusion is Aluminum 6061, but SSH-M6-1 x 16 18-8 SS is 18-8 Stainless Steel. ' \
           'Delete it and place it again with SR Fastener'
    assert sr_fasteners.remade([plate, screw]) == [line]
    assert line in flow.vault_blockers({'records': [plate, screw]}) and line in bom_list.checks([plate, screw])
    assert any(p['id'] == 's' and p['level'] == preflight.BLOCK for p in preflight.check([plate, screw]))


@pytest.mark.parametrize('material, finish', [
    ('Stainless Steel', '18-8 Stainless Steel'),                # the name SR Fastener gives it
    ('Stainless Steel AISI 304', '18-8 Stainless Steel'),       # Fusion's library material it is copied from
    ('Steel', 'Grade 8 Steel'),                                 # this PC's library lacks the grade: plain steel is still steel
    ('Steel AISI 4142 400 QT', 'Alloy Steel Black Oxide'),
    ('Aluminum 6061', '')])                                     # placed by an older SR Fastener that kept no finish: not judged
def test_an_sr_fastener_with_its_own_material_passes(material, finish):
    assert sr_fasteners.remade_line(_screw(material, finish)) == ''


# ---- what Fusion is read for and what is written -----------------------------------------------------------------------

def _read(design):
    return {r['id']: (r['material'], r['material_count'], r['material_confirmed']) for r in lf.component_records(design) if r['id'] != 'r'}


def test_fusion_is_read_for_the_record_and_a_confirmed_material_goes_on_every_solid(fusion):
    alu, two = _part('a', 'Aluminum 6061', 'Aluminum 6061'), _part('t', 'Nylon 6', 'Brass')
    design = _Design(inside=[alu, two])
    assert _read(design) == {'a': ('Aluminum 6061', 1, False), 't': ('Nylon 6 / Brass', 2, False)}, 'a name in the file is no record'
    assert lf.write_material(design, 'a', 'Aluminum 6061') == [] and _read(design)['a'] == ('Aluminum 6061', 1, True)
    assert lf.write_material(design, 't', 'Brass') == [] and _read(design)['t'] == ('Brass', 1, True)
    for body in alu.bRepBodies:         # changed in Fusion's own window afterwards: the record no longer fits, so it is asked again
        body.material = type(body.material)('Steel, Mild')
    assert _read(design)['a'] == ('Steel, Mild', 1, False)
    assert 'no material called Gone' in lf.write_material(design, 'a', 'Gone')[0][1]


# ---- the window in Fusion: every part in one list, the file's material offered ---------------------------------------------

def test_many_parts_are_confirmed_in_one_window_with_the_files_material_shown(dialog):
    recs = [_rec(id='r', name='ASY-0001 FRAME', part_number='ASY-0001', is_root=True, has_children=True),
            _rec(id='a'), _rec(id='b', name='PRT-0002 LEG', part_number='PRT-0002', description='LEG', material='Brass'),
            _rec(id='c', name='PRT-0003 FOOT', part_number='PRT-0003', description='FOOT', material='Steel', material_soft=True),
            _rec(id='d', name='PRT-0004 CAP', part_number='PRT-0004', description='CAP', material_confirmed=True)]
    rows = materials.ask_rows(recs, [])
    assert [(r['id'], r['material_has']) for r in rows] == [('a', 'Aluminum 6061'), ('b', 'Brass'), ('c', '')], 'a confirmed one is not asked again'
    window, answers = _open(dialog, rows)
    chosen = [window.commandInputs['m%d' % n].selectedItem.name for n in range(3)]
    assert sorted(chosen) == sorted(['Aluminum 6061', 'Brass', dialog.PICK]) and not _valid(window), 'Fusion\'s default is never offered as a yes'
    brass = window.commandInputs['m%d' % chosen.index('Brass')]
    assert [i.name for i in brass.listItems][:3] == [dialog.PICK, 'Brass', 'Aluminum 6061'], 'a material the short list lacks is still offered'
    said = window.commandInputs['state'].formattedText          # both from the start: what is missing, and what the shown ones are (work Fusion)
    assert 'choose the material' in said and 'nobody confirmed it yet' in said
    _pick(window, 'm%d' % chosen.index(dialog.PICK), 'Nylon 6')
    assert 'nobody confirmed it yet' in window.commandInputs['state'].formattedText


def test_the_window_in_fusion_asks_when_a_description_names_another_material(dialog):
    rows = materials.ask_rows([_rec(description='COVER, NYLON', name='PRT-0001 COVER, NYLON')], [])
    window, answers = _open(dialog, rows)
    said = window.commandInputs['state'].formattedText
    assert 'PRT-0001 says nylon and gets Aluminum 6061. Check which is right.' in said and _valid(window), 'a question, never a stop'
    _pick(window, 'm0', 'Nylon 6')
    assert 'says nylon' not in window.commandInputs['state'].formattedText and _valid(window)


def test_the_question_is_still_asked_when_the_new_description_drops_the_material_word(dialog):
    """Seen in work Fusion, 2026-12-26: "PLATE, SIDE, STEEL" is offered as "PLATE, SIDE" (ADR-169 leaves material words out), so
    the question has to come from what the file calls itself now."""
    from srdp_lifecycle import naming
    rec = _rec(name='PLATE, SIDE, STEEL', description='PLATE, SIDE, STEEL', part_number='PRT-0001')
    renames = naming.proposals([rec])
    assert [r['description'] for r in renames] == ['PLATE, SIDE'], 'the offered description leaves the metal out'
    window, answers = _open(dialog, materials.ask_rows([rec], renames))
    assert 'PRT-0001 says steel and gets Aluminum 6061. Check which is right.' in window.commandInputs['state'].formattedText
    _pick(window, 'm0', 'Steel, Mild')
    assert 'says steel' not in window.commandInputs['state'].formattedText


# ---- the Save to vault window ---------------------------------------------------------------------------------------------

class Metal(Named):
    """A part whose model has a material, a record of who confirmed it, and takes a new one."""

    def records(self):
        m = self.model
        return [dict(Named.records(self)[0], material=m['material'], material_soft=False, material_count=m.get('count', 1),
                     material_confirmed=m.get('confirmed', False))]

    def material_names(self):
        return {'short': ['Aluminum 6061', 'Steel, Mild', 'Nylon 6'], 'all': []}

    def write_material(self, cid, name):
        assert cid == 'r'
        if name not in self.material_names()['short']:
            return [('PRT-0001 PLATE', 'Fusion has no material called %s' % name)]
        self.model.update(material=name, count=1, confirmed=True)
        self.model.setdefault('wrote', []).append(name)
        return []

    def rename_file(self, new):
        self.model.setdefault('renamed', []).append(new['name'])
        return Named.rename_file(self, new)


class MetalFusion(NamedFusion):
    """Fusion with such a part. A Rebuild asks for the material in Fusion's own window; here the engineer says Not now."""

    def __call__(self, what, body, timeout=None):
        if what != 'rebuild' or self.gone:
            return NamedFusion.__call__(self, what, body, timeout)
        self.asked.append((what, body))
        self.reads += 1
        work, side = str(self.tmp / ('metal%d' % self.reads)), Metal(self.tmp, self.model)
        try:
            state = drawing_job.fresh_state(body.get('words'))
            while state['phase'] != 'done':
                assert state['phase'] != 'approve' or not body.get('words'), 'a save never opens a window in Fusion'
                state = drawing_job.answered(state, None) if state['phase'] == 'approve' else drawing_job.step(state, work, side)
        except drawing_job.Refused as e:
            self.stands[body['id']] = {'state': 'failed', 'text': str(e)}
            return {'started': True}
        self.stamp = 'metal%d' % self.reads
        drawing_job.keep_stamp(work, self.stamp, False)
        self.stands[body['id']] = {'state': 'done', 'text': '', 'folder': work}
        return {'started': True}


@pytest.fixture
def metal(part):
    """The editor with a part whose model says Aluminum 6061, which nobody confirmed."""
    ses, named, vault = part
    fusion = MetalFusion(named.tmp)
    fusion.model = named.model
    ses.rebuild.ask = fusion
    fusion.model.update(material='Aluminum 6061', confirmed=False)
    fusion.stamp = 's2'
    assert 'problem' not in ses.command('rebuild')
    fusion.reads = 0
    return ses, fusion, vault


def test_the_save_window_shows_the_material_and_says_nobody_confirmed_it(metal):
    ses, fusion, vault = metal
    assert ses.doc['properties']['material'] == 'Aluminum 6061', 'the sheet prints the model\'s material, confirmed or not (ADR-367)'
    shown = _window(ses)['material']
    assert shown == {'name': 'Aluminum 6061', 'confirmed': False, 'names': ['Aluminum 6061', 'Steel, Mild', 'Nylon 6'],
                     'note': 'Nobody confirmed this material yet: check it. Save to vault records it in the Fusion model.'}
    assert ses.scene()['vault']['blocked'] == [], 'the window itself puts it right, so it is not listed as a stop'


def test_saving_confirms_the_material_in_the_fusion_model_first(metal):
    ses, fusion, vault = metal
    _window(ses)
    assert _press(ses, number='PRT-0001', description='PLATE', material='Aluminum 6061')['uploaded']
    assert fusion.model['wrote'] == ['Aluminum 6061'] and fusion.model['confirmed'] and fusion.reads == 1
    assert 'renamed' not in fusion.model, 'only the material was written: the name step is not run'
    assert ses.doc['properties']['material'] == 'Aluminum 6061'
    record, _folder = _saved(vault, 'PRT-0001')
    assert record['material'] == 'Aluminum 6061'
    assert _window(ses)['material']['confirmed'] and _window(ses)['material']['note'] == ''
    fusion.reads = 0
    assert _press(ses, number='PRT-0001', description='PLATE', material='Aluminum 6061')['uploaded'] and fusion.reads == 0, 'not asked again'


def test_another_material_chosen_in_the_window_goes_into_the_model_and_onto_the_drawing(metal):
    ses, fusion, vault = metal
    _window(ses)
    assert _press(ses, number='PRT-0001', description='PLATE', material=' steel,  mild ')['uploaded']       # spelled as Fusion spells it
    assert fusion.model['material'] == 'Steel, Mild' and ses.doc['properties']['material'] == 'Steel, Mild'
    assert _saved(vault, 'PRT-0001')[0]['material'] == 'Steel, Mild'


def test_a_new_name_and_a_new_material_are_written_together(metal):
    ses, fusion, vault = metal
    _window(ses)
    assert _press(ses, number='PRT-0001', description='plate, long', material='Nylon 6')['uploaded'] and fusion.reads == 1
    assert (fusion.model['description'], fusion.model['material'], fusion.model['file']) == ('PLATE, LONG', 'Nylon 6', 'PRT-0001 PLATE, LONG')


def test_a_blank_material_and_one_fusion_does_not_have_save_nothing(metal):
    ses, fusion, vault = metal
    _window(ses)
    with pytest.raises(ValueError, match='choose the material of this part'):
        _press(ses, number='PRT-0001', description='PLATE', material='  ')
    with pytest.raises(ValueError, match='choose the material of this part'):
        _press(ses, number='PRT-0001', description='PLATE')         # a page that sends none never confirms one unseen
    assert 'Fusion has no material called Unobtainium' in _press(ses, number='PRT-0001', description='PLATE', material='Unobtainium')['problem']
    assert not vault._load()['uploads'] and 'wrote' not in fusion.model


def test_several_materials_are_made_one_in_the_window(metal):
    ses, fusion, vault = metal
    fusion.model.update(material='Nylon 6 / Brass', count=2)
    fusion.stamp = 's3'
    assert 'problem' not in ses.command('rebuild')
    shown = _window(ses)['material']
    assert shown['name'] == '' and shown['note'] == 'Its solids have 2 materials (Nylon 6 / Brass). One part has one material: choose it.'
    assert _press(ses, number='PRT-0001', description='PLATE', material='Nylon 6')['uploaded'] and fusion.model['count'] == 1


def test_the_window_asks_when_the_description_names_another_material(metal):
    ses, fusion, vault = metal
    fusion.model.update(description='PLATE, STEEL', file='PRT-0001 PLATE, STEEL', confirmed=True)
    fusion.stamp = 's3'
    assert 'problem' not in ses.command('rebuild')
    shown = _window(ses)['material']
    assert shown['confirmed'] and shown['note'] == 'The description says steel, the material in Fusion is Aluminum 6061: check which is right.'
    assert _press(ses, number='PRT-0001', description='PLATE, STEEL', material='Aluminum 6061')['uploaded'], 'a question, never a stop'


def test_one_call_sets_a_material_from_the_editor_in_the_model(metal):
    """The way in for any other place in the editor where a material may be typed (the MATERIAL box, ADR-367)."""
    from drawing_editor import vaultwindow
    ses, fusion, vault = metal
    words = vaultwindow.set_material(ses, 'nylon 6')
    assert words['material'] == 'Nylon 6' and fusion.reads == 1 and fusion.model['material'] == 'Nylon 6' and fusion.model['confirmed']
    assert 'renamed' not in fusion.model and 'problem' not in ses.rebuild.report
    assert vaultwindow.not_taken(ses, words) == '' and ses.doc['properties']['material'] == 'Nylon 6'
    with pytest.raises(ValueError, match='choose one'):
        vaultwindow.set_material(ses, ' ')


def test_only_the_material_skips_the_name_step():
    read = [{'id': 'r', 'part_number': 'PRT-0001', 'description': 'PLATE'}]
    words = {'number': 'PRT-0001', 'description': 'PLATE', 'material': 'Brass'}
    assert drawing_job._confirmed({'words': dict(words, only_material=True)}, None, read, '') == {
        'phase': 'number', 'start': 0, 'numbers': {}, 'materials': {'r': 'Brass'}}
    both = drawing_job._confirmed({'words': words}, None, read, '')
    assert both['phase'] == 'rename' and both['materials'] == {'r': 'Brass'}
    with pytest.raises(drawing_job.Refused, match='checked in'):
        drawing_job._confirmed({'words': words}, None, read, 'It was checked in.')      # only who may save it changes the model


def test_the_page_has_the_material_in_the_confirmation():
    with open(os.path.join(STATIC, 'index.html'), encoding='utf-8') as f:
        page = f.read()
    with open(os.path.join(STATIC, 'editor.js'), encoding='utf-8') as f:
        js = f.read()
    assert 'id="vault-material-name"' in page and 'id="vault-material-names"' in page and 'id="vault-material-note"' in page
    assert "material: $('vault-material-name').value" in js and "$('vault-material-label').hidden = $('vault-material-cell').hidden = !m;" in js
    ids = re.findall(r'\bid="([^"]+)"', page)
    assert [i for i in set(ids) if ids.count(i) > 1] == [], 'the Material box once took the id of the printed-part warning (work Fusion)'
    assert "$('vault-material').textContent = scene.vault ? scene.vault.material_warning : '';" in js
