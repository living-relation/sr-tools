"""The official tolerance blocks and sheet templates, controlled files in the vault (ADR-393), as this PC has them.

The vault's approved ones come in at every sign-in (`keep`) and stay on the PC for when the vault is away. A drawing keeps the ones
it was made with (`pin`), so an approval never changes a drawing by itself; Rebuild takes the newest (`unpin`, from
`commands.take_new_words`). The built-in ones are only the start, for a PC the vault never answered.

An item: {'kind': 'block' or 'template', 'key', 'rev', 'content'}. A template's key is `formats.format_key`.
Plain Python: no Fusion and no OCP."""
import json
import os

FILE = 'standards.json'
BLOCK, TEMPLATE = 'block', 'template'
_read = {}          # {path: (its time and size, {(kind, key): content})}


def _path(environ=None):
    from .formats import formats_dir
    return os.path.join(formats_dir(environ), FILE)


def clean(item):
    """(kind, key, content) of one item with its rev in the content; ValueError when it is not one."""
    from . import blocks, formats
    kind, key, content = item.get('kind'), str(item.get('key') or ''), dict(item.get('content') or {})
    if kind == BLOCK:
        content = blocks.clean(dict(content, key=key))
    elif kind == TEMPLATE:
        content = formats.clean_template(content)
        if formats.format_key(content['size'], content.get('kind') == formats.CONTINUATION) != key:
            raise ValueError('the template is of another sheet size')
    else:
        raise ValueError('neither a tolerance block nor a sheet template')
    if item.get('rev'):
        content['rev'] = str(item['rev'])
    if item.get('retired'):
        content['retired'] = True
    return kind, key, content


def keep(items, environ=None):
    """Keep what the vault served. One this version cannot read is left out and its old copy stays. True when written."""
    if not isinstance(items, list):
        return False
    have, out = have_all(environ), {}
    for item in items:
        try:
            kind, key, content = clean(item)
        except (AttributeError, KeyError, TypeError, ValueError):
            kind, key = (item.get('kind'), item.get('key')) if isinstance(item, dict) else (None, None)
            content = have.get((kind, key))
        if content:
            out[(kind, key)] = content
    path = _path(environ)
    try:
        os.makedirs(os.path.dirname(path), exist_ok=True)
        with open(path + '.tmp', 'w', encoding='utf-8', newline='\n') as handle:
            json.dump([{'kind': k, 'key': n, 'content': c} for (k, n), c in sorted(out.items())], handle, indent=1)
        os.replace(path + '.tmp', path)
    except OSError:
        return False
    _read.pop(path, None)
    return True


def have_all(environ=None):
    """{(kind, key): content} on this PC; {} when there is none or the file is damaged. Never change one."""
    path = _path(environ)
    try:
        now = os.stat(path)
    except OSError:
        return {}
    stamp = (now.st_mtime_ns, now.st_size)
    if _read.get(path, (None,))[0] != stamp:
        try:
            with open(path, encoding='utf-8') as handle:
                rows = json.load(handle)
            found = {(r['kind'], r['key']): r['content'] for r in rows}
        except (OSError, ValueError, KeyError, TypeError):
            found = {}
        _read[path] = (stamp, found)
    return _read[path][1]


def blocks(environ=None):
    return {key: c for (kind, key), c in have_all(environ).items() if kind == BLOCK}


def template(key, environ=None):
    found = have_all(environ).get((TEMPLATE, key))
    return None if found is None or found.get('retired') else found


def pin(doc):
    """After every change: the drawing holds the vault's template of each sheet size it has and the vault's blocks in force on it."""
    from .annotate import with_parts, in_force
    from .formats import format_key
    from .model import props_with_process
    for index, sheet in enumerate(doc.sheets):
        key = format_key(sheet.get('size') or 'B', index > 0)
        if key not in doc.formats and template(key):
            doc.formats[key] = dict(template(key))
    props = props_with_process(doc)
    official = {b['key']: b for b in in_force(props, True) + with_parts(props) if b.get('rev')}
    if official:
        doc.properties['tol_blocks'] = official
    else:
        doc.properties.pop('tol_blocks', None)


def unpin(doc):
    """Let go of the vault's own, so the newest come in. What this drawing alone has stays."""
    doc.formats = {k: t for k, t in doc.formats.items() if not t.get('rev')}
    doc.properties.pop('tol_blocks', None)


def _pinned(document):
    props = document.get('properties') or {}
    return [(BLOCK, k, b) for k, b in (props.get('tol_blocks') or {}).items()] + \
        [(TEMPLATE, k, t) for k, t in (document.get('formats') or {}).items() if t.get('rev')]


def newer(document):
    """[(kind, key, its name, the drawing's rev, the vault's rev)] where the vault has another rev than a drawing dict holds."""
    have, out = have_all(), []
    for kind, key, mine in _pinned(document):
        now = have.get((kind, key))
        if now and now.get('rev') != mine.get('rev'):
            out.append((kind, key, name_of(kind, key, mine), mine['rev'], 'retired' if now.get('retired') else now['rev']))
    return out


def name_of(kind, key, content):
    if kind == BLOCK:
        return 'tolerance block %s' % content['name']
    size, _, more = key.partition(':')
    return 'sheet template %s%s' % (size, ', sheet 2 and on' if more else '')


def taken(before, after):
    """What Rebuild says: one sentence per template or block that is another rev now."""
    was = {(kind, key): c.get('rev') for kind, key, c in _pinned(before)}
    out = []
    for kind, key, content in _pinned(after):
        if was.get((kind, key)) not in (None, content['rev']):
            out.append('The %s is Rev %s now.' % (name_of(kind, key, content), content['rev']))
    return out
