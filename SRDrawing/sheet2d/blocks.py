"""The tolerance blocks (ADR-393). A block is one record: what it is called, which ways of making a part it is for, and its numbers in
inches and in millimetres. The official ones are controlled files in the vault (`standards`). `built_in` is the start every SR Tools
has for when the vault never answered on this PC; its numbers are those of `processes`, and what was loaded into the vault as Rev A.

A block:
  key, name, group, order      the pick list on the Sheet tab
  process                      keys of `processes.PROCESSES` it is for
  words                        other words in a process note that mean it, for a way of making no SR Tools knows by itself
  material                     '' for any, 'soft' (plastic, wood) or 'nylon'
  thick                        None, or {'in': limit in inches, 'over': the block is for thicker ones, 'limit': the limit itself is its own}
  in, mm                       its three rows (.X .XX .XXX; X X.X X.XX), None when it has none; of a 3D print: width and length
  in_height, mm_height         a 3D print's height; None when it holds the same in every direction, and for any other
  percent                      None, or the percent of a size it may be off when that is more than the row (a 3D print)
  angle, angle_long            degrees; the second for a bend longer than 24 in, None when it makes no difference
  lines                        None, or {'in': [text], 'mm': [text]}: lines of its own under the rows
  harness                      None, or {'in': [[up to, plus]], 'mm': ...}: wire length, plus only; the last, up to None, in percent
  adds                         True: never a block by itself, only its lines come under the block of the part
  rev                          the vault's rev letter; not there on a built-in one
Plain Python: no Fusion and no OCP."""
import functools
import math
import re

from . import processes as P

_THIN, _THICK = 1.0, 25.4      # mm: a cut on either side of every limit in P.THICK_CUT
# (key, group, what the engineer reads, process words, material words, thickness of the cut). The words are what `processes` reads.
CHOICES = (
    ('general', 'General', 'No process named', '', '', None),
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
    ('mjf', '3D printed', 'MJF, any material', 'MJF', '', None),
    ('sls_nylon', '3D printed', 'SLS, nylon', 'SLS', 'NYLON', None),
    ('sls', '3D printed', 'SLS, another material', 'SLS', '', None),
    ('sla', '3D printed', 'SLA', 'SLA', '', None),
    ('fdm', '3D printed', 'FDM', 'FDM', '', None),
    ('printed_nylon', '3D printed', 'Nylon, no method named', '3D PRINTED', 'NYLON', None),
    ('printed', '3D printed', 'Another material, no method named', '3D PRINTED', '', None),
    ('pcb', 'Electrical', 'Circuit board, assembled', 'PCB', '', None),
    ('harness', 'Electrical', 'Wire harness', 'WIRE HARNESS', '', None),
)
SEED_WORDS = {c[0]: c[3] for c in CHOICES}
_ALSO = {'mill': ['mill', 'turn'], 'laser': ['laser', 'co2_laser']}         # made the same way, so one block
GENERAL, ENGRAVED = 'general', 'engraved'
KINDS = ('in', 'mm')
MATERIALS = ('', 'soft', 'nylon')
DEFAULT_ANGLE, KEY = 1.0, re.compile(r'^[a-z][a-z0-9_]{1,39}$')
ROWS = {'in': ('.X', '.XX', '.XXX'), 'mm': ('X', 'X.X', 'X.XX')}


def _record(key, group, name, **values):
    return dict({'key': key, 'name': name, 'group': group, 'order': 0, 'process': [], 'words': [], 'material': '', 'thick': None,
                 'in': None, 'mm': None, 'in_height': None, 'mm_height': None, 'percent': None, 'angle': DEFAULT_ANGLE, 'angle_long': None, 'lines': None,
                 'harness': None, 'adds': False}, **values)


@functools.lru_cache(maxsize=None)
def built_in():
    """{key: block} as this SR Tools brings them. Never change one: make a new dict."""
    out = {}
    for order, (key, group, name, note, material, t_mm) in enumerate(CHOICES):
        process = [k for named in P.keys(note) for k in _ALSO.get(named, [named])] or ['generic']
        block = _record(key, group, name, order=order, process=process, material={'PLASTIC': 'soft', 'NYLON': 'nylon'}.get(material, ''))
        if P.kind(note) == 'harness':
            block['harness'] = {u: [[up, plus] for up, plus in _bands(u == 'in')] for u in KINDS}
        else:
            block.update({'in': list(P.dec_rows(note, material, t_mm, 'xy')), 'mm': list(P.mm_rows(note, material, t_mm, 'xy'))})
            block['percent'] = P.percent([(note, material)]) or None
            if P.two_columns(note):
                block.update(in_height=list(P.dec_rows(note, material, t_mm)), mm_height=list(P.mm_rows(note, material, t_mm)))
        if t_mm is not None:
            limit, counts, _rows = P.THICK_CUT[process[0]]
            over = t_mm == _THICK
            block['thick'] = {'in': limit, 'over': over, 'limit': counts == over}
        if 'press_brake' in process:
            block['angle_long'] = P.ANGLE_TOL_LONG
        if 'brake_die' in process:
            block['lines'] = {u: [P.ground_row(u == 'in')] for u in KINDS}
        out[key] = block
    out[ENGRAVED] = _record(ENGRAVED, 'Added under any block', 'Engraved marks', order=len(CHOICES), process=['laser_engrave'], adds=True, angle=None,
                            lines={u: [P.engraved_row(u == 'in')] for u in KINDS})
    return out


def _bands(inch):
    i = 0 if inch else 1
    return [(up[i] if up else None, plus[i]) for up, plus in P.HARNESS_LEN]


def table(props=None):
    """{key: block} for a drawing: the ones it was made with first, then the vault's, then the built-in ones (ADR-393)."""
    from . import standards
    out = dict(built_in())
    for key, block in standards.blocks().items():
        if block.get('retired'):
            out.pop(key, None)
        else:
            out[key] = block
    out.update((props or {}).get('tol_blocks') or {})
    out.setdefault(GENERAL, built_in()[GENERAL])
    return dict(sorted(out.items(), key=lambda kv: (kv[1].get('order', 0), kv[0])))


def _fits(block, t_mm):
    """Whether a cut this thick is the block's. No thickness known counts as thin."""
    thick = block.get('thick')
    if not thick:
        return True
    at = float(thick['in']) * 25.4
    if t_mm is None:
        over = False
    elif abs(t_mm - at) <= 1e-6:
        return bool(thick['limit'])
    else:
        over = t_mm > at
    return over == bool(thick['over'])


def _phrase(words):
    return re.compile(r'(?<![A-Za-z0-9])%s(?![A-Za-z0-9])' % r'[\s_-]+'.join(re.escape(w) for w in re.split(r'[\s_-]+', words.strip())), re.I)


def _said(note, have):
    """([blocks a note names in words of their own], the rest of the note), the longest words first."""
    found, rest = [], str(note or '')
    for words, block in sorted(((w, b) for b in have.values() for w in b.get('words') or []), key=lambda r: -len(r[0])):
        if _phrase(words).search(rest):
            found.append(block)
            rest = _phrase(words).sub(' ', rest)
    return found, rest


def auto(note, material=None, t_mm=None, props=None):
    """The blocks a process note stands for, one per process it names; the general one when it names none. A harness is its own."""
    have = table(props)
    found, rest = _said(note, have)
    named, kind = P.keys(rest), P.kind(rest)
    main = [b for b in have.values() if not b['adds']]
    if kind == 'harness' and not found:
        return [next((b for b in main if b['harness']), built_in()['harness'])]
    prints = P.print_keys(rest)
    nylon = bool(P._NYLON.search('%s %s' % (material or '', note or '')))
    soft = P.is_soft(material) and kind in ('machined', 'generic', '')       # machined plastic and wood hold looser than metal
    wants = ['nylon'] * nylon + ['soft'] * soft + ['']

    def best(key):
        rows = [b for b in main if key in b['process'] and not b['harness'] and _fits(b, t_mm)]
        return next((b for want in wants for b in rows if b['material'] == want), None)
    for key in named:
        if key in P.PRINT_Z and key not in prints or key == 'brake_die' and not P.is_brake_die(rest):
            continue
        found.append(best(key))
    found = [b for b in found if b] or [have[GENERAL]]
    if soft and (named or rest == str(note or '')):
        found.append(best('mill'))
    return list({b['key']: b for b in found if b}.values())


def of_parts(parts, props=None, guess=True):
    """The blocks of an assembly's made parts: it never asks for more than a part in it holds (handbuilt-cad DRAWING-RULES 58e, ADR-395).
    parts: [(process words or None, material)]. A cut counts as thick, because a parts list gives no thickness. guess: a part nobody
    said how it is made counts as bent sheet metal; without it such a part sets nothing (the engineer picked the block)."""
    found = [b for note, material in parts or () if note or guess for b in auto(note or P.ASM_UNKNOWN, material, 1000.0, props)]
    return list({b['key']: b for b in found if not b['harness']}.values())


def percent_lines(blocks):
    """[the line under a 3D print's rows, for a size so large that a percent of it is more], the loosest of these blocks (ADR-395)."""
    most = max([b.get('percent') or 0 for b in blocks], default=0)
    return ['OR \u00b1%g%% OF SIZE IF LARGER' % most] if most else []


def added(note, props=None):
    """The blocks that only add their lines, for what the note names besides (engraved marks)."""
    have = table(props)
    found, rest = _said(note, {k: b for k, b in have.items() if b['adds']})
    named = P.keys(rest)
    return list({b['key']: b for b in found + [b for b in have.values() if b['adds'] and set(named) & set(b['process'])]}.values())


def rows(blocks, inch, height=True):
    """The three values these blocks print together: the loosest of each row, so no step is held tighter than it can make. None when
    none of them has rows. height: a 3D print's height (the looser, right for any size); else its width and length."""
    unit = 'in' if inch else 'mm'
    have = [(height and b.get(unit + '_height')) or b.get(unit) for b in blocks]
    have = [r for r in have if r]
    return [max(r[i] for r in have) for i in range(3)] if have else None


def angle(blocks, long_bend=False):
    """The angle tolerance in degrees, the loosest of these blocks."""
    out = [b['angle'] for b in blocks if b.get('angle')] or [DEFAULT_ANGLE]
    if long_bend:
        out += [b['angle_long'] for b in blocks if b.get('angle_long')] or [P.ANGLE_TOL_LONG]
    return max(out)


def lines(blocks, inch):
    return list(dict.fromkeys(t for b in blocks for t in (b.get('lines') or {}).get('in' if inch else 'mm') or []))


def harness_of(blocks):
    return next((b for b in blocks or [] if b.get('harness')), None)


def harness_bands(block, inch):
    """[(its length, the plus allowed, True for a percentage)] of a harness block, shortest first."""
    bands, out, last = block['harness']['in' if inch else 'mm'], [], 0
    for up, plus in bands:
        out.append(('TO %g' % up if up else 'OVER %g' % last, plus, not up))
        last = up or last
    return out


def harness_rows(block, inch, own=None):
    """The rows of a harness block, title first: wire length plus only by length, places along a run half of it each way. own: the
    amounts of this drawing's own, one for each band (ADR-392)."""
    bands = harness_bands(block, inch)
    said = ['%s +%g%s' % (name, value, '%' if part else '') for (name, _std, part), value in zip(bands, own or [b[1] for b in bands])]
    return ['HARNESS TOLERANCES:', '  LENGTH (NEVER SHORT): ' + '  '.join(said[:2])] + \
        ['    ' + '  '.join(said[i:i + 3]) for i in range(2, len(said), 3)] + ['  POSITIONS: \u00b1 HALF THE LENGTH TOLERANCE']


# ---- what an app owner types (ADR-393) ----
def _numbers(values, what, count=3):
    try:
        out = [float(str(v).strip()) for v in values]
    except (TypeError, ValueError):
        raise ValueError('%s: type a number in every box' % what) from None
    if len(out) != count or not all(math.isfinite(v) and v > 0 for v in out):
        raise ValueError('%s: every box needs a number over 0' % what)
    return out


def clean(data):
    """A block as typed or as the vault sent it, every field checked; ValueError in plain words."""
    if not isinstance(data, dict):
        raise ValueError('this is not a tolerance block')
    key, name = str(data.get('key') or ''), ' '.join(str(data.get('name') or '').split())
    if not KEY.match(key):
        raise ValueError('the block has no usable short name')
    if not name:
        raise ValueError('Name: say what the block is for')
    out = _record(key, ' '.join(str(data.get('group') or '').split()) or 'General', name[:80], order=int(data.get('order') or 0), adds=bool(data.get('adds')))
    out['process'] = [k for k in dict.fromkeys(data.get('process') or []) if k in P.PROCESSES]
    out['words'] = list(dict.fromkeys(w for w in (' '.join(str(w).upper().split()) for w in data.get('words') or []) if w))
    out['material'] = data.get('material') or ''
    if out['material'] not in MATERIALS:
        raise ValueError('Material: any, plastic or wood, or nylon')
    thick = data.get('thick')
    if thick:
        out['thick'] = {'in': _numbers([thick.get('in')], 'Thickness limit', 1)[0], 'over': bool(thick.get('over')), 'limit': bool(thick.get('limit'))}
    texts = data.get('lines') or {}
    texts = {u: [t for t in (' '.join(str(t).split()).upper() for t in texts.get(u) or []) if t] for u in KINDS}
    if len(texts['in']) != len(texts['mm']):
        raise ValueError('Lines of its own: give each in inches and in millimeters')
    out['lines'] = texts if texts['in'] else None
    if out['adds']:
        if not out['lines']:
            raise ValueError('Lines of its own: this block is only its lines, so it needs one')
        out['angle'] = None
    elif data.get('harness'):
        out['harness'] = {u: _clean_bands((data['harness'] or {}).get(u), u) for u in KINDS}
        if len(out['harness']['in']) != len(out['harness']['mm']):
            raise ValueError('Wire length: the same number of rows in inches and in millimeters')
    else:
        high = bool(data.get('in_height') or data.get('mm_height'))
        for unit in KINDS:
            said = 'inches' if unit == 'in' else 'millimeters'
            out[unit] = _numbers(data.get(unit) or (), 'Values in %s' % said)
            if high:
                out[unit + '_height'] = _numbers(data.get(unit + '_height') or (), 'Height in %s' % said)
        if data.get('percent') not in (None, ''):
            out['percent'] = _numbers([data['percent']], 'Percent of a large size', 1)[0]
            if out['percent'] > 100:
                raise ValueError('Percent of a large size: 100 at most')
    if not out['adds']:
        out['angle'] = _numbers([data.get('angle') or DEFAULT_ANGLE], 'Angle', 1)[0]
        if data.get('angle_long') not in (None, ''):
            out['angle_long'] = _numbers([data['angle_long']], 'Angle of a long bend', 1)[0]
        if max(out['angle'], out['angle_long'] or 0) > 180:
            raise ValueError('Angle: in degrees, 180 at most')
    if data.get('rev'):
        out['rev'] = str(data['rev'])
    if data.get('retired'):
        out['retired'] = True
    return out


def _clean_bands(bands, unit):
    bands = [list(b) for b in bands or []]
    what = 'Wire length in %s' % ('inches' if unit == 'in' else 'millimeters')
    if len(bands) < 2 or any(len(b) != 2 for b in bands) or bands[-1][0] not in (None, ''):
        raise ValueError('%s: at least one length, and a last row for all longer wires' % what)
    ups = _numbers([b[0] for b in bands[:-1]], what, len(bands) - 1)
    if ups != sorted(set(ups)):
        raise ValueError('%s: each length longer than the one before' % what)
    return [[up, plus] for up, plus in zip(ups + [None], _numbers([b[1] for b in bands], what, len(bands)))]


def doubts(block, others):
    """What an owner should look at before submitting a block: [(text, True when it stops the submit)]."""
    from .annotate import sample_text
    from .canvas import tol_lines, tol_max_lines
    out = []
    for other in others:
        if other['key'] == block['key'] or other.get('retired') or bool(other['adds']) != bool(block['adds']):
            continue
        same = [w for w in block['words'] if w in other['words']]
        if same:
            out.append(('"%s" already means the block %s: two blocks cannot share words' % (same[0], other['name']), True))
        shared = [k for k in block['process'] if k in other['process']]
        if shared and block['material'] == other['material'] and _overlap(block['thick'], other['thick']):
            out.append(('%s already has this process, material and thickness: a drawing could not tell which to take' % other['name'], True))
    if block['key'] != GENERAL and not block['process'] and not block['words']:
        out.append(('No words in a process note mean this block: engineers must pick it from the list', False))
    for unit in KINDS:
        for part in (unit, unit + '_height'):
            have = block.get(part)
            if have and have != sorted(have, reverse=True):
                out.append(('%s: a row with more decimals has a wider tolerance than the one above it' % ('Inches' if unit == 'in' else 'Millimeters'), False))
        if len(tol_lines(sample_text(block, unit))) > tol_max_lines():
            out.append(('The block is too wide or too long for its box in %s: shorten its lines' % ('inches' if unit == 'in' else 'millimeters'), True))
    for part in ('', '_height'):
        inch, mm = block.get('in' + part), block.get('mm' + part)
        for i in (1, 2) if inch and mm else ():
            if abs(inch[i] * 25.4 - mm[i]) > 0.15 * mm[i]:
                out.append(('%s is %.2f mm and the millimeter row says %g: meant to differ?' % (('%.3f' % inch[i]).lstrip('0'), inch[i] * 25.4, mm[i]), False))
    return list(dict.fromkeys(out))


def _overlap(a, b):
    return not a or not b or bool(a['over']) == bool(b['over']) or a['in'] != b['in']
