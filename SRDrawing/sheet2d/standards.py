"""The shared tolerance blocks and sheet templates (ADR-393), as this PC has them: one stored copy on the sparkCAD server that engineers
and admins edit and save, with no revs and no approval.

They come in at every sign-in (`keep`) and stay on the PC for when the server is away. A drawing keeps the ones it was made with (`pin`),
so a save never changes a drawing by itself; Rebuild takes the newest (`unpin`, from `commands.take_new_words`). One nobody saved yet is
the built-in one.

An item: {'kind': 'block' or 'template', 'key', 'version', 'content'}; version is new at every save. A template's key is `formats.format_key`.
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
    """(kind, key, content) of one item with its version in the content; ValueError when it is not one."""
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
    content['version'] = str(item.get('version') or '1')
    return kind, key, content


def keep(items, environ=None):
    """Keep what the server sent. One this version cannot read is left out and its old copy stays. True when written."""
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
    """After every change: the drawing holds the shared template of each sheet size it has and the shared blocks in force on it."""
    from .annotate import with_parts, in_force
    from .formats import format_key
    from .model import props_with_process
    for index, sheet in enumerate(doc.sheets):
        key = format_key(sheet.get('size') or 'B', index > 0)
        if key not in doc.formats and template(key):
            doc.formats[key] = dict(template(key))
    props = props_with_process(doc)
    shared = {b['key']: b for b in in_force(props, True) + with_parts(props) if b.get('version')}
    if shared:
        doc.properties['tol_blocks'] = shared
    else:
        doc.properties.pop('tol_blocks', None)


def unpin(doc):
    """Let go of the shared ones, so the newest come in. What this drawing alone has stays."""
    doc.formats = {k: t for k, t in doc.formats.items() if not t.get('version')}
    doc.properties.pop('tol_blocks', None)


def _pinned(document):
    props = document.get('properties') or {}
    return [(BLOCK, k, b) for k, b in (props.get('tol_blocks') or {}).items()] + \
        [(TEMPLATE, k, t) for k, t in (document.get('formats') or {}).items() if t.get('version')]


def _says(content):
    return {k: v for k, v in (content or {}).items() if k != 'version'}


def newer(document):
    """[(its name, 'changed' or 'removed')] of what a Rebuild would take in another form than a drawing dict holds it."""
    from .standardedit import start
    out = []
    for kind, key, mine in _pinned(document) if os.path.isfile(_path()) else ():
        now = start(kind, key)
        if now is None or now.get('retired'):
            out.append((name_of(kind, key, mine), 'removed'))
        elif _says(now) != _says(mine):
            out.append((name_of(kind, key, mine), 'changed'))
    return out


def name_of(kind, key, content):
    if kind == BLOCK:
        return 'tolerance block %s' % content['name']
    size, _, more = key.partition(':')
    return 'sheet template %s%s' % (size, ', sheet 2 and on' if more else '')


def taken(before, after):
    """What Rebuild says: one sentence per template or block that is another one now."""
    from .standardedit import start
    props = after.get('properties') or {}
    held = dict({(BLOCK, k): b for k, b in (props.get('tol_blocks') or {}).items()}, **{(TEMPLATE, k): t for k, t in (after.get('formats') or {}).items()})
    out = []
    for kind, key, mine in _pinned(before):
        now = held.get((kind, key)) or start(kind, key)
        if now is None or now.get('retired'):
            out.append('The %s is not in the list any more.' % name_of(kind, key, mine))
        elif _says(now) != _says(mine):
            out.append('The %s is the newest one now.' % name_of(kind, key, mine))
    return out
