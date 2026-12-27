"""Geometric tolerance frames, datum symbols and surface finish symbols (ADR-381, Daniel 2026-12-07, backlog R4a).

One sheet element, `gdt`, whose `what` is 'frame', 'datum' or 'finish'. The engineer types everything on it; nothing here is
worked out, suggested or filled in. The commands refuse only what ASME Y14.5-2018 gives no meaning to, such as a flatness
tolerance with a datum.

Shapes and sizes, h being the letter height: ASME Y14.5's symbol table as printed in Goodheart-Willcox "Drafting Symbols" (frame
2h high; datum box 2h with a triangle h high) and ASME Y14.36's in Machinery's Handbook (legs at 60 degrees, 1.5h and 3h high).
Concentricity and symmetry are not offered: the 2018 edition took them out, and the title block names that edition.

A frame and a finish symbol hang on the bent leader of every annotation (ADR-354). A datum's triangle sits flat on its edge, so its
line leaves square to the edge and turns once where the box is not straight ahead. Plain Python: no Fusion and no OCP."""
import math
import re

from .annotate import units_key
from .canvas import DIM_TEXT_H as TEXT_H, Sheet, leader
from .font import text_width_mm

WHATS = {'frame': 'Geometric tolerance', 'datum': 'Datum symbol', 'finish': 'Surface finish symbol'}
CHARS = {'position': 'Position', 'flatness': 'Flatness', 'straightness': 'Straightness', 'circularity': 'Circularity',
         'cylindricity': 'Cylindricity', 'perpendicularity': 'Perpendicularity', 'parallelism': 'Parallelism',
         'angularity': 'Angularity', 'profile_line': 'Profile of a line', 'profile_surface': 'Profile of a surface',
         'runout': 'Circular runout', 'total_runout': 'Total runout'}
FORM = ('flatness', 'straightness', 'circularity', 'cylindricity')
TILT = ('perpendicularity', 'parallelism', 'angularity')
PROFILE = ('profile_line', 'profile_surface')
RUNOUT = ('runout', 'total_runout')
ROUND_ZONE = ('position', 'straightness') + TILT                # what can have a diameter zone
SIZED = ('position', 'straightness', 'flatness') + TILT         # what can say (M) or (L)
AROUND = {'': 'No', 'around': 'All around', 'over': 'All over'}
FINISHES = {'machined': 'Machining required', 'basic': 'Any process', 'not_machined': 'No machining allowed'}
LAYS = {'': 'None', '=': '= parallel', '⊥': '⊥ perpendicular', 'X': 'X crossed', 'M': 'M many directions', 'C': 'C circular',
        'R': 'R radial', 'P': 'P no direction'}
NOT_LETTERS = 'IOQ'             # ASME Y14.5: these read as numbers
H = TEXT_H
FRAME_H = 2 * H
PAD = 0.5 * H
SEAT = 2.5                      # a finish symbol put this near its tip, mm, stands on the edge itself
LINE = 'dim'
_NUMBER = re.compile(r'^(\d+\.?\d*|\.\d+)$')
_LETTERS = re.compile(r'^[A-Z]{1,2}$')
_TAN60 = math.sqrt(3.0)


# ---------------------------------------------------------------- what the engineer typed, checked
def _text(v, what, most=40):
    v = ' '.join(str(v or '').split())
    if len(v) > most:
        raise ValueError('%s is at most %d characters' % (what, most))
    return v


def _number(v, what, inch, zero=False):
    """The number as typed, with the leading zero the drawing's units ask for (.005 in, 0.1 mm)."""
    v = str(v if v is not None else '').strip()
    if not v:
        return ''
    if not _NUMBER.match(v) or not zero and float(v) == 0:
        raise ValueError('%s is a number over 0' % what)
    if inch:
        return v.lstrip('0') if v.startswith('0.') else v
    return '0' + v if v.startswith('.') else v


def _letter(v):
    v = str(v or '').strip().upper()
    if not _LETTERS.match(v) or any(c in NOT_LETTERS for c in v):
        raise ValueError('a datum letter is A to Z without I, O and Q')
    return v


def _datum_ref(ref):
    ref = ref if isinstance(ref, dict) else {'letter': ref}
    letters = [_letter(part) for part in str(ref.get('letter') or '').split('-')]
    if len(letters) > 2:
        raise ValueError('a common datum is two letters, such as A-B')
    if ref.get('mod') not in (None, '', 'M', 'L'):
        raise ValueError('a datum takes M, L or nothing')
    return {'letter': '-'.join(letters), 'mod': ref.get('mod') or ''}


def _row(row, inch):
    char = row.get('char')
    if char not in CHARS:
        raise ValueError('the tolerance is one of: %s' % ', '.join(CHARS))
    name = CHARS[char]
    out = {'char': char, 'tol': _number(row.get('tol'), 'the tolerance', inch), 'dia': bool(row.get('dia')), 'mod': row.get('mod') or '',
           'free': bool(row.get('free')), 'tangent': bool(row.get('tangent')),
           'projected': _number(row.get('projected'), 'the projected height', inch),
           'unequal': _number(row.get('unequal'), 'the unequal amount', inch, zero=True),
           'datums': [_datum_ref(d) for d in row.get('datums') or [] if (d.get('letter') if isinstance(d, dict) else d)]}
    if not out['tol']:
        raise ValueError('a tolerance frame needs its tolerance')
    letters = [d['letter'] for d in out['datums']]
    for wrong, why in (
            (out['mod'] not in ('', 'M', 'L'), 'a tolerance takes M, L or nothing'),
            (len(letters) > 3, 'a frame has three datums at most'),
            (len(set(letters)) < len(letters), 'each datum stands in a frame once'),
            (char in FORM and letters, '%s has no datum' % name),
            (char in TILT + RUNOUT and not letters, '%s needs a datum' % name),
            (out['dia'] and char not in ROUND_ZONE, '%s has no diameter sign' % name),
            (out['mod'] and char not in SIZED, '%s takes no M or L' % name),
            (char in RUNOUT and any(d['mod'] for d in out['datums']), 'a runout datum takes no M or L'),
            (out['projected'] and char not in ('position',) + TILT, '%s has no projected zone' % name),
            (out['unequal'] and char not in PROFILE, 'only a profile can be unequal')):
        if wrong:
            raise ValueError(why)
    return out


def clean(args, props, old=None):
    """The checked fields of a symbol from command args; `old`: the element that is changed."""
    what = args.get('what') or (old or {}).get('what')
    if what not in WHATS:
        raise ValueError('what is one of: %s' % ', '.join(WHATS))
    if old and old.get('what') != what:
        raise ValueError('a symbol keeps its kind: delete it and place the other one')
    units = units_key(props.get('units') or 'mm')
    out = {'what': what}
    if what == 'frame':
        if 'rows' in args:
            rows = [_row(r, units == 'in') for r in args['rows'] or []]
            if not 1 <= len(rows) <= 2:
                raise ValueError('a frame has one or two rows')
            out.update(rows=rows, units=units)
        rows = out.get('rows') or (old or {}).get('rows') or []
        out['composite'] = bool(args.get('composite', (old or {}).get('composite')))
        if out['composite'] and (len(rows) != 2 or rows[0]['char'] != rows[1]['char'] or rows[0]['char'] not in ('position',) + PROFILE):
            raise ValueError('a composite frame has two rows of position or of the same profile')
        for key, name in (('above', 'the text above'), ('below', 'the text below')):
            if key in args:
                out[key] = _text(args[key], name)
    elif what == 'datum':
        if 'letter' in args:
            out['letter'] = _letter(args['letter'])
    else:
        if 'finish' in args:
            if args['finish'] not in FINISHES:
                raise ValueError('the finish symbol is one of: %s' % ', '.join(FINISHES))
            out['finish'] = args['finish']
        if 'lay' in args:
            if (args['lay'] or '') not in LAYS:
                raise ValueError('the lay is one of: %s' % ' '.join(k for k in LAYS if k))
            out['lay'] = args['lay'] or ''
        for key, name in (('ra', 'the roughness'), ('ra_min', 'the smallest roughness'), ('method', 'the process'),
                          ('sampling', 'the sampling length'), ('allowance', 'the material to remove')):
            if key in args:
                out[key] = _text(args[key], name, 24)
        new = dict(old or {}, **out)
        if new.get('ra_min') and not new.get('ra'):
            raise ValueError('give the largest roughness too')
        if new.get('allowance') and new.get('finish') == 'not_machined':
            raise ValueError('nothing is removed where no machining is allowed')
    if 'around' in args and what != 'datum':
        if (args['around'] or '') not in AROUND:
            raise ValueError('around is one of: around, over or nothing')
        out['around'] = args['around'] or ''
    return out


# ---------------------------------------------------------------- shapes, each drawn with its own zero point
def _circle_letter(sh, x, y, letter):
    sh.circle((x + 0.75 * H, y), 0.75 * H, LINE)
    sh.txt(x + 0.75 * H, y, letter, h=0.8 * H)
    return x + 1.5 * H


SYMBOL_W = {'position': 1.5, 'flatness': 1.5 + 1 / _TAN60, 'straightness': 2, 'circularity': 1.5, 'cylindricity': 1 / math.sin(math.pi / 3) + 1.5 / _TAN60,
            'perpendicularity': 2, 'parallelism': 0.6 + 1.5 / _TAN60, 'angularity': 1.5, 'profile_line': 2, 'profile_surface': 2,
            'runout': 1.5, 'total_runout': 2.6}         # in letter heights


def draw_char(sh, char, x, y):
    """One geometric characteristic with its middle at (x, y)."""
    w = SYMBOL_W[char] * H
    left = x - w / 2
    if char == 'straightness':
        sh.line((left, y), (left + w, y), LINE)
    elif char == 'flatness':
        lean = H / _TAN60
        sh.pl([(left, y - H / 2), (left + 1.5 * H, y - H / 2), (left + 1.5 * H + lean, y + H / 2), (left + lean, y + H / 2)], LINE, closed=True)
    elif char in ('circularity', 'cylindricity', 'position'):
        r = 0.75 * H if char == 'circularity' else 0.5 * H
        sh.circle((x, y), r, LINE)
        if char == 'position':
            sh.line((x - 0.75 * H, y), (x + 0.75 * H, y), LINE)
            sh.line((x, y - 0.75 * H), (x, y + 0.75 * H), LINE)
        elif char == 'cylindricity':
            off, lean = r / math.sin(math.pi / 3), 0.75 * H / _TAN60       # the two lines touch the circle
            for s in (-1, 1):
                sh.line((x + s * off - lean, y - 0.75 * H), (x + s * off + lean, y + 0.75 * H), LINE)
    elif char in PROFILE:
        arc = [(x + H * math.cos(math.pi * i / 24), y - H / 2 + H * math.sin(math.pi * i / 24)) for i in range(25)]
        sh.pl(arc, LINE, closed=char == 'profile_surface')
    elif char == 'parallelism':
        lean = 1.5 * H / _TAN60
        for dx in (0.0, 0.6 * H):
            sh.line((left + dx, y - 0.75 * H), (left + dx + lean, y + 0.75 * H), LINE)
    elif char == 'perpendicularity':
        sh.line((left, y - 0.75 * H), (left + w, y - 0.75 * H), LINE)
        sh.line((x, y - 0.75 * H), (x, y + 0.75 * H), LINE)
    elif char == 'angularity':
        rise = 1.5 * H * math.tan(math.pi / 6)
        sh.pl([(left + w, y + rise / 2), (left, y - rise / 2), (left + w, y - rise / 2)], LINE)
    else:
        for dx in (0.0, 1.1 * H)[:2 if char == 'total_runout' else 1]:
            tip = (left + dx + 1.5 * H, y + 0.75 * H)
            c = math.sqrt(0.5)
            back = (tip[0] - 0.8 * H * c, tip[1] - 0.8 * H * c)
            sh.line((left + dx, y - 0.75 * H), back, LINE)
            sh.tri([tip, (back[0] - 0.3 * H * c, back[1] + 0.3 * H * c), (back[0] + 0.3 * H * c, back[1] - 0.3 * H * c)])
        if char == 'total_runout':
            sh.line((left, y - 0.75 * H), (left + 1.1 * H, y - 0.75 * H), LINE)


def value(text, el, props):
    """A typed number in the drawing's units: as typed, or changed over when the drawing's units changed since."""
    now, was = units_key(props.get('units') or 'mm'), el.get('units')
    if not text or not was or was == now:
        return text
    out = ('%.4f' % (float(text) / 25.4) if now == 'in' else '%.3f' % (float(text) * 25.4)).rstrip('0').rstrip('.') or '0'
    return _number(out, 'the number', now == 'in', zero=True)


def _cell(sh, x, y, parts, least=0.0):
    """One box of a frame from x on, its middle at height y: words, ('o', letter) in a circle. Returns its right side."""
    gap = 0.25 * H
    wide = sum(1.5 * H if isinstance(p, tuple) else text_width_mm(p, H) for p in parts) + gap * (len(parts) - 1)
    w = max(wide + 2 * PAD, least)
    at = x + (w - wide) / 2
    for p in parts:
        if isinstance(p, tuple):
            at = _circle_letter(sh, at, y, p[1]) + gap
        else:
            sh.txt(at, y, p, h=H, ha='left')
            at += text_width_mm(p, H) + gap
    sh.pl([(x, y - H), (x + w, y - H), (x + w, y + H), (x, y + H)], LINE, closed=True)
    return x + w


def _draw_frame(sh, el, props):
    """The frame with the middle of its first row's left side at 0, 0."""
    rows, shared = el.get('rows') or [], el.get('composite')
    wide = max(SYMBOL_W[r['char']] for r in rows) * H + 2 * PAD
    wide = max(wide, FRAME_H)
    for i, row in enumerate(rows):
        y = -i * FRAME_H
        if not (shared and i):
            deep = FRAME_H * (len(rows) if shared else 1)
            sh.pl([(0, y + H), (wide, y + H), (wide, y + H - deep), (0, y + H - deep)], LINE, closed=True)
            draw_char(sh, row['char'], wide / 2, y + H - deep / 2)
        parts = [('Ø' if row.get('dia') else '') + value(row['tol'], el, props)]
        parts += [('o', row['mod'])] if row.get('mod') else []
        parts += [('o', 'U'), value(row['unequal'], el, props)] if row.get('unequal') else []
        parts += [('o', 'T')] if row.get('tangent') else []
        parts += [('o', 'F')] if row.get('free') else []
        parts += [('o', 'P'), value(row['projected'], el, props)] if row.get('projected') else []
        x = _cell(sh, wide, y, parts)
        for d in row.get('datums') or []:
            x = _cell(sh, x, y, [d['letter']] + ([('o', d['mod'])] if d.get('mod') else []), FRAME_H)
    if el.get('above'):
        sh.txt(0, H + 0.4 * H, el['above'], h=H, ha='left', va='bottom')
    if el.get('below'):
        sh.txt(0, H - len(rows) * FRAME_H - 0.4 * H, el['below'], h=H, ha='left', va='top')


def _draw_finish(sh, el):
    """The finish symbol with the point of its V at 0, 0."""
    low, high = 1.5 * H, 3 * H
    a, b = (-low / _TAN60, low), (high / _TAN60, high)
    kind = el.get('finish') or 'basic'
    sh.pl([a, (0, 0), b], LINE)
    if kind == 'machined':
        sh.line(a, (low / _TAN60, low), LINE)
    elif kind == 'not_machined':
        sh.circle((0, low * 2 / 3), low / 3, LINE)         # touches both legs and the height of the short one
    gap = 0.3 * H
    top = low + gap
    for text in (el.get('ra_min'), el.get('ra')):               # the largest over the smallest, left of the long leg
        if text:
            sh.txt(top / _TAN60 - gap - (0.65 * H if el.get('around') and top + H > high - 0.65 * H else 0.0), top, text, h=H, ha='right', va='bottom')
            top += 1.3 * H
    if el.get('allowance'):
        sh.txt(a[0] - gap, gap, el['allowance'], h=H, ha='right', va='bottom')
    method, sampling = el.get('method') or '', el.get('sampling') or ''
    if method or sampling or el.get('lay') or el.get('around'):
        end = b[0] + max([1.5 * H] + [text_width_mm(t, H) + 2 * gap for t in (method, sampling) if t])
        sh.line(b, (end, high), LINE)
        if method:
            sh.txt(b[0] + gap, high + gap, method, h=H, ha='left', va='bottom')
        if sampling:
            sh.txt(b[0] + gap, high - gap, sampling, h=H, ha='left', va='top')
    if el.get('lay'):
        sh.txt(low / _TAN60 + gap, gap, el['lay'], h=H, ha='left', va='bottom')
    if el.get('around'):
        for r in (0.4 * H, 0.65 * H)[:2 if el['around'] == 'over' else 1]:
            sh.circle(b, r, LINE)


def _datum_w(el):
    return max(FRAME_H, text_width_mm(el.get('letter') or '', H) + 2 * PAD)


def body(el, props):
    """A Sheet with the symbol alone, no leader, at its place."""
    sh = Sheet()
    if el['what'] == 'frame':
        _draw_frame(sh, el, props)
    elif el['what'] == 'datum':
        _cell(sh, -_datum_w(el) / 2, 0.0, [el.get('letter') or ''], FRAME_H)
    else:
        _draw_finish(sh, el)
    x, y = float(el['x']), float(el['y'])
    sh.items = [(i[0], [(px + x, py + y) for px, py in i[1]]) + tuple(i[2:]) if i[0] in ('pl', 'tri') else
                (i[0], i[1] + x, i[2] + y) + tuple(i[3:]) for i in sh.items]
    return sh


def box(el, props):
    """(x0, y0, x1, y1) of the symbol without its leader."""
    xs, ys = [], []
    for i in body(el, props).items:
        if i[0] == 'tx':
            w, h = text_width_mm(i[3], i[4]), i[4]
            x0 = i[1] - {'left': 0.0, 'center': w / 2, 'right': w}[i[5]]
            y0 = i[2] - {'bottom': 0.0, 'center': h / 2, 'top': h}[i[6]]
            xs += [x0, x0 + w]
            ys += [y0, y0 + h]
        else:
            xs += [p[0] for p in i[1]]
            ys += [p[1] for p in i[1]]
    return min(xs), min(ys), max(xs), max(ys)


def frame_w(el, props):
    """How wide the frame itself is, without the words above and below it."""
    b = box(dict(el, above='', below=''), props)
    return b[2] - b[0]


# ---------------------------------------------------------------- leaders
def has_leader(el):
    return el.get('ax') is not None and el.get('ay') is not None and el['what'] != 'datum' and \
        math.hypot(float(el['ax']) - float(el['x']), float(el['ay']) - float(el['y'])) > 0.5


def leader_path(el, props):
    """[tip, knee, end] of a frame's or a finish symbol's leader (ADR-354), or None."""
    from .leads import on_round
    if not has_leader(el):
        return None
    x, y, ax = float(el['x']), float(el['y']), float(el['ax'])
    if el['what'] == 'frame':
        w = frame_w(el, props)
        return on_round(el, (x, y), 1) if ax < x + w / 2 else on_round(el, (x + w, y), -1)
    return on_round(el, (x, y), 1 if ax <= x else -1)


def _normal(el):
    """The direction square to the edge at a datum's tip, towards its box. With no edge under it: up, down or to a side."""
    ax, ay = float(el['ax']), float(el['ay'])
    dx, dy = float(el['x']) - ax, float(el['y']) - ay
    a, on = (el.get('anchors') or {}).get('a') or {}, el.get('round')
    n = None
    if a.get('kind') == 'edge' and a.get('a') and a.get('b'):
        ex, ey = float(a['b'][0]) - float(a['a'][0]), float(a['b'][1]) - float(a['a'][1])
        n = (-ey, ex)
    elif on:
        n = (ax - float(on[0]), ay - float(on[1]))
    if n is None or math.hypot(*n) < 1e-9:
        n = (0.0, 1.0) if abs(dy) >= abs(dx) else (1.0, 0.0)
    d = math.hypot(*n)
    s = -1.0 if n[0] * dx + n[1] * dy < 0 else 1.0
    return s * n[0] / d, s * n[1] / d


def datum_path(el):
    """(triangle, [the points of the line from the triangle to the box])."""
    x, y, ax, ay = (float(el[k]) for k in ('x', 'y', 'ax', 'ay'))
    nx, ny = _normal(el)
    half = H / _TAN60
    top = (ax + nx * H, ay + ny * H)
    tri = [top, (ax - ny * half, ay + nx * half), (ax + ny * half, ay - nx * half)]
    w = _datum_w(el) / 2
    if abs(ny) >= 0.5:                      # straight on to the height of the box, then level into its side
        run = (y - top[1]) / ny
        turn = (top[0] + nx * run, y)
        if abs(turn[0] - x) <= w:           # under or over the box: into its bottom or top
            run = (y - math.copysign(H, y - top[1]) - top[1]) / ny
            return tri, [top, (top[0] + nx * run, top[1] + ny * run)]
        return tri, [top, turn, (x - math.copysign(w, x - turn[0]), y)]
    run = (x - top[0]) / nx
    turn = (x, top[1] + ny * run)
    if abs(turn[1] - y) <= H:
        run = (x - math.copysign(w, x - top[0]) - top[0]) / nx
        return tri, [top, (top[0] + nx * run, top[1] + ny * run)]
    return tri, [top, turn, (x, y - math.copysign(H, y - turn[1]))]


def settle(el, props, old=None):
    """Where a symbol that was just placed or changed stands: a datum's box lines up with its triangle when nearly straight, a finish
    symbol put on its tip stands on the edge, and a frame that grew keeps the side its leader is on."""
    if el.get('ax') is None:
        return
    x, y, ax, ay = (float(el[k]) for k in ('x', 'y', 'ax', 'ay'))
    if el['what'] == 'datum':
        nx, ny = _normal(el)
        far = (x - ax) * nx + (y - ay) * ny
        off = (x - ax) * ny - (y - ay) * nx
        if far < 3 * H:
            far = 3 * H                     # room for the triangle and some of its line
        if abs(off) < 2 * H:                # a smaller turn reads as a crooked line
            off = 0.0
        el['x'], el['y'] = round(ax + far * nx + off * ny, 4), round(ay + far * ny - off * nx, 4)
    elif el['what'] == 'finish':
        if math.hypot(x - ax, y - ay) <= SEAT:
            el['x'], el['y'] = el['ax'], el['ay']
    elif old is None:
        if ax > x:                          # the click was the end the leader comes to
            el['x'] = round(x - frame_w(el, props), 4)
    elif old.get('ax') is not None and float(old['x']) == x:
        was = frame_w(old, props)
        if float(old['ax']) >= x + was / 2:
            el['x'] = round(x + was - frame_w(el, props), 4)


def on_edge(doc, el):
    """The spot of an edge of its view, within SEAT of where symbol `el` was dropped (sheet mm), or None."""
    from .anchors import snap, to_model, to_sheet, view_place, views_of
    at = views_of(doc).get((el.get('bind') or {}).get('view'))
    place = view_place(doc, *at) if at else None
    hit = place and snap(place, *to_model(place, float(el['x']), float(el['y'])), SEAT / place['s'], prefer='edge')
    return hit and to_sheet(place, hit['u'], hit['v'])


def slides(el, old):
    """True for a finish symbol that stood on its edge and was dragged to another spot of that edge: it goes along, arrow and all, as in
    SOLIDWORKS. Dragged off the edge it gets a leader from where it stood. el: the symbol, its arrow already tried at the new spot."""
    return old.get('ax') is not None and math.dist(*([float(e[k]) for k in ks] for e, ks in ((old, ('x', 'y')), (old, ('ax', 'ay'))))) < 0.01 and \
        ((el.get('anchors') or {}).get('a') or {}).get('kind', 'point') != 'point' and math.hypot(float(el['x']) - float(el['ax']), float(el['y']) - float(el['ay'])) <= SEAT


def _corner(doc, i):
    """The lower left corner of the text of dimension or hole callout `i`, or None when it is gone."""
    from .layoutcheck import element_box
    from .model import find_element
    _sheet, of = find_element(doc, i)
    box = element_box(doc, of) if of and of.get('type') in ('dim', 'hole') else None
    return box and box[:2]


def put_under(doc, el, i=None):
    """Frame `el` stands under dimension or hole callout `i` (its own when None) from where both are now."""
    i = i or (el.get('under') or {}).get('id')
    at = i and _corner(doc, i)
    el.pop('under', None)
    if at:
        el['under'] = {'id': i, 'x': round(float(el['x']) - at[0], 4), 'y': round(float(el['y']) - at[1], 4)}


def follow(doc):
    """Every frame that stands under a dimension or hole callout goes where that went. One whose size was deleted stays."""
    for _s, el in all_of(doc, 'frame'):
        if not el.get('under'):
            continue
        at = _corner(doc, el['under']['id'])
        if at is None:
            el.pop('under')
            continue
        x, y = round(at[0] + el['under']['x'], 4), round(at[1] + el['under']['y'], 4)
        if abs(x - float(el['x'])) > 0.001 or abs(y - float(el['y'])) > 0.001:
            el['x'], el['y'] = x, y


def draw(sh, el, props):
    """One symbol with its leader."""
    path = leader_path(el, props)
    if path:
        leader(sh, path)
        if el['what'] == 'finish':          # the V stands on the level part, not on its end
            side = 1 if path[2][0] >= path[1][0] else -1
            sh.line(path[2], (path[2][0] + side * 1.5 * H / _TAN60, path[2][1]), LINE)
        elif el.get('around'):
            for r in (0.5 * H, 0.75 * H)[:2 if el['around'] == 'over' else 1]:
                sh.circle(path[1], r, LINE)
    elif el['what'] == 'datum' and el.get('ax') is not None:
        tri, line = datum_path(el)
        sh.tri(tri)
        sh.pl(line, LINE)
    sh.items += body(el, props).items


# ---------------------------------------------------------------- the drawing as a whole
def all_of(doc, what=None):
    return [(sheet, el) for sheet in doc.sheets for el in sheet.get('elements') or []
            if el.get('type') == 'gdt' and what in (None, el.get('what'))]


def name(el):
    """'Datum A', 'Flatness tolerance', 'Surface finish 63'."""
    if el.get('what') == 'datum':
        return 'Datum %s' % (el.get('letter') or '')
    if el.get('what') == 'finish':
        return ('Surface finish %s' % (el.get('ra') or '')).strip()
    return '%s tolerance' % CHARS.get(((el.get('rows') or [{}])[0]).get('char'), 'Geometric')


def next_letter(doc):
    """The first datum letter the drawing does not have yet."""
    used = {el.get('letter') for _s, el in all_of(doc, 'datum')}
    letters = [c for c in map(chr, range(65, 91)) if c not in NOT_LETTERS]
    return next((c for c in letters + [a + b for a in letters for b in letters] if c not in used), '')


def warnings(doc):
    """Frames that name a datum the drawing does not show."""
    has, out = {el.get('letter') for _s, el in all_of(doc, 'datum')}, []
    for _s, el in all_of(doc, 'frame'):
        named = {letter for row in el.get('rows') or [] for d in row.get('datums') or [] for letter in d['letter'].split('-')}
        for letter in sorted(named - has):
            line = 'a tolerance frame names datum %s, but no datum symbol %s is on the drawing' % (letter, letter)
            if line not in out:
                out.append(line)
    return out


def said(doc, what):
    """What the frames and datums, or the finish symbols, ask for: for the check of what changed since the release."""
    whats = ('finish',) if what == 'finish' else ('frame', 'datum')
    skip = ('id', 'type', 'x', 'y', 'ax', 'ay', 'bind', 'anchors', 'round', 'view', 'under')
    return [({k: v for k, v in el.items() if k not in skip and v not in ('', None, False)}, el)
            for _s, el in all_of(doc) if el.get('what') in whats]


def symbols(doc, sheet):
    """The symbols of a sheet as the editor picks and edits them."""
    props, out = doc.properties, []
    for el in sheet.get('elements') or []:
        if el.get('type') == 'gdt':
            row = {k: v for k, v in el.items() if k not in ('bind', 'anchors', 'round', 'type', 'under')}
            row.update(box=[round(v, 3) for v in box(el, props)], name=name(el),
                       lost=bool(((el.get('anchors') or {}).get('a') or {}).get('lost')))
            if el['what'] == 'frame':
                row['rows'] = [dict(r, **{k: value(r.get(k), el, props) for k in ('tol', 'projected', 'unequal')}) for r in el['rows']]
            out.append(row)
    return out


def choices(doc):
    """What the editor's boxes offer."""
    return {'chars': [list(i) for i in CHARS.items()], 'around': [list(i) for i in AROUND.items()], 'form': list(FORM),
            'finishes': [list(i) for i in FINISHES.items()], 'lays': [list(i) for i in LAYS.items()], 'next_letter': next_letter(doc),
            'round_zone': list(ROUND_ZONE), 'sized': list(SIZED), 'profile': list(PROFILE), 'projected': ['position'] + list(TILT)}
