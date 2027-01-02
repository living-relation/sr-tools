"""The tolerance block the engineer picks for a drawing (ADR-388). Without a pick the block follows the process note, as before.
A pick names a way of making a part and what of; its rows are those `processes` gives for that, so a value lives in one table only
and a pick takes a new value with it. The model's own facts stay: its unit, and the wider angle of a long bend.

The engineer can change the numbers of the block for one drawing (ADR-392): `change`. They live in the drawing and nowhere else; the
block itself stays as it is and its numbers stay in sight.

Properties: `tol_block`, a key of CHOICES; the drawing's own numbers: `tol_tiers`, `tol_tiers_xy` (a 3D print's second column),
`tol_angle`, `tol_harness`, in the unit `tol_own_units`. Plain Python: no Fusion and no OCP."""
from .blocks import CHOICES, SEED_WORDS, harness_bands, harness_of, table  # noqa: F401 (CHOICES: the built-in list, for the tests)

OWN = 'own'             # rows or words of the drawing's own, set before; a pick takes their place
_OWN = ('tol_tiers', 'tol_tiers_xy', 'tol_angle', 'tol_harness', 'tol_own_units')
_CLEAR = dict.fromkeys(_OWN + ('tol',))
NONE = dict(_CLEAR, tol_block=None)      # what an assembly has of these (ADR-399)


def picked(props):
    """The block of the engineer's pick, or None. A key neither the vault nor this version knows is no pick."""
    key = (props or {}).get('tol_block')
    return table(props).get(key) if key else None


def words(props):
    """The process words of the block: a built-in pick's own, else the process note's."""
    return SEED_WORDS.get(props['tol_block'], '') if picked(props) else (props or {}).get('process')


def put(doc, key):
    """The engineer's pick; empty follows the process note again. Either way rows of the drawing's own go: one block prints."""
    _takes_one(doc)
    key = str(key or '').strip()
    have = _list(doc)
    if key and key not in have:
        raise ValueError('tolerance block: one of %s, or empty to follow the process note' % ', '.join(have))
    _standard(doc)
    doc.properties.pop('tol_block', None)
    if key:
        doc.properties['tol_block'] = key
    return {'block': key, 'text': _text(doc)}


def _takes_one(doc):
    """An assembly gets no tolerances, so there is no block to pick or change (ADR-399)."""
    from .model import props_with_process
    if props_with_process(doc).get('no_tolerances'):
        raise ValueError('tolerance block: an assembly gets no tolerances, because those of its parts stack up. Its block refers to the component drawings')


def _standard(doc):
    """Take every number of the drawing's own away: the block prints as it is."""
    doc.properties.update(tol=None, tol_tiers=None, tol_angle=None)
    for name in ('tol_tiers_xy', 'tol_harness', 'tol_own_units'):
        doc.properties.pop(name, None)


def _list(doc):
    """{key: block} the engineer picks from."""
    return {k: b for k, b in table(doc.properties).items() if not b['adds']}


def _label(props):
    found = picked(props)
    return found['name'] if found else 'From the process note'


def numbers(doc):
    """The numbers of the block in force, for the boxes on the Sheet tab: {'rows': [[row, the standard one, the one in force]],
    'xy': the same for a 3D print's width and length or None, 'angle': [standard, in force] or None, 'harness': rows or None,
    'changed': whether any is the drawing's own}. None when the block has none to change."""
    from .annotate import _tier_pattern, block_angle, block_tiers, in_force, tol_units_mismatch, units_key
    from .builddir import columns
    from .model import process_open, props_with_process
    props = props_with_process(doc)
    if props.get('no_tolerances') or not props.get('units') or props.get('tol') or (process_open(props) and not picked(props)):
        return None
    inch, plain = units_key(props['units']) == 'in', dict(props, **_CLEAR)
    if tol_units_mismatch(props):           # typed in the other unit: those numbers mean nothing here
        props = plain
    harness = None if props.get('tol_tiers') else harness_of(in_force(props))
    if harness:
        bands = harness_bands(harness, inch)
        now = props.get('tol_harness') or [b[1] for b in bands]
        return {'rows': None, 'xy': None, 'angle': None, 'harness': [[b[0] + (' %' if b[2] else ''), b[1], v] for b, v in zip(bands, now)],
                'changed': bool(props.get('tol_harness'))}

    def rows(axis):
        have = {t['decimals']: t['value'] for t in block_tiers(props, axis)}
        std = {t['decimals']: t['value'] for t in block_tiers(plain, axis)}
        return [[_tier_pattern(d, inch), std.get(d), have.get(d), d] for d in sorted(set(have) | set(std))]
    return {'rows': rows('z'), 'xy': rows('xy') if columns(props) else None, 'angle': [block_angle(plain), block_angle(props)], 'harness': None,
            'changed': bool(props.get('tol_tiers') or props.get('tol_angle') not in (None, ''))}


def _typed(values, count, what):
    """`count` numbers over zero, as typed."""
    import math
    try:
        out = [float(str(v).strip()) for v in values]
    except (TypeError, ValueError):
        raise ValueError('tolerance block: type a number for every %s' % what) from None
    if len(out) != count or not all(math.isfinite(v) and v > 0 for v in out):
        raise ValueError('tolerance block: every %s needs a number over 0' % what)
    return out


def change(doc, args):
    """The engineer's own numbers for this drawing only (ADR-392): rows, xy and harness, one number for each row `numbers` gives, and
    angle. Numbers equal to the standard ones are no change; standard=True goes back to the block as it is."""
    _takes_one(doc)
    if args.get('standard'):
        _standard(doc)
        return {'changed': False, 'text': _text(doc)}
    now = numbers(doc)
    if now is None:
        raise ValueError('tolerance block: it has no numbers to change yet. Pick how the part is made, or a block from the list, first')
    from .annotate import units_key
    new = {}
    if now['harness']:
        given = _typed(args.get('harness') or (), len(now['harness']), 'length')
        if given != [r[1] for r in now['harness']]:
            new['tol_harness'] = given
    else:
        columns = [('tol_tiers', 'rows')] + ([('tol_tiers_xy', 'xy')] if now['xy'] else [])
        given = {name: _typed(args.get(key) or (), len(now[key]), 'row') for name, key in columns}
        angle = _typed([args.get('angle')], 1, 'angle')[0]
        if angle > 180:
            raise ValueError('tolerance block: the angle is in degrees, 180 at most')
        if any(given[name] != [r[1] for r in now[key]] for name, key in columns):
            new.update({name: [{'decimals': r[3], 'value': v} for r, v in zip(now[key], given[name])] for name, key in columns})
        if angle != now['angle'][0]:
            new['tol_angle'] = angle
    _standard(doc)
    doc.properties.update(new)
    if new:
        doc.properties['tol_own_units'] = units_key(doc.properties.get('units'))
    return {'changed': bool(new), 'text': _text(doc)}


def _text(doc, **change):
    from .annotate import block_text
    from .model import props_with_process
    return block_text(dict(props_with_process(doc), **change))


def summary(doc):
    """What the Sheet tab shows: every block with the text it would print on this drawing, the one in force and its numbers."""
    from .model import props_with_process, resolved_title
    from .standards import newer
    if props_with_process(doc).get('no_tolerances'):
        name = 'Refer to component drawings'
        return {'now': '', 'choices': [['', '', name, resolved_title(doc, doc.sheets[0], 1, len(doc.sheets)).get('tol') if doc.sheets else _text(doc)]],
                'numbers': None, 'block': name, 'newer': newer(doc.to_dict())}
    own = any(doc.properties.get(k) not in (None, '', []) for k in ('tol', 'tol_tiers', 'tol_angle', 'tol_harness'))
    now = OWN if own else doc.properties['tol_block'] if picked(doc.properties) else ''
    rows = [['', '', 'From the process note', _text(doc, tol_block=None, **_CLEAR)]] + [
        [key, b['group'], b['name'], _text(doc, tol_block=key, **_CLEAR)] for key, b in _list(doc).items()]
    if own:
        rows.insert(0, [OWN, '', 'Typed for this drawing' if doc.properties.get('tol') else 'Changed here: %s' % _label(doc.properties), ''])
    if doc.sheets:                      # the one in force reads as the sheet does, also when a saved drawing keeps its words (ADR-330)
        prints = resolved_title(doc, doc.sheets[0], 1, len(doc.sheets)).get('tol') or ''
        next(r for r in rows if r[0] == now)[3] = prints
    return {'now': now, 'choices': rows, 'numbers': numbers(doc), 'block': _label(doc.properties),
            'newer': newer(doc.to_dict())}
