"""The tolerance block the engineer picks for a drawing (ADR-388). Without a pick the block follows the process note, as before.
A pick names a way of making a part and what of; its rows are those `processes` gives for that, so a value lives in one table only
and a pick takes a new value with it. The model's own facts stay: its unit, and the wider angle of a long bend.

The engineer can change the numbers of the block for one drawing (ADR-392): `change`. They live in the drawing and nowhere else; the
block itself stays as it is and its numbers stay in sight.

Properties: `tol_block`, a key of CHOICES; the drawing's own numbers: `tol_tiers`, `tol_tiers_xy` (a 3D print's second column),
`tol_angle`, `tol_harness`, in the unit `tol_own_units`. Plain Python: no Fusion and no OCP."""
from . import processes as P

_THIN, _THICK = 1.0, 25.4      # mm: a cut on either side of every limit in P.THICK_CUT
# (key, group, what the engineer reads, process words, material words, thickness of the cut). The words are what `processes` reads.
CHOICES = (
    ('general', 'General', 'Assemblies, or no process named', '', '', None),
    ('mill_metal', 'Machined', 'Milled or turned, metal', 'CNC MILLED', '', None),
    ('mill_soft', 'Machined', 'Milled or turned, plastic or wood', 'CNC MILLED', 'PLASTIC', None),
    ('saw', 'Machined', 'Sawn, metal', 'SAWN', '', None),
    ('brake_die', 'Machined', 'Press brake punch or die, the tool itself', 'PRESS BRAKE DIE', '', None),
    ('router', 'Cut from sheet or plate', 'Routed, any thickness', 'CNC ROUTED', '', None),
    ('laser_thin', 'Cut from sheet or plate', 'Laser cut (fiber or CO2), under 1/4 in (6.35 mm)', 'LASER CUT', '', _THIN),
    ('laser_thick', 'Cut from sheet or plate', 'Laser cut (fiber or CO2), 1/4 in (6.35 mm) and thicker', 'LASER CUT', '', _THICK),
    ('waterjet', 'Cut from sheet or plate', 'Waterjet cut, any thickness', 'WATERJET CUT', '', None),
    ('plasma', 'Cut from sheet or plate', 'Plasma cut, any thickness', 'PLASMA CUT', '', None),
    ('punch_thin', 'Cut from sheet or plate', 'Punched, up to .13 in (3.3 mm)', 'PUNCHED', '', _THIN),
    ('punch_thick', 'Cut from sheet or plate', 'Punched, over .13 in (3.3 mm)', 'PUNCHED', '', _THICK),
    ('press_brake', 'Bent and welded', 'Bent on a press brake', 'PRESS BRAKE', '', None),
    ('welded_sheet', 'Bent and welded', 'Welded sheet metal', 'WELDED SHEET METAL', '', None),
    ('large_weldment', 'Bent and welded', 'Large weldment', 'LARGE WELDMENT', '', None),
    ('mjf_nylon', '3D printed', 'MJF, nylon', 'MJF', 'NYLON', None),
    ('mjf', '3D printed', 'MJF, another material', 'MJF', '', None),
    ('sls_nylon', '3D printed', 'SLS, nylon', 'SLS', 'NYLON', None),
    ('sls', '3D printed', 'SLS, another material', 'SLS', '', None),
    ('sla', '3D printed', 'SLA', 'SLA', '', None),
    ('fdm', '3D printed', 'FDM', 'FDM', '', None),
    ('printed_nylon', '3D printed', 'Nylon, no method named', '3D PRINTED', 'NYLON', None),
    ('printed', '3D printed', 'Another material, no method named', '3D PRINTED', '', None),
    ('pcb', 'Electrical', 'Circuit board, assembled', 'PCB', '', None),
    ('harness', 'Electrical', 'Wire harness', 'WIRE HARNESS', '', None),
)
_BY_KEY = {c[0]: c for c in CHOICES}
OWN = 'own'             # rows or words of the drawing's own, set before; a pick takes their place
_OWN = ('tol_tiers', 'tol_tiers_xy', 'tol_angle', 'tol_harness', 'tol_own_units')
_CLEAR = dict.fromkeys(_OWN + ('tol',))
AS_MODELED = 'This part is drawn as modeled, with no tolerances. Change that under Sheet metal first.'


def picked(props):
    """(process words, material words, thickness in mm) of the engineer's pick, or None. A key this version does not know is no pick."""
    found = _BY_KEY.get((props or {}).get('tol_block'))
    return found[3:] if found else None


def words(props):
    """The process words the block's rows come from: the pick's, else the process note's."""
    pick = picked(props)
    return pick[0] if pick else (props or {}).get('process')


def put(doc, key):
    """The engineer's pick; empty follows the process note again. Either way rows of the drawing's own go: one block prints."""
    key = str(key or '').strip()
    if key and key not in _BY_KEY:
        raise ValueError('tolerance block: one of %s, or empty to follow the process note' % ', '.join(_BY_KEY))
    if _as_modeled(doc):
        raise ValueError(AS_MODELED)
    _standard(doc)
    doc.properties.pop('tol_block', None)
    if key:
        doc.properties['tol_block'] = key
    return {'block': key, 'text': _text(doc)}


def _standard(doc):
    """Take every number of the drawing's own away: the block prints as it is."""
    doc.properties.update(tol=None, tol_tiers=None, tol_angle=None)
    for name in ('tol_tiers_xy', 'tol_harness', 'tol_own_units'):
        doc.properties.pop(name, None)


def _label(props):
    found = _BY_KEY.get((props or {}).get('tol_block'))
    return found[2] if found else 'From the process note'


def numbers(doc):
    """The numbers of the block in force, for the boxes on the Sheet tab: {'rows': [[row, the standard one, the one in force]],
    'xy': the same for a 3D print's width and length or None, 'angle': [standard, in force] or None, 'harness': rows or None,
    'changed': whether any is the drawing's own}. None when the block has none to change."""
    from .annotate import _tier_pattern, block_angle, block_tiers, tol_units_mismatch, units_key
    from .builddir import columns
    from .model import process_open, props_with_process
    props = props_with_process(doc)
    if _as_modeled(doc) or not props.get('units') or props.get('tol') or (process_open(props) and not picked(props)):
        return None
    inch, plain = units_key(props['units']) == 'in', dict(props, **_CLEAR)
    if tol_units_mismatch(props):           # typed in the other unit: those numbers mean nothing here
        props = plain
    if P.kind(words(props)) == 'harness' and not props.get('tol_tiers'):
        bands = P.harness_bands(inch)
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
    if _as_modeled(doc):
        raise ValueError(AS_MODELED)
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


def _as_modeled(doc):
    from .sheetmetal import block_facts
    return bool((block_facts(doc.properties) or {}).get('override'))


def _text(doc, **change):
    from .annotate import block_text
    from .model import props_with_process
    return block_text(dict(props_with_process(doc), **change))


def summary(doc):
    """What the Sheet tab shows: every block with the text it would print on this drawing, the one in force and its numbers."""
    from .model import resolved_title
    own = any(doc.properties.get(k) not in (None, '', []) for k in ('tol', 'tol_tiers', 'tol_angle', 'tol_harness'))
    now = OWN if own else doc.properties['tol_block'] if picked(doc.properties) else ''
    rows = [['', '', 'From the process note', _text(doc, tol_block=None, **_CLEAR)]] + [
        [c[0], c[1], c[2], _text(doc, tol_block=c[0], **_CLEAR)] for c in CHOICES]
    if own:
        rows.insert(0, [OWN, '', 'Typed for this drawing' if doc.properties.get('tol') else 'Changed here: %s' % _label(doc.properties), ''])
    if doc.sheets:                      # the one in force reads as the sheet does, also when a saved drawing keeps its words (ADR-330)
        prints = resolved_title(doc, doc.sheets[0], 1, len(doc.sheets)).get('tol') or ''
        next(r for r in rows if r[0] == now)[3] = prints
    return {'now': now, 'choices': rows, 'locked': AS_MODELED if _as_modeled(doc) else '', 'numbers': numbers(doc), 'block': _label(doc.properties)}
