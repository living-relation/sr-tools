"""The tolerance block the engineer picks for a drawing (ADR-388). Without a pick the block follows the process note, as before.
A pick names a way of making a part and what of; its rows are those `processes` gives for that, so a value lives in one table only
and a pick takes a new value with it. The model's own facts stay: its unit, and the wider angle of a long bend.

Property: `tol_block`, a key of CHOICES. Plain Python: no Fusion and no OCP."""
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
    doc.properties.update(tol=None, tol_tiers=None, tol_angle=None)
    doc.properties.pop('tol_block', None)
    if key:
        doc.properties['tol_block'] = key
    return {'block': key, 'text': _text(doc)}


def _as_modeled(doc):
    from .sheetmetal import block_facts
    return bool((block_facts(doc.properties) or {}).get('override'))


def _text(doc, **change):
    from .annotate import block_text
    from .model import props_with_process
    return block_text(dict(props_with_process(doc), **change))


def summary(doc):
    """What the Sheet tab shows: every block with the text it would print on this drawing, and the one in force."""
    from .model import resolved_title
    own = bool(doc.properties.get('tol') or doc.properties.get('tol_tiers'))
    now = OWN if own else doc.properties['tol_block'] if picked(doc.properties) else ''
    clear = {'tol': None, 'tol_tiers': None, 'tol_angle': None}
    rows = [['', '', 'From the process note', _text(doc, tol_block=None, **clear)]] + [
        [c[0], c[1], c[2], _text(doc, tol_block=c[0], **clear)] for c in CHOICES]
    if own:
        rows.insert(0, [OWN, '', 'Typed for this drawing', ''])
    if doc.sheets:                      # the one in force reads as the sheet does, also when a saved drawing keeps its words (ADR-330)
        prints = resolved_title(doc, doc.sheets[0], 1, len(doc.sheets)).get('tol') or ''
        next(r for r in rows if r[0] == now)[3] = prints
    return {'now': now, 'choices': rows, 'locked': AS_MODELED if _as_modeled(doc) else ''}
