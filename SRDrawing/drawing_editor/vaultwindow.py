"""The first lines of the Save to vault window (ADR-339, Daniel 2026-12-25: "a good confirmation so that the user is forced to double
check the actual file they're saving before they do it"): the Fusion file, the part number, the description, the revision,
whether it is a new part, and a made part's material (ADR-368). What is changed there is written into the Fusion model, then every
file is made new from the model, so the drawing never says another material than the model.
"""
from srdp_lifecycle import copies, flow, materials, naming, package, part_numbers, twins
from srdp_lifecycle.vault_client import VaultError

NOT_SAVED = 'Not saved to the vault: '


def _root(ses):
    return (part_numbers.with_name_fields((ses.work or {}).get('records') or []) or [{}])[0]


def material(ses):
    """What the window shows for a made part's material (ADR-368): {'name': the one material the model has ('' for none, Fusion's
    default or several), 'confirmed': an engineer confirmed it in SR Tools, 'note': what to check, 'names': what to pick from}.
    None for an assembly, a bought part and a drawing opened from the vault: they carry no material of their own to confirm."""
    root = _root(ses)
    if not root.get('id') or root.get('has_children') or not materials.needs(root):
        return None
    waits, asks = bool(materials.missing([root])), materials.says_another(root)
    note = ('Its solids have %d materials (%s). One part has one material: choose it.' % (root['material_count'], root.get('material') or '')
            if materials.several(root) else 'This part has no material yet: choose it.' if not materials.has(root) else
            'Nobody confirmed this material yet: check it. Save to vault records it in the Fusion model.' if waits else '')
    return {'name': materials.has(root), 'confirmed': not waits, 'note': ' '.join(t for t in (note, asks[:1].upper() + asks[1:] + '.' if asks else '') if t),
            'names': list((ses.work or {}).get('material_names') or [])}


def own_material_line(ses):
    """The line about the design's own material among what stops the save, or '': the window itself puts it right."""
    root = _root(ses)
    return materials.line(root) if material(ses) and materials.missing([root]) else ''


def to_confirm(ses, client):
    """{'file', 'renamed', 'number', 'description', 'rev', 'new', 'released', 'number_open', 'material'}, or None for a drawing
    without a number. renamed: the name the file in Fusion gets, '' when it has it. number_open: nothing is saved under the number
    yet, so a new part may still take another one. material: see material()."""
    number, root = flow.item_number(ses.work) if ses.work else '', _root(ses)
    if not number:
        return None
    try:
        known = bool(client.checkout_state(number).get('known')) if hasattr(client, 'checkout_state') else True
    except VaultError:
        known = True            # the save asks again and says what is wrong
    text = naming.tidy(ses._model_says().get('title') or ses.doc['properties'].get('title'))
    file = part_numbers.VERSION_RE.sub('', (root.get('file_name') or root.get('fusion_name') or root.get('name') or '').strip())
    need = ses._rev_need()
    rev = ses._newest_letter() or 'A' if need is None else need['letter'] if need['needed'] else need['decimal']
    return {'file': file or ses.doc['properties'].get('source') or '', 'number': number, 'description': text, 'rev': rev,
            'renamed': naming.new_name(number, text) if _misnamed(file, number, text) else '',
            'new': not known, 'released': (need or {}).get('last') or '', 'number_open': not known, 'material': material(ses)}


def twin(ses, client):
    """What stops this new part because its model is in sparkCAD already (ADR-342), or ''."""
    if not ses.work or not flow.item_number(ses.work) or not ses.work.get('step'):
        return ''
    try:
        return twins.duplicate(flow.handover_record(ses.work, finished=False), ses.work['step'], client)
    except (package.PackageError, OSError):
        return ''           # the save says what is missing


def _misnamed(file, number, text):
    """True when the file in Fusion is known and does not carry the part number and the description."""
    return bool(file) and naming.tidy(file) != naming.new_name(number, text)


def confirmed(ses, client, a):
    """What the engineer confirmed in the window against what the model says. None: the same, so the save goes on. Else SR Tools
    writes it into Fusion and reads the model again; the page saves when that is done. Raises ValueError with what to do."""
    typed = a.get('confirm')
    if typed is None or client is None:
        return None
    now = to_confirm(ses, client)
    number, text = str(typed.get('number') or now['number']).strip().upper(), naming.tidy(typed.get('description'))
    picked = _picked(typed, now['material'])
    same = (number, text) == (now['number'], now['description']) and not now['renamed']
    if same and not picked:
        return None
    if number != now['number']:
        why = _no_number(ses, client, number, now)
        if why:
            raise ValueError(NOT_SAVED + why)
    why = naming.problem(number, text)
    if why:
        raise ValueError(NOT_SAVED + why + '.')
    words = dict({'number': number, 'description': text}, **({'material': picked, 'only_material': same} if picked else {}))
    if a.get('written'):        # it was written already, and Fusion says something else again
        raise ValueError(NOT_SAVED + (not_taken(ses, words) or 'the file in Fusion is still named "%s"' % now['file']))
    ses.rebuild.start(words)
    return {'uploaded': False, 'writing': True, 'message': 'Writing %s into Fusion, then every file is made new\u2026' % (
        'the material %s' % picked if same else '"%s"' % naming.new_name(number, text))}


def set_material(ses, name):
    """The one way a material chosen in the editor reaches the drawing (ADR-368, ADR-319): it is set in the Fusion model, on the
    part's record, and every file is made new from the model. Returns the words the rebuild was started with; when it is done,
    not_taken(ses, words) says whether Fusion kept them. Raises ValueError for a design that carries no material of its own."""
    has = material(ses)
    if not has:
        raise ValueError('The material was not set: only a made part carries one. An assembly\'s parts are set in their own designs.')
    name = _spelled(name, has)
    if not name:
        raise ValueError('The material was not set: choose one.')
    words = {'number': flow.item_number(ses.work), 'description': naming.tidy(_root(ses).get('description')), 'material': name,
             'only_material': True}
    ses.rebuild.start(words)
    return words


def _spelled(name, has):
    """The typed material as Fusion spells it, where the list has it."""
    name = ' '.join(str(name or '').split())
    return next((n for n in has['names'] if n.lower() == name.lower()), name)


def _picked(typed, has):
    """The material to write into the Fusion model before the save (ADR-368): the one chosen in the window when it is another
    than the model's, or the model's own when nobody confirmed it yet. '' when the model has it on record. Raises ValueError
    when a made part is left without one."""
    if not has:
        return ''
    name = _spelled(typed['material'] if 'material' in typed else has['name'] if has['confirmed'] else '', has)
    if not name:
        raise ValueError(NOT_SAVED + 'choose the material of this part in this window.')
    return '' if name == has['name'] and has['confirmed'] else name


def _no_number(ses, client, number, now):
    if not now['number_open']:
        return '%s is saved in sparkCAD, so it keeps its part number.' % now['number']
    try:
        why = copies.number_problem(number, part_numbers.kind_of_number(now['number']), client, ses.fusion_design()['design_id'])
    except VaultError as e:
        why = 'sparkCAD did not answer (%s)' % str(e).rstrip('.')
    return why and '%s. %s is free and kept for this part.' % (why, now['number'])


def not_taken(ses, words):
    """One line when Fusion's properties don't read back as confirmed, or ''."""
    says = ses._model_says()
    for field, key, label in (('pn', 'number', 'part number'), ('title', 'description', 'description')):
        got = says.get(field) or ''
        if naming.tidy(got) != naming.tidy(words[key]):
            why = [t for t in ses.work.get('number_problems') or [] if words[key] in str(t)]
            return 'Fusion kept the %s "%s", not "%s".%s' % (label, got, words[key], ' %s' % why[0][1] if why and isinstance(why[0], (list, tuple)) else '')
    name, root = words.get('material'), _root(ses)
    if name and (materials.has(root) != name or materials.missing([root])):
        why = [t for t in ses.work.get('number_problems') or [] if isinstance(t, (list, tuple)) and name in str(t[1])]
        return why[0][1][:1].upper() + why[0][1][1:] + '.' if why else 'Fusion kept the material "%s", not "%s".' % (materials.has(root) or root.get('material') or '', name)
    return ''
