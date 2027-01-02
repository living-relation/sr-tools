"""The FLAT PATTERN sheet of a sheet metal part (ADR-158; handbuilt-cad DRAWING-RULES 80-86, 52 and 99).

One view of the blank as the model's flat pattern gives it, plus `flat_item` elements that are worked out from the
model and the engineer's answers at every render (nothing here is stored text):

    marks    title, ordinates from the blank's bottom-left 0,0 (a slanted bend line by both ends), bend tags, callouts, numbered problem boxes
    tables   bend table, hole table (more than MAX_CALLED_OUT holes; they then leave the ordinates), rolling
             direction arrow, and a draft's numbered problems (rule 99), stacked down the right side
    notes    flat pattern notes
    other    title, ordinates, bend tags and callouts of the view of the blank's other face, which sizes only the blind holes and pockets cut
             from that face (rule 81b, ADR-396)
    other_note  what the sheet of that view says, when it has one of its own

The view's lines are made from the facts in the drawing, so the sheet draws the same with no model beside it.
Plain Python.
"""
import hashlib
import json
import math

from . import gauges as G
from . import sheetmetal as SM
from .canvas import CMARK_FRAC
from .features import DEPTH, DIA, num
from .font import text_width_mm
from . import bendplaces, cutouts, leads, ordlines, ownsize, slotstyle, tabletags
from .autodims import near_hole
from .annotate import with_own_text
from .units import along, at_hole, bent, degrees_text, tight, whole, worked

SHEET = 'flat'
VIEW = 'v_flat'
OTHER_SHEET, OTHER_VIEW = 'flat_other', 'v_flat_other'      # the blank turned over: beside the flat pattern when both fit, else on a sheet of its own
REGION = (40.0, 95.0, 240.0, 216.0)     # the blank at its largest: room for ordinates round it and tables beside it
OTHER_REGION = (60.0, 95.0, 330.0, 216.0)      # the blank turned over, on a sheet of its own
TABLE_X, TABLE_TOP = 303.0, 262.0
TABLE_FLOOR = 26.0      # the column of tables under that view ends above this, over the title strip
RIGHT_EDGE = 417.0      # and the view's own sizes stay inside this
NOTES_XY, NOTES_W = (14.0, 60.0), 128.0
TEXT = 2.3
ORD_H, ORD_OFF = 2.3, 12.0
JOG_NEAR, JOG_APART = 1.6 * ORD_H, 2.5 * ORD_H       # values closer than the first are jogged, and then stand the second apart: all on two sides, they bunch (rule 62a)
MAX_CALLED_OUT = 12
OVERRUN = 4.0           # sheet mm a bend line runs past the blank
TAG_OFF = OVERRUN + 3.0 # and how far its tag stands from the blank
ROW_H = 4.6
BEND_COLS = (13, 21, 15, 18, 24, 24)
HOLE_COLS = (13, 21, 21)
ITEMS = ('marks', 'tables', 'notes')


# ---------------------------------------------------------------- lines of the view
def _lines(st):
    out = []
    for edges in [st['blank']['outer']] + st['blank']['cutouts']:
        for e in edges:
            if e['kind'] == 'line':
                out.append({'kind': 'poly', 'pts': [e['a'], e['b']], 'style': 'vis'})
            elif e['kind'] == 'circle':
                out.append({'kind': 'circle', 'c': e['c'], 'r': e['r'], 'style': 'vis'})
            elif e['kind'] == 'arc':
                out.append({'kind': 'arc', 'c': e['c'], 'r': e['r'], 'a0': e['a0'], 'a1': e['a1'], 'style': 'vis'})
                if st.get('cuts') and edges is not st['blank']['outer'] and not SM._circle_of(edges):
                    out[-1]['mark'] = False         # an opening is marked where it is placed (`_marks_of`)
            else:
                out.append({'kind': 'poly', 'pts': e['pts'], 'style': 'vis'})
            if e.get('letter'):
                out[-1]['mark'] = False
    for b in st['bends']:       # snapped to like any line; drawn with their overrun by _marks
        out.append({'kind': 'poly', 'pts': [b['p0'], b['p1']], 'style': 'bend'})
    return out


def _marks_of(st):
    """[(centre, radius)] of the centre marks of slots and cut-outs: the two radius centres of a slot, which place it, none at its middle
    (rule 53), smaller on a short one so that they never touch; the arcs of another shape."""
    out = []
    for q in st['blank']['cuts'] if st.get('cuts') else []:
        near = MARKS_APART * math.dist(*q['ends']) / CMARK_FRAC if q['kind'] == 'slot' else math.inf         # (one placed by its middle has its own, `slotstyle`)
        out += [(c, min(r, near)) for c, r in q['centers']]
    return out


MARKS_APART = 0.4       # a slot's two marks: the longest arm of each, as a part of the distance between its radius centres


def ensure_geometry(doc):
    """Register the flat view's lines, made from the facts in the drawing."""
    if SM.data_of(doc.properties) is None:
        return
    els = [el for sheet in doc.sheets for el in sheet.get('elements') or []
           if el.get('type') == 'view' and el.get('kind') == 'flat']
    if not els:
        return
    both = SM.state(doc.properties)
    if both['blank'] is None:
        return
    for el in els:
        st = both['other'] if el.get('id') == OTHER_VIEW else both
        if st:
            el['geom'] = _registered(st)


def _registered(st):
    """The name its lines are kept under."""
    from .viewsheet import register_view_geometry, view_geometry
    more = [bool(st.get('front'))] + [[q['depth'], q['loop'], q['near']] for q in st['unfolded'].get('pockets') or []] if st.get('front') or any(
        'deep' in q for q in st['blank']['holes'] + st['blank']['cuts']) or st.get('texts') else []
    key = 'flat:' + hashlib.sha1(json.dumps([st['flat'], 3] + more + [q['centers'] for q in st['blank']['cuts'] if st['slots'] != 'radius'] if st['cuts'] else st['flat'], sort_keys=True).encode('utf-8')).hexdigest()[:16]
    if view_geometry(key) is None:
        register_view_geometry(key, {'lines': _lines(st), 'name': 'flat', 'marks': _marks_of(st),
                                     'extent': (0.0, st['blank']['w'], 0.0, st['blank']['h'])})
    return key


# ---------------------------------------------------------------- build
def build(doc):
    """Add, refresh or remove the flat pattern sheet. The view keeps its place and scale while the blank keeps its
    size. Returns True when the drawing has the sheet."""
    from .annotate import scale_value
    from .viewsheet import NO_ROOM, STD_SCALES
    st = SM.state(doc.properties)
    old = next((s for s in doc.sheets if s.get('id') == SHEET), None)
    if st is None or st['blank'] is None:
        _drop_other(doc)
        if old is not None and len(doc.sheets) > 1:
            doc.sheets.remove(old)
        return False
    doc.properties[SM.KEY].update(bend_ends=True, bend_names=True, cut_words=True, bend_places=True)
    st = SM.state(doc.properties)
    w, h = st['blank']['w'], st['blank']['h']
    if old is None:
        old = {'id': SHEET, 'name': 'Flat pattern', 'size': doc.sheets[0].get('size') or 'B', 'elements': []}
        doc.sheets.append(old)
    view = next((e for e in old['elements'] if e.get('id') == VIEW), None)
    s = scale_value(old.get('scale'))
    x0, y0, x1, y1 = REGION
    top = lambda s: min(y1, TITLE_TOP - _title_room(st, s))       # the title goes over the numbers above the blank and stays inside the frame
    if view is None or not s or abs(view['w'] - w * s) > 0.01 or abs(view['h'] - h * s) > 0.01 or view['y'] + view['h'] > max(top(s), view['h'] + y0) + 0.01:
        s, label = next(((v, t) for v, t in STD_SCALES if w * v <= x1 - x0 and h * v <= top(v) - y0), NO_ROOM)
        old['scale'] = label
        if view is None:
            view = {'id': VIEW, 'type': 'view', 'kind': 'flat', 'label': 'FLAT PATTERN'}
            old['elements'].insert(0, view)
        view.update(x=round((x0 + x1 - w * s) / 2, 4), y=round((y0 + top(s) - h * s) / 2, 4), w=round(w * s, 4),
                    h=round(h * s, 4))
    _add_items(old, ITEMS, VIEW)
    _place_other(doc, st, old, view, s)
    ensure_geometry(doc)
    return True


def _add_items(sheet, parts, view):
    have = {e.get('part') for e in sheet['elements'] if e.get('type') == 'flat_item'}
    for part in parts:
        if part not in have:
            sheet['elements'].append({'id': 'flat_' + part, 'type': 'flat_item', 'part': part, 'view': view})


def _other_on(doc):
    """(sheet, view) of the view of the blank's other face, or (None, None)."""
    return next(((sh, e) for sh in doc.sheets for e in sh.get('elements') or [] if e.get('id') == OTHER_VIEW), (None, None))


def _drop_other(doc):
    sheet, _view = _other_on(doc)
    if sheet is not None:
        sheet['elements'][:] = [e for e in sheet['elements'] if e.get('id') != OTHER_VIEW and e.get('view') != OTHER_VIEW]
    own = next((s for s in doc.sheets if s.get('id') == OTHER_SHEET), None)
    if own is not None and len(doc.sheets) > 1:
        doc.sheets.remove(own)


def _place_other(doc, st, sheet, flat, s):
    """Add, keep or remove the view of the blank's other face (handbuilt-cad DRAWING-RULES 81b): right of the flat pattern and in line with it, the
    tables under it, where that fits; else on a sheet of its own after it. It stays where the engineer moved it while the blank keeps its size."""
    from .annotate import scale_value
    from .model import sheet_scale
    from .viewsheet import NO_ROOM, STD_SCALES
    w, h, other = st['blank']['w'], st['blank']['h'], st['other']
    at, view = _other_on(doc)
    if other is None:
        _drop_other(doc)
        return
    if view is not None:
        k = scale_value(sheet_scale(doc, at)) or 0
        if abs(view['w'] - w * k) < .01 and abs(view['h'] - h * k) < .01:
            return
        kept = [e for e in at['elements'] if e.get('part') == 'other' and e.get('own')]
        _drop_other(doc)
    else:
        kept = []
    from .partdims import text_words
    words = [text_words(t, {}, st['units'], doc.properties) for t in other['texts']] + [t for _l, t, _c in hole_groups(other)] + [t for t, _p, _k in _radius_notes(other)] + [t for t, _q, _k in _slot_notes(other)]
    right = max([text_width_mm(_said(r), ORD_H) for r in _other_rows(other, s)[1]] or [0.0]) + ORD_OFF + 8.0 + max(
        text_width_mm('2X ' + line, 2.5) for t in words for line in t.split('\n'))      # its callouts stand right of its values
    beyond = max([text_width_mm(_said(r), ORD_H) for r in ordinate_rows(st, s)[1] if r['far']] or [-ORD_OFF]) + ORD_OFF
    x, y = flat['x'] + w * s + beyond + OTHER_GAP, flat['y']
    view = {'id': OTHER_VIEW, 'type': 'view', 'kind': 'flat', 'label': 'FLAT PATTERN, OTHER FACE', 'x': round(x, 4), 'y': y, 'w': round(w * s, 4), 'h': round(h * s, 4)}
    fits = x + w * s + right <= RIGHT_EDGE and y + h * s + _tag_room(st) + OTHER_TITLE <= TITLE_TOP
    if fits:
        tall = TABLE_TOP - column_bottom(st)
        fits = _under(other, view, s) - tall >= TABLE_FLOOR
    if not fits:
        x0, y0, x1, y1 = OTHER_REGION
        k, label = next(((v, t) for v, t in STD_SCALES if w * v <= x1 - x0 and h * v <= y1 - y0), NO_ROOM)
        view.update(x=round((x0 + x1 - w * k) / 2, 4), y=round((y0 + y1 - h * k) / 2, 4), w=round(w * k, 4), h=round(h * k, 4))
        sheet = {'id': OTHER_SHEET, 'name': 'Flat pattern, other face', 'size': sheet.get('size') or 'B', 'scale': label, 'elements': []}
        doc.sheets.insert(next(i for i, sh in enumerate(doc.sheets) if sh.get('id') == SHEET) + 1, sheet)
    sheet['elements'].insert(1 if fits else 0, view)
    _add_items(sheet, ('other',) if fits else ('other', 'other_note'), OTHER_VIEW)
    for e in kept:
        next(i for i in sheet['elements'] if i.get('part') == 'other')['own'] = e['own']


OTHER_GAP = 26.0        # between the two blanks on one sheet, with the left one's values: the bend tags of the right one
OTHER_TITLE = 14.0      # the two lines over it


def _under(other, view, s):
    """Where the tables start under the view of the other face: below its values."""
    return view['y'] - max([text_width_mm(_said(r), ORD_H) for r in _other_rows(other, s)[0]] or [0.0]) - ORD_OFF - 8.0


def beside(sheet):
    """The view of the other face on a sheet that has the flat pattern too, right of it, or None."""
    got = {e.get('id'): e for e in sheet.get('elements') or []}
    flat, view = got.get(VIEW), got.get(OTHER_VIEW)
    return view if flat and view and view['x'] >= flat['x'] + flat['w'] else None


def table_top(sheet, st):
    """Where the column of tables starts: under the view of the other face when that stands over it."""
    view = beside(sheet) if st['other'] else None
    if view is None or view['x'] + view['w'] + ORD_OFF + 10.0 < TABLE_X:
        return TABLE_TOP
    top = _under(st['other'], view, view['w'] / st['blank']['w'])
    return top if view['y'] + view['h'] / 2 > 120.0 else TABLE_TOP


def _said(r):
    return ordlines.counted(r['n'], num(r.get('say', r['v']), r['units']))


TITLE_TOP = 270.0       # nothing of this sheet's own prints above it


def _title_room(st, s):
    """How far the title's top is above the blank at scale s: over the numbers above it."""
    above = [text_width_mm(ordlines.counted(r['n'], num(r['v'], r['units'])), ORD_H) for r in ordinate_rows(st, s)[0] if r['far']]
    return max(ORD_OFF + max(above) + 2.0 if above else 6.0, _tag_room(st)) + 3.0 + 3.8


def _tag_room(st):
    """How far the bend tags stand above the blank, at the top ends of the upright bend lines."""
    return TAG_OFF + 2.0 if any(_runs_up(b) for b in st['bends']) else 0.0


def _runs_up(b):
    return abs(b['p1'][1] - b['p0'][1]) >= abs(b['p1'][0] - b['p0'][0])


# ---------------------------------------------------------------- ordinates
def spread(positions, step):
    """Text positions as near as possible to `positions` (ascending) and at least `step` apart: runs that crowd are
    centred on what they name."""
    groups = []
    for i, p in enumerate(positions):
        groups.append([p, 1])       # [mean of (position - offset in run), count]
        while len(groups) > 1 and groups[-2][0] + groups[-2][1] * step > groups[-1][0]:
            m, n = groups.pop()
            gm, gn = groups[-1]
            groups[-1] = [(gm * gn + (m - gn * step) * n) / (gn + n), gn + n]
    return [m + k * step for m, n in groups for k in range(n)]


def jogged(positions):
    """Where the values of the blank's places stand, for `positions` (ascending): in line with their own line, or, closer than JOG_NEAR to the
    next, in a group JOG_APART apart that is centred on where its values belong. The lowest never goes below its place, the 0 at the
    datum (handbuilt-cad `dwg.spread`, DRAWING-RULES 62a)."""
    groups = [[p] for p in positions]

    def stand(i):
        g = groups[i]
        if len(g) == 1:
            return g
        half = (len(g) - 1) / 2 * JOG_APART
        mid = sum(g) / len(g)
        mid = max(mid, g[0] + half) if i == 0 else mid
        return [mid - half + n * JOG_APART for n in range(len(g))]
    while True:
        at = [stand(i) for i in range(len(groups))]
        i = next((i for i in range(len(at) - 1) if at[i][-1] + JOG_NEAR > at[i + 1][0] + 1e-9), None)
        if i is None:
            return [p for g in at for p in g]
        groups[i:i + 2] = [groups[i] + groups[i + 1]]


def _jog(by):
    """(how far before its value a line leaves its own place, where it is level again) for a value that stands `by` off: a slope no steeper
    than 45 degrees up to 6 mm, and a short straight end."""
    return (5.0, 1.5) if abs(by) < 1e-6 else (2.0 + min(max(abs(by), 3.0), 6.0), 2.0)


def _distinct(values, tol=0.05):
    out = []
    for v in sorted(values):
        if not out or v - out[-1] > tol:
            out.append(v)
    return out


def _spots(st, with_holes=True):
    """([(place across, how far up its feature is there, on a centre mark, its opening)], [the same up]) of every cut feature: straight edges
    along the axes (so a corner radius adds none), ends of slanted edges, the centres of holes and slots, the sides, corners and arc centres
    of other cut-outs (`cutouts`), and how far the blank reaches."""
    blank, out = st['blank'], ([], [])
    cuts = blank['cuts'] if st.get('cuts') else []

    def point(p, centre=False, opening=None):
        for k in (0, 1):
            out[k].append((p[k], p[1 - k], centre, opening))
    for k, last in ((0, blank['w']), (1, blank['h'])):
        for v in (0.0, last):
            reach = min(abs(p[k] - v) for p in blank['poly'])
            out[k].extend((v, p[1 - k], False, None) for p in blank['poly'] if abs(p[k] - v) < reach + .02)
    for e in [e for lp in [blank['outer']] + ([] if cuts else blank['openings']) for e in lp]:
        if e['kind'] == 'line':
            a, b = e['a'], e['b']
            k = next((k for k in (0, 1) if abs(a[k] - b[k]) < 1e-3), None)
            if k is None:
                point(a)
                point(b)
            else:
                out[k].extend((a[k], p[1 - k], False, None) for p in (a, b))
        elif e['kind'] == 'circle':
            point(e['c'], True)
    for c, r in _notch_ends(blank):
        for k in (0, 1):
            if not all(any(abs(row[0] - wall) < .01 for row in out[k]) for wall in (c[k] - r, c[k] + r)):      # its two walls say it already
                out[k].append((c[k], c[1 - k], True, None))
    if with_holes:
        for c in [] if cuts else [c for s in blank['slots'] for c in s['ends']]:
            point(c, True)
    for k, rows in enumerate(_feature_spots(st, with_holes)):
        out[k].extend(rows)
    return out


def _feature_spots(st, with_holes=True):
    """The part of `_spots` of the holes, slots and cut-outs."""
    blank = st['blank']
    out = tuple([(h['c'][k], h['c'][1 - k], True, ('hole', i)) for i, h in enumerate(blank['holes'] if with_holes else [])] for k in (0, 1))
    for i, q in enumerate(blank['cuts'] if st.get('cuts') else []):
        for k in (0, 1):
            out[k].extend(p + (('cut', i),) for p in q['anchors'][k])
    for i, t in enumerate(st.get('texts') or []):       # the line a text stands on places it: its left end, and both ends of one that runs up (rule 50d)
        line = t['line'] or []
        for p in line[:1] if line and min(abs(line[1][k] - line[0][k]) for k in (0, 1)) < .001 else line:
            for k in (0, 1):
                out[k].append((p[k], p[1 - k], False, ('text', i)))
    return out


def _other_rows(st, s):
    """`ordinate_rows` of the view of the other face: the places of what is cut from that face, and only those, from the flat pattern's own 0,0,
    which is bottom right here. Across they stand below, up on the right, beside that corner; 'v' is where the line is on this view and 'say'
    what it prints (handbuilt-cad `sheetmetal.other_face`)."""
    wide, front, out = st['blank']['w'], st['front'], []
    for k, spots in enumerate(_feature_spots(st)):
        rows = [{'v': wide if k == 0 else 0.0, 'say': 0.0, 'q': 0.0 if k == 0 else wide, 'centre': False, 'far': k == 1, 'name': '', 'n': 1, 'units': st['units'], 'own': {None}}]
        for say, p in sorted(((wide - p[0] if k == 0 else p[0]), p) for p in spots):
            units = bendplaces.units_at(front, (say, p[1]) if k == 0 else (wide - p[1], say), k)
            last = rows[-1]
            if say <= .05:
                continue
            if last['say'] > 0 and (say - last['say'] <= .05 or float(num(say, units)) == float(num(last['say'], last['units']))):
                last['own'].add(p[3])
                last['n'] = len(last['own'])
                if (p[1] < last['q']) == (k == 0):
                    last.update(q=p[1], centre=p[2])
            else:
                rows.append(dict(rows[0], v=p[0], say=say, q=p[1], centre=p[2], units=units, own={p[3]}))
        out.append(sorted(rows, key=lambda r: r['v']))
    return tuple(out)


def _notch_ends(blank):
    """[(centre, radius)] of each round end of a cut open to one side: with its width and radius it says how deep the cut is (rule 53, ADR-359)."""
    from .viewsheet import MARK_ARC_SWEEP
    found = []
    for e in blank['outer']:
        a = (e['a0'] + e['a1']) / 2 if e['kind'] == 'arc' else None
        if a is not None and not SM._inside(blank['poly'], (e['c'][0] + e['r'] / 2 * math.cos(a), e['c'][1] + e['r'] / 2 * math.sin(a))):
            old = next((f for f in found if math.dist(f[0], e['c']) < .01), None)
            if old is None:
                old = [tuple(e['c']), 0.0, e['r']]
                found.append(old)
            old[1] += abs(e['a1'] - e['a0'])
    return [(c, r) for c, turn, r in found if turn >= math.radians(MARK_ARC_SWEEP) - 1e-6]


def ordinate_values(st, with_holes=True):
    """(xs, ys): the distances from 0,0 that locate every cut feature."""
    return tuple(_distinct(p[0] for p in rows) for rows in _spots(st, with_holes))


def _covered(poly, k, c, lo, hi):
    """How much of the straight line at place c, from lo to hi on the other axis, is inside a shape."""
    most = 0.0
    for v in (c - 1e-4, c + 1e-4):
        at = sorted(p[1 - k] + (v - p[k]) * (q[1 - k] - p[1 - k]) / (q[k] - p[k]) for p, q in zip(poly, poly[1:] + poly[:1]) if (p[k] > v) != (q[k] > v))
        most = max(most, sum(max(0.0, min(b, hi) - max(a, lo)) for a, b in zip(at[::2], at[1::2])))
    return most


def _line_edges(st):
    """The blank's drawn edges, for what lies along them (`ordlines`)."""
    if '_edges' not in st:
        st['_edges'] = ordlines.Edges([ln for ln in _lines(st) if ln['style'] != 'bend'], max(st['blank']['w'], st['blank']['h']))
    return st['_edges']


def ordinate_rows(st, s, with_holes=True):
    """([across], [up]): the ordinates of the blank at scale s, each {'v': the place from 0,0; 'q': where on the other axis its line starts, None:
    at the view's edge; 'centre': on a centre mark; 'far': its number is above (across) or right (up), not below or left; 'name': of a bend line, never printed; 'units': as it prints;
    'n': how many features share the place: a hole, slot or cut-out is one, the outline is one}. A line stops at the first feature from its number,
    and the number carries that count (rule 62b). Every place goes below or left, by the 0,0
    corner, the bend lines' too. Only one whose line would there run through another feature's opening, and through fewer on the other side, goes
    above or right; the 0 line and the overall size never do (handbuilt-cad DRAWING-RULES 62a, its `sheetmetal.flat_ordinates`)."""
    blank, size, out = st['blank'], (st['blank']['w'], st['blank']['h']), []
    whole = st['cuts']                      # an older drawing keeps the look it was issued with until it is changed
    if whole:
        ring = lambda h: [(h['c'][0] + h['d'] / 2 * math.cos(math.pi * i / 18), h['c'][1] + h['d'] / 2 * math.sin(math.pi * i / 18)) for i in range(36)]
        openings = [(('cut', i), q['poly']) for i, q in enumerate(blank['cuts'])] + [(('hole', i), ring(h)) for i, h in enumerate(blank['holes'])]
    for k, spots in enumerate(_spots(st, with_holes)):
        rows = []                           # [place, number, its spots]
        for p in sorted(spots, key=lambda p: p[0]):
            t = num(p[0], bendplaces.units_at(st, (p[0], p[1]) if k == 0 else (p[1], p[0]), k))
            if rows and (p[0] - rows[-1][0] <= .05 or st['named'] and float(t) == float(rows[-1][1])):     # a number printed twice only makes the shop look for the difference
                rows[-1][2].append(p)
            else:
                rows.append([p[0], t, [p]])

        def crossed(v, own, q, far):
            """How many openings of other features a line at v from q to that side runs through."""
            lo, hi = sorted((q, size[1 - k] + 1 if far else -1.0))
            return sum(1 for o, poly in openings if o not in own and max(_covered(poly, k, v + d, lo, hi) for d in (-.3 / s, 0.0, .3 / s)) * s > .5)
        got = []
        for v, _t, at in rows:
            row = {'v': v, 'q': None, 'centre': False, 'far': False, 'name': '', 'n': 1, 'units': next(
                (u for u in (bendplaces.units_at(st, (p[0], p[1]) if k == 0 else (p[1], p[0]), k) for p in at) if u is not st['units']), st['units'])}
            if whole:
                at = sorted((q, c, o) for _v, q, c, o in at)
                end = v <= .05 or v >= size[k] - .05
                near, own = at[0], {o for _q, _c, o in at}
                row['far'] = not end and crossed(v, own, at[-1][0], True) < crossed(v, own, near[0], False)
                row['q'], row['centre'], _o = at[-1] if row['far'] else near
                row['n'] = 1 if end else len(own)
            got.append(row)
        for v, name in _bend_rows(st, k):
            ends = [p[1 - k] for b in st['bends'] for p in (b['p0'], b['p1']) if abs(p[k] - v) <= .06]
            got.append({'v': v, 'q': min(ends) if whole else None, 'centre': False, 'far': False, 'name': name, 'n': 1,
                        'units': worked(st['units']) if st['bend_places'] else st['units']})
        out.append(sorted(got, key=lambda r: r['v']))
    return tuple(out)


def _as_on_views(doc, st, rows):
    """The rows with a blank size that no bend changes printed as the views of the part print it: with the decimals typed for it in Fusion
    (ADR-295), so that one size never reads 3.543 on one sheet and 3.54 on another."""
    from .anchors import is_pictorial, view_basis, view_place, views_of
    if not st['units'] or not getattr(st['units'], 'typed', ()):
        return rows
    for k, size in enumerate((st['blank']['w'], st['blank']['h'])):
        end = next((r for r in reversed(rows[k]) if not r['name']), None)
        if end is None or end['units'] is not st['units'] or abs(end['v'] - size) > .05:
            continue
        for sheet, el in views_of(doc).values():
            place = view_place(doc, sheet, el) if el.get('kind') != 'flat' else None
            basis = view_basis(place) if place and not is_pictorial(place) else None
            for way, (a, b) in zip(basis[1:], (place['geom']['extent'][:2], place['geom']['extent'][2:])) if basis else ():
                typed = st['units'].typed_places(size, where=along(way, a, b)) if abs(b - a - size) < .001 else None
                if typed:
                    end['units'] = whole(st['units'], typed[0])
    return rows


def _bend_rows(st, k):
    """[(place, name)] of the bend lines across (0) or up (1)."""
    if st['named']:
        return bend_ordinates(st)[k]
    ends = st['bend_ends']      # both ends of a slanted one (rule 81)
    return [(v, '') for v in _distinct(p[k] for b in st['bends'] if (ends if b['skew'] else b['upright'] == (k == 0)) for p in (b['p0'], b['p1']))]


def bend_ordinates(st):
    """([(across, name)], [(up, name)]): the bend lines from 0,0 with their names, which never print (rules 51, 81): a square line once by its tag, a slanted
    one by both of its ends, B3 LEFT and B3 RIGHT, the same two names in both directions. Bends at one place share a location."""
    out = ([], [])
    for b in st['bends']:
        ends = [(' LEFT', b['p0']), (' RIGHT', b['p1'])] if b['skew'] else [('', b['p0'])]      # p0 is the left end
        for k in (0, 1):
            if b['skew'] or b['upright'] == (k == 0):
                out[k].extend((p[k], b['id'] + e) for e, p in ends)
    got = []
    for rows in out:
        at = []
        for v, n in sorted(rows, key=lambda r: r[0]):
            if at and abs(v - at[-1][0]) <= .05:
                at[-1][1].append(n)
            else:
                at.append((v, [n]))
        got.append([(v, ', '.join(ns)) for v, ns in at])
    return tuple(got)


def slant_lines(st):
    """What stands under the bend table for bend lines at an angle: a reference angle, because their ends place them (rule 81)."""
    by = {}
    for b in st['bends']:
        if b['skew']:
            a = math.degrees(math.atan2(abs(b['p1'][1] - b['p0'][1]), abs(b['p1'][0] - b['p0'][0])))
            by.setdefault(degrees_text(a) + '\u00b0', []).append(b['id'])
    return ['%s %s (%s) FROM HORIZONTAL; %s END LOCATIONS GOVERN.' % (
        ', '.join(ids), 'LINES RUN' if len(ids) > 1 else 'LINE RUNS', a, 'THEIR' if len(ids) > 1 else 'ITS') for a, ids in by.items()]


def _ordinate_row(sh, side, place, box, rows, st, own):
    """One row of ordinates beside the view box. own: (item, properties) for the engineer's own tolerance on one. Returns the room it takes."""
    x0, y0, x1, y1 = box
    k, far = (0, side == 'above') if side in ('below', 'above') else (1, side == 'right')
    edge, sg, s = box[(1 - k) + 2 * far], 1.0 if far else -1.0, place['s']
    at = edge + sg * ORD_OFF
    turn = lambda a, b: (a, b) if k == 0 else (b, a)
    on = lambda a, b: turn(box[k] + a * s, box[1 - k] + b * s)
    longest = 0.0
    edges = _line_edges(st) if st['cuts'] else ordlines.Edges((), 1.0)
    el, props = own
    at_line = [box[k] + r['v'] * s for r in rows]
    stand = [-p for p in jogged([-p for p in at_line[::-1]])][::-1] if k == 0 and st.get('front') else jogged(at_line)        # from the 0 at the right end
    for r, pos in zip(rows, stand):
        say = r.get('say', r['v'])
        v, q = r['v'], (edge - box[1 - k]) / s if r['q'] is None else r['q'] - (OVERRUN / s if r['name'] else 0.0)
        leave, level = _jog(pos - box[k] - v * s)
        key = side if not far else 'below' if k == 0 else 'left'          # a tolerance stays with its size when the size changes sides
        mine = ownsize.find(el, key, (say,))
        t = ordlines.counted(r['n'], ownsize.worded(mine, ownsize.sized(mine, 'size', say, r['units'], props)))
        wide, half = text_width_mm(t, ORD_H), JOG_NEAR / 2
        lo, hi = sorted((at + sg * 0.8, at + sg * (0.8 + wide)))
        if say > 0:
            ownsize.hit(sh, el, key, (say,), t, turn(pos - half, lo) + turn(pos + half, hi))
        longest = max(longest, wide)
        ordlines.draw(sh, on, edges, k, v, q, (at - sg * leave - box[1 - k]) / s, s, r['centre'], [turn(pos, at - sg * level), turn(pos, at)])
        sh.txt(*turn(pos, at + sg * 0.8), t, h=ORD_H, rot=90 - 90 * k, ha='left' if far else 'right')
    return ORD_OFF + longest + 2.0


# ---------------------------------------------------------------- callouts
def _groups(items, key):
    out = {}
    for it in items:
        out.setdefault(key(it), []).append(it)
    return [out[k] for k in sorted(out)]


def hole_key(d, rec=None):
    """The numbers that tell a hole callout of this sheet from the others (`ownsize`): its size, then its thread and its steps, those
    of the far side below 0; a blind one's depth last."""
    rec = rec or {}
    deep = [0.0, rec['depth']] if rec.get('through') is False and rec.get('depth') else []
    sign = lambda q: -1.0 if q.get('far') else 1.0
    out = [sign(rec['thread']) * rec['thread']['major']] if rec.get('thread') else []
    return (d,) + tuple(out + [v for s in rec.get('steps') or [] for v in (sign(s) * s['dia'], s['value'])] + deep)


def _hole_words(st, d, call, own, props, parts):
    """The callout of one hole, its lines parted by a line break: all the hole needs (handbuilt-cad DRAWING-RULES 81). parts: a list that
    gets its numbers, as in `features.hole_note`. call: see `flatface.hole_calls`, None for a hole of which only the size is known."""
    from .features import hole_note
    u = st['units']
    see = bool(call and call['see'])
    if see or call is None:
        parts.append(('size', 'Hole', False))
        text = ownsize.sized(own, 'size', d, u, props, DIA, kind='dia') + ' THRU' + (', SEE %s' % st.get('see', 'SHEET 1') if see else '')
        return '\n'.join(with_own_text(own, [text]))
    lines = hole_note(call['rec'], u, 1, own, props, parts)
    if call['rec'].get('thread'):           # the size to cut first, then the thread
        bore = next((t for t in lines[1:] if t.startswith(DIA)), None)
        if bore is None:
            parts.insert(0, ('drill', 'Bore', False))
            named = call['rec']['thread'].get('designation')
            bore = ownsize.sized(own, 'drill', call['rec']['dia'], u, props, DIA, kind='tapped' if named else 'dia',
                                 where=None if named else at_hole(call['rec'].get('center'))) + (
                                     ' THRU' if call['rec'].get('through') else ' ' + _deep(st, None, call['rec']['depth'], props))
        lines = [bore] + [t for t in lines if t is not bore]
    return '\n'.join(with_own_text(own, lines))


def _deep(st, own, deep, props):
    """How deep a blind hole or pocket is, as its callout ends."""
    from .partdims import _deep as places
    return '%s %s' % (DEPTH, ownsize.sized(own, 'depth', deep, st['units'], props, decimals=places(st['units']), kind='depth'))


DEEP = ('depth', 'Depth', False)


def hole_groups(st, el=None, props=None, keys=None):
    """[(letter, note without the count, [centres])]: every hole callout, small to large, then the note of the curved cut-outs. el: the item
    with the engineer's own tolerances; keys: a list that gets the (kind, numbers, parts) of each note."""
    u, out, ids = st['units'], [], [] if keys is None else keys
    said = st['holes']['calls'] if st.get('holes') else [None] * len(st['blank']['holes'])
    rows = {}
    for h, call in zip(st['blank']['holes'], said):
        d, parts = h['d'], []
        key = hole_key(d, call and not call['see'] and call['rec'])
        note = _hole_words(st, d, call, ownsize.find(el, 'hole', key), props, parts)
        rows.setdefault((round(d, 2), note), (key, tuple(parts), []))[2].append(h['c'])
    for (_d, note), (key, parts, cs) in sorted(rows.items(), key=lambda r: r[0]):
        ids.append(('hole', key, parts))
        out.append((note, cs))
    if st.get('cuts') and _curved(st):
        ids.append(('cutout', (), ()))
        out.append(('CUTOUT THRU, CURVED SIDE PER 3D MODEL', _curved(st)))
    for g in _groups([q for q in st['blank']['cuts'] if q.get('deep') and (q['odd'] or not q['radii'] and q['kind'] != 'slot')] if st.get('cuts') else [],
                     lambda q: (q['odd'], round(q['deep'], 2))):        # a pocket with no radius to say its depth beside (rule 81b)
        deep, odd = g[0]['deep'], g[0]['odd']
        ids.append(('cutout', (deep, float(odd)), (DEEP,)))
        text = _deep(st, ownsize.find(el, 'cutout', (deep, float(odd))), deep, props)
        out.append(('POCKET %s, CURVED SIDE PER 3D MODEL' % text if odd else text, [cutouts.inside(q['poly']) for q in g]))
    for g in [] if st.get('cuts') else _groups(st['blank']['slots'], lambda s: (round(s['w'], 2), round(s['l'], 2))):
        w, l = g[0]['w'], g[0]['l']
        ids.append(('slot', (w, l), SLOT_PARTS))
        own = ownsize.find(el, 'slot', (w, l))
        out.append((ownsize.worded(own, _slot_text(st, own, w, g[0]['ends'], props)), [s['c'] for s in g]))
    return [(_letter(i, st['bends']), note, sorted(cs, key=lambda c: (c[1], c[0]))) for i, (note, cs) in enumerate(out)]


SLOT_PARTS = (('size', 'Width', False), ('centers', 'Between radius centers', False))


def _slot_text(st, own, w, ends, props):
    """A slot of a drawing from before slots were placed by their radius centres: never its overall length (ADR-359)."""
    return '%s X %s CENTER TO CENTER THRU' % (ownsize.sized(own, 'size', w, st['units'], props),
                                                   ownsize.sized(own, 'centers', math.dist(*ends), bendplaces.units_between(st, *ends), props))


def _curved(st):
    """The cut-outs with a side that no size can give: one note says so. Every other one is said by its ordinates and radii, a slot by its end
    radius and its two radius centres, a rectangle by its four sides (handbuilt-cad DRAWING-RULES 53, 81a)."""
    return [cutouts.inside(q['poly']) for q in st['blank']['cuts'] if q['odd'] and not q.get('deep')]


def _letter(i, bends=()):
    """The letter of a row's tags. Never B beside bends: B1, B2 are theirs on this sheet (handbuilt-cad DRAWING-RULES 82)."""
    letters = 'ACDEFGHJKMNPRSTUVWXYZ' if bends else 'ABCDEFGHJKMNPRSTUVWXYZ'
    return letters[i % len(letters)] * (1 + i // len(letters))


def uses_hole_table(st):
    return not st.get('front') and sum(len(c) for _l, _n, c in hole_groups(st)) > MAX_CALLED_OUT


def _mid(arc):
    """The middle of an arc of the blank."""
    a = (arc['a0'] + arc['a1']) / 2
    return arc['c'][0] + arc['r'] * math.cos(a), arc['c'][1] + arc['r'] * math.sin(a)


def _radius_notes(st, el=None, props=None):
    """[(text, model points on the arcs, (kind, numbers, parts))]: corner radii, outside and inside apart (rule 54)."""
    found = {}
    for edges, cutout in ([] if st.get('front') else [(st['blank']['outer'], False)]) + ([] if st.get('cuts') else [(o, True) for o in st['blank']['openings']]):
        for e in edges:
            if e['kind'] != 'arc' or abs(e['a1'] - e['a0']) > math.radians(200):
                continue
            p = _mid(e)
            outside = not cutout and SM._inside(st['blank']['poly'], (e['c'][0], e['c'][1])) and SM._inside(
                st['blank']['poly'], (e['c'][0] + 0.9 * (p[0] - e['c'][0]), e['c'][1] + 0.9 * (p[1] - e['c'][1])))
            found.setdefault((not outside, round(e['r'], 2)), []).append((p, e['r']))
    out = []
    for (inside, _key), ps in sorted(found.items()):
        r = ps[0][1]
        key = ('radius', (r, float(inside)), (('size', 'Radius', False),))
        own = ownsize.find(el, *key[:2])
        text = ('%dX ' % len(ps) if len(ps) > 1 else '') + ownsize.sized(own, 'size', r, st['units'], props, 'R', kind='rad')
        out.append((ownsize.worded(own, text), [p for p, _r in ps], key))
    found = {}
    for kind, deep, r, p, _c in [(q['kind'], 0.0 if q['odd'] else q.get('deep') or 0.0) + a for q in st['blank']['cuts'] for a in q['radii']] if st.get('cuts') else []:
        found.setdefault((kind != 'slot', round(r, 2), round(deep, 2)), []).append((p, r))
    for (shape, _key, deep), ps in sorted(found.items()):      # counted over the sheet: slot ends, then the arcs of other shapes (rules 53, 81a)
        r = ps[0][1]
        key = ('cut_radius' if shape else 'slot_end', (r, deep) if deep else (r,), (('size', 'Radius', False),) + ((DEEP,) if deep else ()))
        own = ownsize.find(el, *key[:2])
        out.append((ownsize.worded(own, ('%dX ' % len(ps) if len(ps) > 1 else '') + ownsize.sized(own, 'size', r, st['units'], props, 'R') + (
            ' ' + _deep(st, own, deep, props) if deep else '')), [p for p, _r in ps], key))
    return out


def _slot_notes(st, el=None, props=None):
    """[(text, [slots], (kind, numbers, parts))]: the slots' callouts when the engineer picked another way than their end radius (rule 53a). They
    are never in the hole table: the ordinates place every slot."""
    found = {}
    for q in st['blank']['cuts'] if st.get('cuts') and st['slots'] != 'radius' else []:
        if q['kind'] == 'slot' and not slotstyle.in_pair(q['ends'], props):
            found.setdefault(tuple(round(v, 2) for v in slotstyle.size_of(q['ends'], q['w'] / 2, q.get('deep') or 0.0)), []).append(q)
    return [(text, qs, key) for _k, qs in sorted(found.items()) for text, key in [slotstyle.callout(
        el, qs[0]['ends'], qs[0]['w'] / 2, qs[0].get('deep') or 0.0, st['units'], props, bendplaces.units_between(st, *qs[0]['ends']), '%dX ' % len(qs) if len(qs) > 1 else '')]]


def _slot_pairs(st, place, taken, light, el, props, bounds):
    """What `slotstyle.lay` gives for the slots with two dimensions."""
    from .anchors import to_sheet
    rows = [q for q in st['blank']['cuts'] if q['kind'] == 'slot' and slotstyle.in_pair(q['ends'], props)] if st.get('cuts') else []
    jobs = [(tuple(to_sheet(place, *c) for c in q['ends']) + (q['w'] / 2 * place['s'],), slotstyle.pair(
        el, q['ends'], q['w'] / 2, q.get('deep') or 0.0, st['units'], props, bendplaces.units_between(st, *q['ends']))) for q in rows]
    return slotstyle.lay(jobs, taken, light, bounds, to_sheet(place, 0, 0) + to_sheet(place, st['blank']['w'], st['blank']['h'])) if jobs else []


BOUNDS = (12.0, 64.0, TABLE_X - 3.0, 266.0)         # where the callouts may stand


def _bounds(sheet, other, low):
    """The same on this sheet: between the two views each keeps to its side, and the tables are under the right one. low: the bottom of its values."""
    view = beside(sheet)
    if view is None:
        return BOUNDS[:2] + (RIGHT_EDGE,) + BOUNDS[3:] if other else BOUNDS
    mid = view['x'] - TAG_OFF - 5.0
    return (mid, max(BOUNDS[1], low - 1.0), RIGHT_EDGE, BOUNDS[3]) if other else (BOUNDS[0], BOUNDS[1], min(BOUNDS[2], mid), BOUNDS[3])


OVER = 20.0             # a leader off the blank counts as this much longer for each bend line or location line it crosses (rule 108b)
STRIP = 10.0            # and words among the location values as this much
CLEAR = 1.5             # mm on paper between a callout's words and the blank


def _split(rects, box):
    """(the parts of the rectangles inside a box, the parts outside it)."""
    x0, y0, x1, y1 = box
    cut = lambda b, r: (max(b[0], r[0]), max(b[1], r[1]), min(b[2], r[2]), min(b[3], r[3]))
    real = lambda b: b[0] < b[2] and b[1] < b[3]
    far = 1e4
    sides = [(-far, -far, far, y0), (-far, y1, far, far), (-far, y0, x0, y1), (x1, y0, far, y1)]
    return [b for b in (cut(r, box) for r in rects) if real(b)], [b for r in rects for b in (cut(r, s) for s in sides) if real(b)]


LEVEL_GAP = 1.0         # mm: a leader's level end nearer than this to an edge reads as part of it


class _Around:
    """What stands round the blank on paper, for the words that go off it (`_off_blank`). box: the blank's outline. solid: rectangles that words
    and leaders keep off. runs: the location lines over the blank. folds: the bend lines. openings: the holes and cut-outs. strips: where the
    location values stand. holes: [(middle, radius)] of the round ones."""
    holes = rim = ()

    def __init__(self, st, place, solid, lines, strips, box):
        from .anchors import to_sheet
        ring = lambda h: [(h['c'][0] + h['d'] / 2 * math.cos(math.pi * i / 12), h['c'][1] + h['d'] / 2 * math.sin(math.pi * i / 12)) for i in range(24)]
        self.box, self.strips = box, strips
        self.runs, beyond = _split(lines, box)
        self.solid = solid + beyond
        self.folds = [(to_sheet(place, *b['p0']), to_sheet(place, *b['p1'])) for b in st['bends']]
        polys = [[to_sheet(place, *p) for p in poly] for poly in [q['poly'] for q in st['blank']['cuts']] + [ring(h) for h in st['blank']['holes']]]
        self.holes = [(to_sheet(place, *h['c']), h['d'] / 2 * place['s']) for h in st['blank']['holes']]
        self.rim = [(to_sheet(place, *e['a']), to_sheet(place, *e['b'])) for e in st['blank']['outer'] if e['kind'] == 'line']
        self.openings = [(p, (min(q[0] for q in p), min(q[1] for q in p), max(q[0] for q in p), max(q[1] for q in p))) for p in polys]

    def through(self, path):
        """True when a leader runs over a hole or a cut-out. Its arrow ends on an edge, so its first bit does not count."""
        for i, (p, q) in enumerate(leads.legs(path)):
            n = max(1, int(math.dist(p, q) / 0.7))
            for k in range(n + 1):
                at = (p[0] + (q[0] - p[0]) * k / n, p[1] + (q[1] - p[1]) * k / n)
                if math.dist(at, path[0]) > 0.4 and any(b[0] < at[0] < b[2] and b[1] < at[1] < b[3] and SM._inside(poly, at) for poly, b in self.openings):
                    return True
        return False

    def near(self, path):
        """True when a leader grazes a hole it does not point at (rule 27b)."""
        return near_hole(leads.legs(path), self.holes, path[0]) > 0

    def along(self, path):
        """True when the level end of a leader lies on a level edge of the blank, so that the two read as one line."""
        (ax, y), (bx, _y) = path[-2:]
        return any(abs(p[1] - q[1]) < 0.01 and abs(p[1] - y) < LEVEL_GAP and min(max(ax, bx), max(p[0], q[0])) - max(min(ax, bx), min(p[0], q[0])) > LEVEL_GAP
                   for p, q in self.rim)


def _off_blank(words, tips, around, bounds, keep=True):
    """(tip, (x, y)) of a callout whose words stand off the blank's outline on the nearest clear side (handbuilt-cad DRAWING-RULES 108b, its
    `sheetmetal._callout_spot`), or None when no side has room. keep: its leader
    stays HOLE_GAP clear of every other hole and its level end off the blank's edges, tried first. tips: [(point on paper, the paper radius of its hole, or the shape it is on)]."""
    from .autodims import CORNER, _hits, _seg_hits, _text_box, at_corner
    from .callouts import crosses
    x0, y0, x1, y1 = around.box
    near = [t for k in (0, 1) for way in (1, -1) for t in sorted(tips, key=lambda t: way * t[0][k])[:TRY]]
    _a, low, _b, up = _text_box(words, 0.0, 0.0, True)
    places = []
    for tip, r in {t[0]: t for t in near}.values():
        for gap in (4, 8, 14, 24, 40):
            for a in range(-48, 49, 4):
                spots = [(x1 + gap, tip[1] + a, 1), (x0 - gap, tip[1] + a, -1)] + (
                    [(tip[0] + a, y1 + gap + up, 1 if a > 0 else -1), (tip[0] + a, y0 - gap + low, 1 if a > 0 else -1)] if abs(a) > 5 else [])
                places += [(math.dist(tip, (x, y)), tip, r, x, y, side) for x, y, side in spots]
    best = None
    for far, tip, r, x, y, side in sorted(places, key=lambda p: p[0]):
        if best and far >= best[0]:
            break
        t = _text_box(words, x, y, side > 0)
        wide = (t[0] - CLEAR, t[1] - CLEAR, t[2] + CLEAR, t[3] + CLEAR)
        if t[0] < bounds[0] or t[1] < bounds[1] or t[2] > bounds[2] or t[3] > bounds[3] or _hits(wide, around.box) or any(_hits(wide, b) for b in around.solid) or \
                any(_seg_hits(p, q, wide) for p, q in around.folds):
            continue
        path = leads.bent(tip, (x, y), side, max(math.dist(p, tip) for p in r) if isinstance(r, list) else r)
        if isinstance(r, list):
            path[0] = cutouts.edge_toward(r, tip, path[1])
        if leads.problem(path):
            continue
        cost = far + 2 * leads.cost(path) + STRIP * any(_hits(t, b) for b in around.strips)
        if best and cost >= best[0]:
            continue
        legs = leads.legs(path)
        if any(_seg_hits(p, q, b) for p, q in legs for b in around.solid) or around.through(path) or keep and (around.near(path) or around.along(path)):
            continue
        cost += OVER * (sum(any(crosses(p, q, *fold) for p, q in legs) for fold in around.folds) + sum(any(_seg_hits(p, q, b) for p, q in legs) for b in around.runs)) + (
            CORNER * at_corner(legs, [(a, b) for a in (x0, x1) for b in (y0, y1)]))
        if best is None or cost < best[0]:
            best = (cost, tip, r, (x, y))
    return best and best[1:]


def _callouts(st, place, occupied, bounds, apart=True, el=None, props=None, lines=(), around=None):
    """[(line, its leader, (x, y), (kind, numbers, parts))]: one leader note per hole size, slot size and corner radius, on free paper. apart: a note also stays
    off the leaders placed before it (rule 13a); a drawing from before ADR-266 keeps its look till its next issue. lines: the ordinates' lines, which
    the words keep off wherever there is room, a slot's on two lines if need be (rule 62a). around: `_Around`; words that would stand on the blank
    then go off it, where a side has room (rule 108b)."""
    from .anchors import to_sheet
    from .autodims import Grid, _hits, _text_box, best_text
    from .partdims import _leader_boxes
    jobs = []
    mid = (st['blank']['w'] / 2, st['blank']['h'] / 2)
    if not uses_hole_table(st):
        sizes = {h['c']: h['d'] / 2 for h in st['blank']['holes']}
        shapes = {cutouts.inside(q['poly']): q['poly'] for q in st['blank']['cuts']} if st.get('cuts') else {}
        keys = []
        groups = hole_groups(st, el, props, keys)
        for (_letter_, note, cs), key in zip(groups, keys):
            first = sorted(cs, key=lambda c: (mid[0] - c[0]) + 0.6 * (mid[1] - c[1]))[:TRY if st.get('cuts') else 1]
            jobs.append((('%dX ' % len(cs) if len(cs) > 1 else '') + note, first, key, cs))
        size = lambda c: sizes[c] if c in sizes else shapes[c] if c in shapes else min(s['w'] / 2 for s in st['blank']['slots'] if s['c'] == c)
        # a slot or cut-out: the leader ends on its edge
        on = lambda c: (to_sheet(place, *c), c[0] >= mid[0], [to_sheet(place, *p) for p in size(c)] if isinstance(size(c), list) else size(c) * place['s'])
        jobs = [(t, [on(c) for c in first], key, [on(c)[::2] for c in cs]) for t, first, key, cs in jobs]
    for text, qs, key in _slot_notes(st, el, props):
        near = sorted((slotstyle.middle(q['ends']), q['poly']) for q in qs)
        ends = sorted(near, key=lambda q: (mid[0] - q[0][0]) + 0.6 * (mid[1] - q[0][1]))
        jobs.append((text, [(to_sheet(place, *c), c[0] >= mid[0], [to_sheet(place, *p) for p in poly]) for c, poly in ends[:TRY]], key,
                     [(to_sheet(place, *c), [to_sheet(place, *p) for p in poly]) for c, poly in ends]))
    for t in st.get('texts') or []:         # on the flat pattern too, in the words of the Dimensions sheet (rule 50d, ADR-397)
        from .partdims import TEXT_PARTS, text_words
        ends = [p for lp in t['polys'] for p in lp]
        key = ('text', tuple(round((min(p[k] for p in ends) + max(p[k] for p in ends)) / 2, 3) for k in (0, 1)))
        tips = [(to_sheet(place, *cutouts.inside(lp)), [to_sheet(place, *p) for p in lp]) for lp in t['polys']]
        row = [(c, c[0] >= to_sheet(place, *mid)[0], poly) for c, poly in tips]
        jobs.append((text_words(t, ownsize.find(el, *key), st['units'], props), [row[0], row[-1]] if len(row) > 1 else row, key + (TEXT_PARTS,), tips))
    for text, ps, key in _radius_notes(st, el, props):
        p = max(ps, key=lambda p: (p[0] - mid[0]) + 0.6 * (p[1] - mid[1]))
        jobs.append((text, [(to_sheet(place, *p), p[0] >= mid[0], 0.0)], key, [(to_sheet(place, *p), 0.0) for p in ps]))
    placed, light = [], Grid(lines) if lines else None
    holes = [(to_sheet(place, *h['c']), h['d'] / 2 * place['s']) for h in st['blank']['holes']]
    if light and around:
        light.corners = [(around.box[i], around.box[j]) for i in (0, 2) for j in (1, 3)]
    for text, tips, key, all_tips in jobs:
        best = None
        for tip, right, r in tips:
            poly = r if isinstance(r, list) else None
            if poly:
                r = max(math.dist(p, tip) for p in poly)
            # the hole's own rim is no obstacle to its leader (it made a leader leave through the row of sizes below)
            others = [b for b in occupied if max(abs(b[0] - tip[0]), abs(b[2] - tip[0]), abs(b[1] - tip[1]), abs(b[3] - tip[1])) > r + 2 * EDGE]
            for t in dict.fromkeys((text, text.replace(' CENTER TO CENTER', '\nCENTER TO CENTER'))) if lines else (text,):
                got = best_text(t.split('\n'), tip, right, others, bounds, (max(abs(p[1] - tip[1]) for p in poly) if poly else r) + 4.0, light, rad=r, holes=holes)
                if got and (best is None or got[0] + 15 < best[0]):         # one more line, or another hole of the size, for a much nearer place
                    best = got + (t, tip, r, poly)
        if best:
            x, y, text, tip, r, poly = best[1:]
        else:
            tip, _right, r = tips[0]
            poly = r if isinstance(r, list) else None
            x, y = tip[0] + 10.0, tip[1] + 10.0
        if around and _hits(_text_box(text.split('\n'), x, y, tip[0] <= x), around.box):
            off = _off_blank(text.split('\n'), all_tips, around, bounds) or _off_blank(text.split('\n'), all_tips, around, bounds, False)
            if off:
                tip, r, (x, y) = off
                poly = r if isinstance(r, list) else None
                r = max(math.dist(p, tip) for p in poly) if poly else r
        words = text.split('\n')
        occupied.append(_text_box(words, x, y, tip[0] <= x))
        path = leads.bent(tip, (x, y), 1 if tip[0] <= x else -1, r)       # the arrow meets the rim, pointing at the centre
        if poly:
            path[0] = cutouts.edge_toward(poly, tip, path[1])
        placed.append((text, path, (x, y), key))
        if around:
            around.solid.append(occupied[-1])
            around.solid += [b for p, q in leads.legs(path) for b in _leader_boxes(p, q)]
        if apart:
            a, b, c, d = occupied[-1]       # in level strips: a leader through the words costs several lines, not one
            occupied += [(a, b + (d - b) * i / 5, c, b + (d - b) * (i + 1) / 5) for i in range(5)]
            for p, q in leads.legs(path):
                n = max(1, int(math.dist(p, q) / 3.0))
                spots = [(p[0] + (q[0] - p[0]) * i / n, p[1] + (q[1] - p[1]) * i / n) for i in range(n + 1)]
                occupied += [(min(a[0], b[0]) - EDGE, min(a[1], b[1]) - EDGE, max(a[0], b[0]) + EDGE, max(a[1], b[1]) + EDGE)
                             for a, b in zip(spots, spots[1:])]
    return placed


EDGE = 0.5      # mm on paper each side of a drawn edge, so a leader through a corner crosses both its edges
TRY = 3         # how many holes of one size are tried for its leader
CROSSED = 4     # a leader over words or a bend line is this many times as bad as over an edge of the blank (ADR-329)


def _line_boxes(st, place, bends=1):
    """Thin rectangles over the drawn lines, so a callout's text stays off them. bends: how often a bend line counts."""
    from .anchors import to_sheet
    out, folds = [], []
    for edges in [st['blank']['outer']] + st['blank']['cutouts']:
        pts = [to_sheet(place, *p) for p in SM.loop_points(edges)]
        for a, b in zip(pts, pts[1:]):
            n = max(1, int(math.hypot(b[0] - a[0], b[1] - a[1]) / 6.0)) if min(
                abs(a[0] - b[0]), abs(a[1] - b[1])) > 0.5 else 1
            for i in range(n):
                p = (a[0] + (b[0] - a[0]) * i / n, a[1] + (b[1] - a[1]) * i / n)
                q = (a[0] + (b[0] - a[0]) * (i + 1) / n, a[1] + (b[1] - a[1]) * (i + 1) / n)
                out.append((min(p[0], q[0]) - EDGE, min(p[1], q[1]) - EDGE, max(p[0], q[0]) + EDGE, max(p[1], q[1]) + EDGE))
    for b in st['bends']:
        p, q = to_sheet(place, *b['p0']), to_sheet(place, *b['p1'])
        L = max(math.hypot(q[0] - p[0], q[1] - p[1]), 1e-9)
        ex, ey = abs(q[0] - p[0]) / L * 4.0 + 0.2, abs(q[1] - p[1]) / L * 4.0 + 0.2      # with its overrun
        more = (ORD_OFF - 4.0 if bends > 1 and not b['skew'] else 0.0) / 4.0        # and the line to its place, below or on the left
        folds.append((min(p[0], q[0]) - ex - more * (ex - 0.2), min(p[1], q[1]) - ey - more * (ey - 0.2), max(p[0], q[0]) + ex, max(p[1], q[1]) + ey))
    for c in [h['c'] for h in st['blank']['holes']] + [c for c, _r in _marks_of(st)]:        # centre marks
        p = to_sheet(place, *c)
        out.append((p[0] - 2.5, p[1] - 2.5, p[0] + 2.5, p[1] + 2.5))
    return list({tuple(round(v, 3) for v in b): b for b in out + folds}.values()) + folds * (bends - 1)      # an edge counts once


_PLACED = {}
_PAIRS = {}             # the two dimensions of each slot, when the engineer picked them (`slotstyle`)


_TAGS = {}


def _hole_tags(st, place):
    """What `tabletags.settle` gives for the holes of the hole table: each tag at its own hole or cut-out, or led to it (ADR-400)."""
    from .anchors import to_sheet
    from .autodims import Grid
    blank, s = st['blank'], place['s']
    key = repr((st['key'], place['cx'], place['cy'], s, bool(st.get('cuts'))))
    if key not in _TAGS:
        _TAGS.clear()
        shapes = [tuple(to_sheet(place, *h['c'])) + (h['d'] / 2 * s,) for h in blank['holes']]
        shapes += [[tuple(to_sheet(place, *p)) for p in SM.loop_points(lp)] for lp in blank['cutouts'] if not SM._circle_of(lp)]
        rows = []
        for letter, _note, cs in hole_groups(st):
            for n, c in enumerate(cs, 1):
                p = tuple(to_sheet(place, *c))
                own = [q for q in shapes if tabletags.holds(q, p)]
                rows.append(('%s%d' % (letter, n), p, own[0] if own else p + (0.0,)))
        bare = dict(st, blank=dict(blank, cutouts=[], holes=[], cuts=[]))       # the features are outlines: what is left is the blank's edge and the bends
        x0, y0 = to_sheet(place, 0, 0)
        x1, y1 = to_sheet(place, blank['w'], blank['h'])
        _TAGS[key] = tabletags.settle(rows, shapes, Grid(_line_boxes(bare, place)), (x0 - 1.0, y0 - 1.0, x1 + 3.0, y1 + 3.0))
    return _TAGS[key]


def tag_warnings(doc):
    """The line in Checks for hole table tags on the flat pattern that nothing could be done for."""
    from .anchors import view_place
    st = SM.state(doc.properties)
    if st is None or st['blank'] is None or not uses_hole_table(st):
        return []
    at = [view_place(doc, sheet, el) for sheet in doc.sheets for el in sheet.get('elements') or [] if el.get('id') == VIEW]
    return [w for place in at if place for w in tabletags.unclear(_hole_tags(st, place), 'flat pattern')]


def _marks(sh, doc, sheet, st, place, el):
    from .anchors import to_sheet
    from .canvas import draw_hole_callout
    from .draftcheck import _printed
    from .partdims import mark_radii, text_line
    from .viewsheet import center_marks
    u, s = st['units'], place['s']
    x0, y0 = to_sheet(place, 0, 0)
    x1, y1 = to_sheet(place, st['blank']['w'], st['blank']['h'])
    box = (x0, y0, x1, y1)
    table = uses_hole_table(st)
    rows, first = _as_on_views(doc, st, ordinate_rows(st, s, with_holes=not table)), len(sh.items)
    other = bool(st.get('front'))
    if other:
        rows = _other_rows(st, s)
    below, left, above, right = (_ordinate_row(sh, side, place, box, [r for r in rows[k] if r['far'] == far], st, (el, doc.properties))
                                 if far == 0 and not (other and k) or any(r['far'] for r in rows[k]) else 0.0
                                 for side, k, far in (('below', 0, False), ('left', 1, False), ('above', 0, True), ('right', 1, True)))
    lines = ordlines.boxes(sh, first) if st['cuts'] else []
    words = [_printed(it) for it in sh.items[first:] if it[0] == 'tx'] if st['cuts'] else []
    for q in st['blank']['cuts'] if st['cuts'] else []:
        for a, b in q['meet']:              # a rounded corner's sharp point, which its sizes are to
            sh.line(to_sheet(place, *a), to_sheet(place, *b), 'dim')
    if other:
        if SM.origin_on(st['front']):
            sh.txt(x1 + 1.5, y0 - 1.5, '0,0', h=2.2, ha='left', va='top')
    elif SM.origin_on(st):                  # off the metal nothing is written there: the two 0 places show it (rule 81)
        sh.txt(x0 - 1.5, y0 - 1.5, '0,0', h=2.2, ha='right', va='top')     # under the 0.00 beside it
    top = y1 + max(above, 6.0, _tag_room(st)) + 3.0
    title, high = ('FLAT PATTERN, OTHER FACE', 10.0) if other else ('FLAT PATTERN', 5.0)
    if other:
        sh.txt((x0 + x1) / 2, top, '(BLANK TURNED OVER, LEFT TO RIGHT)', h=2.4, va='bottom')
    sh.txt((x0 + x1) / 2, top + high - 5.0, title, h=3.8, bold=True, va='bottom')       # no words under it: the last places give the blank's size, UP and DOWN the side
    tags, edges = [], _line_boxes(dict(st, bends=[]), place)
    for b in st['bends']:
        p, q = to_sheet(place, *b['p0']), to_sheet(place, *b['p1'])
        L = max(math.hypot(q[0] - p[0], q[1] - p[1]), 1e-9)
        d = ((q[0] - p[0]) / L, (q[1] - p[1]) / L)
        sh.line((p[0] - d[0] * OVERRUN, p[1] - d[1] * OVERRUN), (q[0] + d[0] * OVERRUN, q[1] + d[1] * OVERRUN),
                'bend')
        wide, up = text_width_mm(b['id'], 2.8, True) / 2 + 0.8, _runs_up(b)
        if (d[1 if up else 0] < 0) != (other and not up):         # the other face's values stand on the right, so its tags on the left
            q, d = p, (-d[0], -d[1])
        off = TAG_OFF if up else OVERRUN + 1.0 + wide
        spots = [(q[0] + d[0] * (off + on) + (by if up else 0), q[1] + d[1] * (off + on) + (0 if up else by)) for on, by in sorted(
            ((on, by) for on in (0, 2, 4, 6, 8) for by in (0, 2, -2, 4, -4, 6, -6)), key=lambda w: w[0] + abs(w[1]))]
        t = next((t for t in spots if not any(r[0] < t[0] + wide and t[0] - wide < r[2] and r[1] < t[1] + 2.2 and t[1] - 2.2 < r[3] for r in lines + tags + edges)), spots[0])
        sh.txt(t[0], t[1], b['id'], h=2.8, bold=True)       # past the line's top or right end: its place reads at the other end, below or left (rule 82)
        tags.append((t[0] - 3, t[1] - 2.5, t[0] + 3, t[1] + 2.5))
    if table:
        tabletags.draw(sh, _hole_tags(st, place))
        tags += tabletags.boxes(_hole_tags(st, place))
    key = (other, repr(beside(sheet)), st['key'], st.get('see'), repr((doc.properties.get('typed_sizes'), el.get('own'))), st['bend_ends'], st['named'], round(place['cx'], 3), round(place['cy'], 3), round(s, 6))
    if key not in _PLACED:
        around = None
        if len(_PLACED) > (1 if st.get('other') or other else 0):
            _PLACED.clear()
            _PAIRS.clear()
        occupied = [(x0, y0 - below, x1, y0), (x0 - left, y0, x0, y1), (x0, y1, x1, top + 5.0),
                    (x1, y0, x1 + right, y1)] + tags + _line_boxes(st, place)
        if st['cuts']:              # only the words round the blank are in the way, so a leader may go out between them
            half = max(text_width_mm(title, 3.8, True), x1 - x0) / 2 + 1.0         # and the strip beside it: no callout stands at the title's level
            words.append(((x0 + x1) / 2 - half, top - 0.5, (x0 + x1) / 2 + half, top + high))
            occupied = tags + words * CROSSED + _line_boxes(st, place, CROSSED)
            around = _Around(st, place, tags + words, lines, [(x0, y0 - below, x1, y0), (x0 - left, y0, x0, y1), (x0, y1, x1, y1 + above), (x1, y0, x1 + right, y1)], box)
        elif st['bend_ends']:       # the title's own strips: a leader through it costs more than one box (rule 13a, ADR-267)
            half = text_width_mm('FLAT PATTERN', 3.8, True) / 2 + 1.0
            occupied += [((x0 + x1) / 2 - half, top + i, (x0 + x1) / 2 + half, top + 1.0 + i) for i in range(5)]
        bounds = _bounds(sheet, other, y0 - below)
        pairs = _slot_pairs(st, place, tags + words, _line_boxes(st, place) + lines, el, doc.properties, bounds)
        if around:
            around.solid += slotstyle.boxes(pairs)
        occupied += slotstyle.boxes(pairs)
        _PLACED[key] = _callouts(st, place, occupied, bounds, st['bend_ends'], el, doc.properties, lines, around)
        _PAIRS[key] = pairs
    from .autodims import _text_box
    for t in st.get('texts') or []:
        if t['line']:
            text_line(sh, place, t['line'])
    slotstyle.draw(sh, el, _PAIRS.get(key) or [])
    for text, path, (x, y), (k, p, numbers) in _PLACED[key]:
        words = text.split('\n')
        ownsize.hit(sh, el, k, p, text.replace('\n', ' / '), _text_box(words, x, y, path[1][0] <= x), numbers)
        draw_hole_callout(sh, {'x': x, 'y': y, 'ax': path[0][0], 'ay': path[0][1], 'path': path}, words)
    view = next((e for e in sheet['elements'] if e.get('id') == (OTHER_VIEW if other else VIEW)), {})
    if view.get('center_marks', True):
        arcs = [(_mid(e), e['c'], e['r']) for edges in ([] if other else [st['blank']['outer']]) + st['blank']['openings'] for e in edges if e['kind'] == 'arc']
        arcs += [(p, c, r) for q in st['blank']['cuts'] for r, p, c in q['radii']] if st.get('cuts') else []
        have = [c for c, _r in _marks_of(st)] + [c for c, _r, _a in center_marks(_lines(st), s)]
        mark_radii(sh, [(to_sheet(place, *p), to_sheet(place, *c), r * s) for p, c, r in arcs],
                   [path[0] for _t, path, _at, (k, _p, _n) in _PLACED[key] if k in ('radius', 'cut_radius')], [to_sheet(place, *c) for c in have])


# ---------------------------------------------------------------- tables
def draw_table(sh, x0, ytop, cols, header, rows, title=None, h=2.2):
    """A ruled table with an optional title row; text shrinks to its column. Returns the bottom y."""
    from .symbols import draw_line, has_symbols, line_width
    W, y = sum(cols), ytop
    if title:
        sh.txt(x0 + W / 2, y - ROW_H / 2, title, h=2.6, bold=True)
        y -= ROW_H
        sh.line((x0, y), (x0 + W, y), 'thin')
    y_head = y
    edges = [x0]
    for c in cols:
        edges.append(edges[-1] + c)
    for i, row in enumerate([header] + list(rows)):
        for k, cell in enumerate(row):
            size = 1.9 if i == 0 else h
            if i and has_symbols(str(cell)):       # a callout with drawn symbols (counterbore, depth), left in its cell
                size = min(size, size * (cols[k] - 2.0) / max(line_width(str(cell), size), 1e-6))
                draw_line(sh, edges[k] + 1.0, y - ROW_H / 2 - size * 0.36, str(cell), size)
                continue
            wide = text_width_mm(str(cell), size, i == 0)
            size = min(size, size * (cols[k] - 1.5) / max(wide, 1e-6))
            sh.txt((edges[k] + edges[k + 1]) / 2, y - ROW_H / 2, cell, h=size, bold=(i == 0 or k == 0))
        y -= ROW_H
        sh.line((x0, y), (x0 + W, y), 'thin')
    for e in edges[1:-1]:
        sh.line((e, y_head), (e, y), 'thin')
    sh.pl([(x0, ytop), (x0 + W, ytop), (x0 + W, y), (x0, y)], 'tb', closed=True)
    sh.tables.append((x0, y, x0 + W, ytop))
    return y


def cell_box(x0, ytop, cols, row, col):
    """(x0, y0, x1, y1) of a cell of a titled `draw_table`; row 0 is the first under the header."""
    x, y = x0 + sum(cols[:col]), ytop - ROW_H * (2 + row)
    return (x, y - ROW_H, x + cols[col], y)


def direction_lines(st, doc=None):
    """What the bend table says about UP and DOWN, which are read on this sheet itself (rule 83). A bend that came with no direction sends
    the shop to the formed views."""
    no = [b['id'] for b in st['bends'] if st['named'] and not b['dir']]
    return (['UP = TOWARD VIEWER.'] if len(no) < len(st['bends']) else []) + (['- = BEND AS SHOWN ON SHEET %d.' % (SM.top_sheet(doc) or 1)] if no else [])


def bend_rows(st, el=None, props=None, keys=None):
    """The bend table's rows. The radius is the model's own; the allowance and deduction are worked out from it with one place more
    (rules 50a, 83, ADR-295). keys: a list that gets [(column, kind, numbers, parts)] of each row's sizes."""
    u, k, t = st['units'], st['k'], st['t_mm']
    out, ids = [], [] if keys is None else keys
    for b in st['bends']:
        at, row = [(p + q) / 2 for p, q in zip(b['p0'], b['p1'])], []
        ids.append(row)

        def own(col, kind, name, angle=False, zeros=True):
            row.append((col, kind, at, (('size', name, angle, zeros),)))
            return ownsize.find(el, kind, at)
        a = own(2, 'angle', 'Angle', True)
        cells = [b['id'], b['dir'] or '-', ownsize.worded(a, ownsize.angled(a, 'size', b['angle']))]
        if SM.mixed_radii(st):
            out.append(cells + ['SEE MODEL', '-', '-'])
            continue
        r = SM.bend_radius(st, b)
        if r is None or not st['k_from']:       # nothing made up in their place (rules 78 and 83)
            own(3, 'bend_radius', 'Inside radius')
            out.append(cells + ['NOT READ' if r is None else 'R' + num(r, bent(u)), '-', '-'])
            continue
        ded = G.bend_deduction(b['angle'], r, t, k)
        mine = own(3, 'bend_radius', 'Inside radius')
        cells += [ownsize.worded(mine, ownsize.sized(mine, 'size', r, bent(u), props, 'R', kind='rad'))]
        for col, kind, name, v in ((4, 'allowance', 'Bend allowance', G.bend_allowance(b['angle'], r, t, k)), (5, 'deduction', 'Bend deduction', ded)):
            mine = own(col, kind, name, zeros=False) if v is not None else {}
            cells.append('-' if v is None else ownsize.worded(mine, ownsize.sized(mine, 'size', v, tight(u), props)))
        out.append(cells)
    return out


BEND_SIZES = ('angle', 'bend_radius', 'allowance', 'deduction')


def follow_bends(doc, before):
    """The model changed: what the engineer typed on a bend's sizes goes along with the bend (ADR-295). A bend is the same one when
    as many are left and it is the nearest, by its share of the blank, in the same direction; else nothing is guessed, and Checks
    says what no longer prints. before: `sheetmetal.state` from before the change."""
    after = SM.state(doc.properties)
    if not before or not after or not before['bends'] or len(before['bends']) != len(after['bends']):
        return

    def spots(st):
        return [([(p + q) / 2 for p, q in zip(b['p0'], b['p1'])], b['upright'], (st['blank']['w'], st['blank']['h'])) for b in st['bends']]
    old, new = spots(before), spots(after)

    def far(a, b):
        return math.dist(*([v / w for v, w in zip(at, wide)] for at, _up, wide in (a, b))) + 9.0 * (a[1] != b[1])
    best = [min(range(len(new)), key=lambda i: far(o, new[i])) for o in old]
    if len(set(best)) < len(best) or any(far(o, new[i]) > .5 for o, i in zip(old, best)):
        return
    for sheet in doc.sheets:
        for el in sheet.get('elements') or []:
            for own in el.get('own') or [] if el.get('type') == 'flat_item' else ():
                if own['k'] in BEND_SIZES:
                    i = next((i for i, o in enumerate(old) if math.dist(o[0], own['p']) < ownsize.NEAR), None)
                    own['p'] = own['p'] if i is None else list(new[best[i]][0])


def _bends(sh, st, x, y, doc=None, el=None):
    if not st['bends']:
        return y
    keys = []
    rows = bend_rows(st, el, doc.properties if doc else None, keys)
    heads = ['BEND', 'DIRECTION', 'ANGLE', 'INSIDE R', 'BEND ALLOW.', 'BEND DEDUCT.']
    cols = _room(BEND_COLS, heads, rows) if (el or {}).get('own') else BEND_COLS
    _cells(sh, el, x, y, cols, rows, keys)
    y = draw_table(sh, x, y, cols, heads, rows, title='BEND TABLE')
    lines = direction_lines(st, doc) + (slant_lines(st) if st['named'] else [])
    for i, line in enumerate(lines):
        sh.txt(x, y - 1.5 - 3.6 * i, line, h=2.2, ha='left', va='top')
    return y - 9.0 - 3.6 * (len(lines) - 1)


def _room(cols, heads, rows):
    """The column widths with room for what the engineer typed in a cell, taken from the columns with room to spare. The table
    keeps its width."""
    need = [max(text_width_mm(str(r[i]), 1.9 if r is heads else 2.2, r is heads or not i) for r in [heads] + rows) + 2.0 for i in range(len(cols))]
    short, spare = [max(0.0, n - c) for n, c in zip(need, cols)], [max(0.0, c - n) for n, c in zip(need, cols)]
    if not sum(short):
        return cols
    part = min(1.0, sum(spare) / sum(short))
    return tuple(c + a * part - (b * sum(short) * part / sum(spare) if sum(spare) else 0.0) for c, a, b in zip(cols, short, spare))


def _cells(sh, el, x, y, cols, rows, keys):
    """Note the sizes of a table's cells for the editor. keys: [(column, kind, numbers, parts)] for each row."""
    for r, (row, marks) in enumerate(zip(rows, keys)):
        for col, k, p, numbers in marks if el else ():
            ownsize.hit(sh, el, k, p, row[col], cell_box(x, y, cols, r, col), numbers)


HOLE_SIZE_W = 60.0      # the SIZE column: the table then fills the column's 115 mm
HOLE_FLOOR = 80.0       # a one-piece table must end above this, so the grain mark and notes keep their room


def _holes(sh, st, x, y, doc=None, el=None):
    """The hole table. With SIZE in the table when it fits the column in one piece (handbuilt-cad DRAWING-RULES 52,
    ADR-229); a longer one is split in two halves side by side, which leaves no room for SIZE, so the sizes are
    listed under it by tag range."""
    from .symbols import draw_line, has_symbols
    if not uses_hole_table(st):
        return y
    rows, marks, sizes, u, keys, props = [], [], [], st['units'], [], doc.properties if doc else None
    for (letter, note, cs), key in zip(hole_groups(st, el, props, keys), keys):
        note = note.replace('\n', ' / ')
        for i, c in enumerate(cs, 1):
            own = [ownsize.find(el, k, c) for k in 'xy']
            rows.append(['%s%d' % (letter, i)] + [ownsize.worded(o, ownsize.sized(o, 'size', v, bendplaces.units_at(st, c, k), props)) for k, (o, v) in enumerate(zip(own, c))] + [note])
            marks.append([(1, 'x', c, (('size', 'X', False),)), (2, 'y', c, (('size', 'Y', False),)), (3,) + key])
        sizes.append('%s%s: %s' % (letter + '1', ' - %s%d' % (letter, len(cs)) if len(cs) > 1 else '', note))
    if y - (len(rows) + 2) * ROW_H >= HOLE_FLOOR:
        _cells(sh, el, x, y, HOLE_COLS + (HOLE_SIZE_W,), rows, marks)
        return draw_table(sh, x, y, HOLE_COLS + (HOLE_SIZE_W,), ['TAG', 'X LOC', 'Y LOC', 'SIZE'], rows,
                          title='HOLE TABLE') - 5.0
    rows = [r[:3] for r in rows]
    half = (len(rows) + 1) // 2
    for i, at in enumerate((0, half)):
        _cells(sh, el, x + i * (sum(HOLE_COLS) + 5), y, HOLE_COLS, rows[at:at + half], [m[:2] for m in marks[at:at + half]])
    bottoms = [draw_table(sh, x + i * (sum(HOLE_COLS) + 5), y, HOLE_COLS, ['TAG', 'X LOC', 'Y LOC'], part,
                          title='HOLE TABLE' if i == 0 else 'HOLE TABLE (CONTINUED)')
               for i, part in enumerate((rows[:half], rows[half:])) if part]
    y = min(bottoms) - 1.5
    for t, (k, p, numbers) in zip(sizes, keys):
        draw_line(sh, x, y - 2.2, t, 2.2) if has_symbols(t) else sh.txt(x, y, t, h=2.2, ha='left', va='top')
        if el:
            ownsize.hit(sh, el, k, p, t, (x, y - 3.0, x + text_width_mm(t, 2.2), y + 0.4), numbers)
        y -= 3.8
    return y - 5.0


def _numbered(sh, x, y, title, lines, width):
    from .canvas import _wrap
    sh.txt(x, y, title, h=2.8, ha='left', va='top', bold=True)
    y -= 5.5
    for i, t in enumerate(lines, 1):
        body = _wrap(t, width - 7.0, TEXT)
        sh.txt(x, y, '%d.' % i, h=TEXT, ha='left', va='top')
        sh.txt(x + 7.0, y, '\n'.join(body), h=TEXT, ha='left', va='top')
        y -= len(body) * TEXT * 1.6 + 1.0
    return y


def _grain(sh, x, y, axis):
    from .canvas import _arrow
    if axis == 'x':
        a, b, d = (x, y - 2), (x + 30, y - 2), (1, 0)
    else:
        a, b, d = (x + 4, y - 22), (x + 4, y), (0, 1)
    sh.line(a, b, 'thin')
    _arrow(sh, b, *d)
    _arrow(sh, a, -d[0], -d[1])
    sh.txt(b[0] + 3 if axis == 'x' else x + 7, (a[1] + b[1]) / 2, 'GRAIN (ROLLING DIRECTION)', h=TEXT, ha='left')
    return a[1] - 7.0


def draw_item(sh, doc, sheet, el):
    """One flat_item. The column on the right stacks in order: bend table, hole table, grain arrow."""
    from .anchors import view_place
    st = SM.state(doc.properties)
    if st is None or st['blank'] is None:
        return
    if st['holes']:
        from .partdims import dims_sheets
        st = dict(st, see='SHEET %d' % (doc.sheets.index(next(iter(dims_sheets(doc)), doc.sheets[0])) + 1))
    part = el.get('part')
    if part in ('other', 'other_note'):
        st = st['other']
        if st is None:
            return
    if part == 'other_note':
        _numbered(sh, NOTES_XY[0], NOTES_XY[1], 'NOTES:', ['THIS VIEW SIZES ONLY WHAT IS CUT FROM THIS FACE. ALL OTHER SIZES: SHEET %d.' % (
            next((i for i, one in enumerate(doc.sheets, 1) if one.get('id') == SHEET), 1))], NOTES_W)
        return
    if part in ('marks', 'other'):
        view = next((e for e in sheet.get('elements') or [] if e.get('id') == el.get('view')), None)
        place = view_place(doc, sheet, view) if view is not None else None
        if place:
            _marks(sh, doc, sheet, st, place, el)
        return
    if part == 'notes':
        _numbered(sh, NOTES_XY[0], NOTES_XY[1], 'NOTES:', SM.flat_notes(doc.properties, doc), NOTES_W)
        return
    if part != 'tables':
        return
    _column(sh, st, doc, el, table_top(sheet, st))


def _column(sh, st, doc=None, el=None, top=TABLE_TOP):
    y = _holes(sh, st, TABLE_X, _bends(sh, st, TABLE_X, top, doc, el), doc, el)
    if st['answers'].get('grain'):          # only a direction the engineer set (rule 85)
        y = _grain(sh, TABLE_X, y, st['answers']['grain'])
    return y


def column_bottom(st, top=TABLE_TOP):
    """How far down the right-hand column reaches (for the check that it clears the strip)."""
    from .canvas import Sheet
    return _column(Sheet(), st, top=top)
