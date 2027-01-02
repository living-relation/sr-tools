"""The app owner's screen in the editor: tolerance blocks and sheet templates, controlled files in the vault (ADR-393, Daniel 2027-01-02:
"in the vault in a template file of some sort that i can edit in the drawing editor"). sparkCAD decides who is an app owner and who may
approve; this only asks it. Nothing here touches the open drawing.

Steps, as for a part: start (check out), save, submit, approve or send back, drop (the approved one stays)."""
import re

from sheet2d import standardedit, standards

COMMANDS = ('standards_list', 'standards_open', 'standards_look', 'standards_step', 'standards_history')
NO_CALL = 'This sparkCAD server does not keep tolerance blocks and sheet templates yet.'


def _client(ses):
    from srdp_lifecycle import vault_client
    client = ses._vault({})
    if not hasattr(client, 'drawing_standards'):
        raise ValueError(NO_CALL)
    return client, vault_client


def _served(ses):
    """What sparkCAD says now; this PC's copy becomes the same."""
    client, vc = _client(ses)
    try:
        served = client.drawing_standards()
    except vc.VaultUnavailable as e:
        ses._session_gone(e)
        raise ValueError(str(e)) from None
    except vc.VaultError as e:
        raise ValueError(str(e)) from None
    if served is None:
        raise ValueError(NO_CALL)
    standards.keep(served['items'])
    return served


def _draft_of(served, kind, key):
    return next((d for d in served.get('drafts') or [] if (d['kind'], d['key']) == (kind, key)), None)


def _list(served):
    """Every block and template with its state: '' (approved or built-in), 'editing' or 'submitted'."""
    rows, seen = standardedit.names(), set()
    for row in rows:
        seen.add((row['kind'], row['key']))
        draft = _draft_of(served, row['kind'], row['key'])
        if draft:
            row.update(state=draft['state'], by=draft.get('by') or '', mine=bool(draft.get('mine')))
    for d in served.get('drafts') or []:
        if (d['kind'], d['key']) not in seen:       # a new one, never approved yet
            rows.append({'kind': d['kind'], 'key': d['key'], 'name': (d.get('content') or {}).get('name') or d['key'],
                         'group': (d.get('content') or {}).get('group') or 'General', 'rev': '', 'retired': False, 'state': d['state'],
                         'by': d.get('by') or '', 'mine': bool(d.get('mine'))})
    return rows


def _opened(served, kind, key):
    """One block or template for the form: what it says now, the approved one, the open change and what this person may do with it."""
    draft, was = _draft_of(served, kind, key), standards.have_all().get((kind, key))
    content = (draft or {}).get('content') or standardedit.start(kind, key)
    if content is None:
        raise ValueError('That one is not there any more')
    return {'kind': kind, 'key': key, 'rev': (was or {}).get('rev') or '', 'next': (draft or {}).get('rev') or '', 'state': (draft or {}).get('state') or '',
            'by': (draft or {}).get('by') or '', 'mine': bool((draft or {}).get('mine')), 'note': (draft or {}).get('note') or '',
            'sent_back': (draft or {}).get('sent_back') or '', 'may_approve': bool((draft or {}).get('may_approve')), 'version': (draft or {}).get('version'), 'owner': bool(served.get('owner')),
            'retired': bool((was or {}).get('retired')), 'looks': standardedit.look(kind, content, standardedit.start(kind, key)), 'typed': content}


def _new_key(name, taken):
    """A short name for a new block, from what it is called; it never changes."""
    key = re.sub(r'[^a-z0-9]+', '_', str(name or '').lower()).strip('_')[:32]
    key = key if re.match(r'[a-z]', key) else 'block_' + key
    if len(key) < 2:
        raise ValueError('Name: say what the block is for')
    out, n = key, 2
    while out in taken:
        out, n = '%s_%d' % (key, n), n + 1
    return out


def command(ses, name, a):
    kind, key = a.get('kind'), str(a.get('key') or '')
    if name == 'standards_look':            # while typing: no call to the server
        return standardedit.look(kind, a.get('content'), standardedit.start(kind, key))
    if name == 'standards_history':
        client, _vc = _client(ses)
        rows = _asked(ses, lambda: client.standard_history(kind, key))
        return {'rows': [dict({k: r.get(k) or '' for k in ('rev', 'note', 'by', 'approved_by', 'approved_at')}, content=r.get('content'))
                         for r in rows]}
    if name == 'standards_step':
        return _step(ses, a, kind, key)
    served = _served(ses)
    if name == 'standards_open':
        return _opened(served, kind, key)
    return {'owner': bool(served.get('owner')), 'rows': _list(served), 'choices': standardedit.choices()}


def _asked(ses, call):
    from srdp_lifecycle import vault_client as vc
    try:
        return call()
    except vc.VaultUnavailable as e:
        ses._session_gone(e)
        raise ValueError(str(e)) from None
    except vc.VaultError as e:
        raise ValueError(str(e)) from None


def _step(ses, a, kind, key):
    """One step; the answer is the record as it is after it, with the list."""
    client, _vc = _client(ses)
    step, extra = a.get('step'), {}
    if step == 'new':                       # a block nobody has yet: from another one, under its own name
        name = ' '.join(str(a.get('name') or '').split())
        taken = {r['key'] for r in _list(_served(ses))}
        content = standardedit.start(standards.BLOCK, key) or {}
        kind, key = standards.BLOCK, _new_key(name, taken)
        content = {k: v for k, v in dict(content, key=key, name=name, process=[], words=[], order=int(content.get('order') or 0)).items() if k not in ('rev', 'retired')}
        step, extra = 'start', {'content': standardedit.checked(kind, content)}
    elif step == 'start':
        content = a.get('content') or standardedit.start(kind, key)        # content: an earlier rev, from History
        if content is None:
            raise ValueError('That one is not there any more')
        extra = {'content': standardedit.checked(kind, dict(content, key=key) if kind == standards.BLOCK else content)}
    elif step in ('save', 'submit'):
        content = standardedit.checked(kind, a.get('content'))
        if step == 'submit':
            looks = standardedit.look(kind, content, standardedit.start(kind, key))
            stops = [text for text, stop in looks['problems'] if stop] if not content.get('retired') else []
            if stops:
                raise ValueError('%s. Put that right first' % stops[0])
            if not looks['changes'] and (kind, key) in standards.have_all():       # a built-in one may become Rev A as it is
                raise ValueError('Nothing is changed yet')
            note = ' '.join(str(a.get('note') or '').split())
            if not note:
                raise ValueError('Say in a few words what changed and why')
            _asked(ses, lambda: client.change_standard('save', kind, key, content=content))
            extra = {'note': note}
        else:
            extra = {'content': content}
    elif step == 'send_back':
        extra = {'reason': ' '.join(str(a.get('reason') or '').split())}
        if not extra['reason']:
            raise ValueError('Say what has to change')
    if step in ('approve', 'send_back') and a.get('version') is not None:       # the submission the approver looked at, no later one
        extra['version'] = a['version']
    _asked(ses, lambda: client.change_standard(step, kind, key, **extra))
    served = _served(ses)
    gone = step == 'drop' and standardedit.start(kind, key) is None
    return {'rows': _list(served), 'open': None if gone else _opened(served, kind, key)}
