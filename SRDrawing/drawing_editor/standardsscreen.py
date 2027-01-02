"""The screen for the shared tolerance blocks and sheet templates (ADR-393, Daniel 2027-01-02: "editable and savable by dev admins,
engineer, or app owner freely as needed"). Save puts one in use for everyone at once: no revs, no approval. sparkCAD decides who may
save; this only asks it. Nothing here touches the open drawing."""
import re

from sheet2d import blocks, standardedit, standards

COMMANDS = ('standards_list', 'standards_open', 'standards_look', 'standards_step')
NO_CALL = 'This sparkCAD server does not keep tolerance blocks and sheet templates yet.'


def _asked(ses, call):
    """What sparkCAD answers; a refusal or no answer as a ValueError in its own words."""
    from srdp_lifecycle import vault_client as vc
    try:
        return call()
    except vc.VaultUnavailable as e:
        ses._session_gone(e)
        raise ValueError(str(e)) from None
    except vc.VaultError as e:
        raise ValueError(str(e)) from None


def _served(ses):
    """(the client, what sparkCAD has now); this PC's copy becomes the same."""
    client = ses._vault({})
    served = _asked(ses, client.drawing_standards) if hasattr(client, 'drawing_standards') else None
    if served is None:
        raise ValueError(NO_CALL)
    standards.keep(served['items'])
    return client, served


def _has_built_in(kind, key):
    return kind == standards.TEMPLATE or key in blocks.built_in()


def _opened(served, kind, key, new=None):
    """One block or template for the form: what it says, and who saved it last. new: a block that is not saved yet."""
    content = new or standardedit.start(kind, key)
    if content is None:
        raise ValueError('That one is not there any more')
    item = next((i for i in served['items'] if (i['kind'], i['key']) == (kind, key)), {})
    return {'kind': kind, 'key': key, 'version': item.get('version'), 'by': item.get('by') or '', 'at': item.get('at') or '', 'new': bool(new),
            'may_edit': bool(served.get('may_edit')), 'built_in': _has_built_in(kind, key), 'retired': bool(content.get('retired')),
            'looks': standardedit.look(kind, content, None if new else standardedit.start(kind, key)), 'typed': content}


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
    client, served = _served(ses)
    if name == 'standards_step':
        return _step(ses, client, served, a, kind, key)
    if name == 'standards_open':
        return _opened(served, kind, key)
    return {'may_edit': bool(served.get('may_edit')), 'rows': standardedit.names(), 'choices': standardedit.choices()}


def _step(ses, client, served, a, kind, key):
    """new, save or remove; the answer is the record as it is after it, with the list."""
    step = a.get('step')
    if step == 'new':                       # from another block, under its own name; nobody else has it before the save
        name = ' '.join(str(a.get('name') or '').split())
        content = standardedit.start(standards.BLOCK, key) or {}
        key = _new_key(name, {r['key'] for r in standardedit.names()})
        content = standardedit.checked(standards.BLOCK, dict(content, key=key, name=name, process=[], words=[], retired=False))
        return {'rows': standardedit.names(), 'open': _opened(served, standards.BLOCK, key, content)}
    if step == 'save':
        content = standardedit.checked(kind, a.get('content'))
        if kind == standards.BLOCK and (content['key'] != key or key == blocks.GENERAL and content.get('retired')):
            raise ValueError('This block cannot be taken out of the list')
        stops = [] if content.get('retired') else [text for text, stop in standardedit.look(kind, content)['problems'] if stop]
        if stops:
            raise ValueError('%s. Put that right first' % stops[0])
        _asked(ses, lambda: client.save_standard(kind, key, content, a.get('version')))
    elif step == 'remove':
        _asked(ses, lambda: client.remove_standard(kind, key, a.get('version')))
    else:
        raise ValueError('unknown step %r' % step)
    _client, served = _served(ses)
    return {'rows': standardedit.names(), 'open': _opened(served, kind, key) if standardedit.start(kind, key) else None}
