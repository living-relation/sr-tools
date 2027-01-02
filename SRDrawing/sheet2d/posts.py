"""Outside diameters: a round post, boss, disc or shaft, and the chamfer round its end (handbuilt-cad DRAWING-RULES 49a, 50b and its `posts.py`; ADR-394).

A diameter is called out only in the view that shows its full circle, never in a side view. One that no end view shows, a neck between two larger ends or
a groove inside a bore, gets a section along it (`cutview`), which shows its profile. Where a post starts and ends, and the chamfer round its end, are
sized in a view from the side. `doc.properties['posts']` keeps what the model has; `give` shares it out over the views of the Dimensions sheets."""
import math
import re

from . import letters
from .features import DIA, num
from .units import shown_units

KEY = 'posts'
MIN_R = 0.6             # model mm: nothing smaller gets a callout, as for a radius
CHAMFER_MAX = 6.0       # model mm along the slant: a longer cone is a shape of its own, not a chamfer
SAME = 0.05
# by axis: the usual end view and the one from behind it, and the views from the side in the order they are asked
ROUND = (('right', 'left'), ('front', 'back'), ('top', 'bottom'))
SIDE = (('front', 'top', 'back', 'bottom'), ('right', 'top', 'left', 'bottom'), ('front', 'right', 'back', 'left'))


def _dot(a, b):
    return sum(x * y for x, y in zip(a, b))


def _at(q, t):
    return [b + (t if i == q['ax'] else 0.0) for i, b in enumerate(q['base'])]


def _way(q):
    return tuple(1.0 if i == q['ax'] else 0.0 for i in range(3))


def read(doc, rounds, unread=()):
    """Keep the full round outside faces of the model with the drawing, and the grooves inside its bores that no hole callout gives. A bent part
    has none: its flat pattern and bend table give its sizes. rounds: `round_faces_of`, unread: its holes' (axis, what, why, how many)."""
    from .formedpart import flat_of
    doc.properties.pop(KEY, None)
    if flat_of(doc):
        return
    words = [(str(a), float(m.group(1))) for a, what, _why, _n in unread or () for m in [re.match(DIA + r'([\d.]+) bore\b', str(what))] if m]
    text, out = letters.boxes(doc.properties), []
    for f in rounds or []:
        ax = max(range(3), key=lambda i: abs(f['d'][i]))
        if f['r'] < MIN_R or f['concave'] and not any(a == 'XYZ'[ax] and abs(d - 2 * f['r']) < 0.02 for a, d in words):
            continue
        for land in f.get('lands') or []:
            q = {'ax': ax, 'base': [0.0 if i == ax else round(float(c), 5) for i, c in enumerate(f['base'])], 'r': round(float(f['r']), 5),
                 't': [float(t) for t in land['t']], 'in': bool(f['concave']), 'seen': [bool(s) for s in land['seen']], 'ch': land['ch']}
            box = [c + (q['t'][k] if i == ax else s * q['r']) for k, s in ((0, -1), (1, 1)) for i, c in enumerate(q['base'])]
            if not letters.inside(box, text):
                out.append(q)
    if out:
        doc.properties[KEY] = out


def outside(doc):
    return [q for q in doc.properties.get(KEY) or [] if not q['in']]


def _groups(doc):
    """[[posts of one axis and one size]], as one callout counts them."""
    out = {}
    for q in outside(doc):
        out.setdefault((q['ax'], round(q['r'], 3)), []).append(q)
    return list(out.values())


def _spot(q):
    return tuple(round(c, 2) for c in q['base'])


def plan(doc, name, other):
    """(what the end view `name` calls out, what the one from behind it does): a count is of what its view shows (rule 54). The usual view when it shows
    them all, else the one from behind when that one does, else each its own."""
    ours, theirs = [], []
    for qs in _groups(doc):
        if ROUND[qs[0]['ax']] != (name, other):
            continue
        near = [q for q in qs if q['seen'][_hi(name)]]
        far = [q for q in qs if q['seen'][_hi(other)]]
        if len(near) == len(qs) or len(far) < len(qs):
            ours += near
            theirs += [q for q in far if q not in near]
        else:
            theirs += far
    return ours, theirs


def _hi(name):
    """0 when the view looks at the low end of its axis, 1 at the high end."""
    from .anchors import view_basis
    return int(sum(view_basis({'geom': {'name': name}})[0]) > 0)


def give(doc, facts, geoms):
    """Note on each view which circles it calls out, where nothing has to be placed because the part itself is round about that axis, and the chamfers it
    shows from the side. facts, geoms: {view name: ...}."""
    from .anchors import view_basis
    from .partdims import BEHIND
    for f in facts.values():
        for key in ('posts', 'middle', 'chamfers'):
            f.pop(key, None)
    if not outside(doc):
        return
    bases = {name: view_basis({'geom': geoms[name]}) for name in facts}
    flat = lambda name, p: [round(_dot(p, bases[name][1]), 5), round(_dot(p, bases[name][2]), 5)]

    def wide(name, q):
        u0, u1, v0, v1 = geoms[name]['extent']
        return [bool(abs(b - a - 2 * q['r']) < 0.01) for a, b in ((u0, u1), (v0, v1))]
    for name, other in BEHIND.items():
        for view, rows in zip((name, other), plan(doc, name, other)):
            if view not in facts:
                continue
            spots = {(_spot(q), q['r']): q for q in rows}       # two equal lands on one axis are one circle
            facts[view]['posts'] = [flat(view, q['base']) + [q['r'], wide(view, q)] for q in spots.values()]
            facts[view]['middle'] = [flat(view, q['base']) + [wide(view, q)] for q in outside(doc) if ROUND[q['ax']] == (name, other) and any(wide(view, q))]
    for (ax, along, across), rows in chamfers(doc).items():
        for name in (n for n in SIDE[ax] if n in facts):
            tips = [_slant(geoms[name], bases[name], q, c) for q, c in rows]
            if all(tips):
                facts[name].setdefault('chamfers', []).append([along, across, [list(t) for t in tips]])
                break
    for name, f in facts.items():       # the far edge of a chamfer is no size of its own
        for q in outside(doc):
            for c in q['ch']:
                if (math.hypot(c[0], c[1]) <= CHAMFER_MAX):
                    for k in (0, 1):
                        way = _dot(_way(q), bases[name][1 + k])
                        if abs(way) > 0.999:
                            f['sides'][k] = sorted(set(f['sides'][k]) | {round(way * q['t'][1 if c[4] else 0], 5)})


def chamfers(doc):
    """{(axis, along, across): [(post, its chamfer)]}"""
    out = {}
    for q in outside(doc):
        for c in q['ch']:
            if math.hypot(c[0], c[1]) <= CHAMFER_MAX:
                out.setdefault((q['ax'], round(c[0], 3), round(c[1], 3)), []).append((q, c))
    return dict(sorted(out.items()))


def _slant(geom, basis, q, c):
    """The middle of the slanted edge a view draws for a chamfer, the upper right one of the two when it shows both, or None."""
    toward, right, up = basis
    d = _way(q)
    side = [toward[1] * d[2] - toward[2] * d[1], toward[2] * d[0] - toward[0] * d[2], toward[0] * d[1] - toward[1] * d[0]]
    out = []
    for s in (1, -1):
        p = [a + s * c[3] * n for a, n in zip(_at(q, c[2]), side)]
        p = (_dot(p, right), _dot(p, up))
        if _on_line(geom, p):
            out.append(p)
    return max(out, default=None)


def _on_line(geom, p, tol=0.08):
    from .anchors import snap_index
    for e in snap_index(geom).edges:
        (ax, ay), (bx, by) = e['a'][:2], e['b'][:2]
        run = math.hypot(bx - ax, by - ay)
        if e['style'] == 'vis' and run > 1e-6:
            f = ((p[0] - ax) * (bx - ax) + (p[1] - ay) * (by - ay)) / run ** 2
            if -1e-3 <= f <= 1 + 1e-3 and math.hypot(ax + f * (bx - ax) - p[0], ay + f * (by - ay) - p[1]) <= tol:
                return True
    return False


def drawn(geom, facts, arcs):
    """[{'c', 'r', 'whole', 'at'}]: the circles of `facts` that the view draws. at: a point on it where only a piece shows. arcs: the view's visible arcs."""
    out = []
    circles = [ln for ln in geom.get('lines') or [] if ln.get('kind') == 'circle' and (ln.get('style') or 'vis') == 'vis']
    for u, v, r, whole in facts.get('posts') or []:
        on = lambda ln: math.dist(ln['c'], (u, v)) < SAME and abs(ln['r'] - r) < 0.03
        if any(on(ln) for ln in circles):
            out.append({'c': (u, v), 'r': r, 'whole': whole, 'at': None})
            continue
        piece = max((a for a in arcs if on(a)), key=lambda a: abs(a['a1'] - a['a0']), default=None)
        if piece:
            m = (piece['a0'] + piece['a1']) / 2
            out.append({'c': (u, v), 'r': r, 'whole': whole, 'at': (u + r * math.cos(m), v + r * math.sin(m))})
    return out


def centred(facts, c, k=None):
    """True when a point of a view stands on the axis of the part itself, so there is nothing to place along axis k (k None: for a hole, both ways)."""
    return any(math.dist(m[:2], c) < 0.02 and (all(m[2]) if k is None else m[2][k]) for m in facts.get('middle') or [])


def typed(doc, r=None, leg=None):
    """True when the engineer's own dimension or words give this diameter, or this chamfer: it is not said twice."""
    from .partdims import _said
    for sheet in doc.sheets:
        for el in sheet.get('elements') or []:
            if el.get('type') != 'dim':
                continue
            if r and el.get('measure') == 'diameter' and any(isinstance(a, dict) and a.get('r') and abs(float(a['r']) - r) < 0.03 for a in (el.get('anchors') or {}).values()):
                return True
            if leg and el.get('measure') == 'chamfer' and abs(float(el.get('leg') or 0.0) - leg) < 0.02:
                return True
    units = shown_units(doc.properties)
    size = re.escape(num(2 * r, units, kind='dia') if r else num(leg, units))
    return bool(re.search('[' + DIA + '\u00d8] ?' + size + r'(?![\d.]*\d)' if r else r'(?<![\d.])' + size + r' ?X ?[\d.]+ ?\u00b0', _said(doc)))


# ---------------------------------------------------------------- what no end view shows
def hidden(doc):
    """The diameters that get a section along them: a neck that larger ends cover both ways, and a groove inside a bore."""
    return [q for q in doc.properties.get(KEY) or [] if q['in'] or not any(q['seen']) and not typed(doc, q['r'])]


def with_lands(doc, features):
    """The model's holes, and after them each of `hidden` as `cutview` reads a hole: 'land' tells them apart."""
    rows = [{'land': [q['in'], q['r']], 'dir': _way(q), 'center': _at(q, sum(q['t']) / 2), 'ends': [_at(q, t) for t in q['t']], 'dia': 2 * q['r'],
             'depth': None, 'through': False, 'open': 1, 'axis': 'XYZ'[q['ax']], 'steps': []} for q in hidden(doc)]
    return dict(features or {}, holes=list((features or {}).get('holes') or []) + rows) if rows else features


def in_sections(doc):
    """[[inside, radius, how many]] that the sections of `cutview` call out."""
    return [list(land[:2]) + [int(e.get('count') or 1)] for s in doc.sheets for e in s.get('elements') or [] if e.get('type') == 'hole'
            for land in [(e.get('feature') or {}).get('land')] if land]


def gives_bore(doc, dia):
    """True when a section gives the groove of this diameter."""
    return any(inside and abs(2 * r - dia) < 0.02 for inside, r, _n in in_sections(doc))


def unsized(doc, parts):
    """What the drawing says nowhere, for Checks: outside diameters and the chamfers round their ends."""
    from .partdims import BEHIND, IDENTS
    units, out, cut = shown_units(doc.properties), [], in_sections(doc)
    there = {view['id']: what for _el, view, _place, what in parts}
    for qs in _groups(doc):
        r = qs[0]['r']
        if typed(doc, r):
            continue
        name = ROUND[qs[0]['ax']][0]
        given = [q for view, rows in zip((name, BEHIND[name]), plan(doc, name, BEHIND[name])) for q in rows
                 if any(abs(b['r'] - r) < 0.01 for b in (there.get(IDENTS[view]) or {}).get('bosses') or [])]
        left = len(qs) - len(given) - sum(n for inside, s, n in cut if not inside and abs(s - r) < 0.01)
        if left > 0:
            out.append('%s%s%s outside diameter has no size: no view on the drawing shows its full circle and no section its profile. Add a view that looks '
                       'at its end, or a section along it' % ('%dX ' % left if left > 1 else '', DIA, num(2 * r, units, kind='dia')))
    shown = {(round(c[0], 3), round(c[1], 3)) for what in there.values() for c in what.get('chamfers') or []}
    for (_ax, along, across), rows in chamfers(doc).items():
        if (along, across) not in shown and not typed(doc, leg=across):
            out.append('the %s chamfer round %s outside diameter%s has no size: no view shows all of them from the side. Add one with Smart dimension'
                       % (words(along, across, units), 'an' if len(rows) == 1 else '%d' % len(rows), '' if len(rows) == 1 else 's'))
    return out


def words(along, across, units, own=None, props=None):
    """`1.5 X 45°`, else the length along the axis and the angle from it."""
    from . import ownsize
    even = abs(along - across) < 0.01
    return '%s X %s' % (ownsize.sized(own, 'size', across if even else along, units, props, kind='cham'),
                        ownsize.angled(own, 'angle', 45.0 if even else round(math.degrees(math.atan2(across, along)), 2)))


def from_the_side(doc, name):
    """A diameter the engineer typed in a plain view from the side (rule 49a): [(line, sheet, item)]."""
    from .anchors import to_model, view_basis, view_place
    from .annotate import TEXT_FIELDS
    from .richtext import plain_text
    rows, out, units = outside(doc), [], shown_units(doc.properties)
    for sheet in doc.sheets if rows else ():
        views = [(v, view_place(doc, sheet, v)) for v in sheet.get('elements') or [] if v.get('type') == 'view' and v.get('kind') in (None, 'standard')]
        for el in sheet.get('elements') or []:
            if el.get('type') == 'dim':
                said, pts = ' '.join(str(el.get(k) or '') for k in TEXT_FIELDS), [(el['x1'], el['y1']), (el['x2'], el['y2'])] if 'x1' in el else []
            elif el.get('type') == 'text_note' and el.get('ax') is not None:
                said, pts = plain_text(el.get('paras')), [(el['ax'], el['ay'])]
            else:
                continue
            if not pts or not re.search('[' + DIA + '\u00d8]', said):
                continue
            for _v, place in views:
                basis = view_basis(place) if place else None
                if basis and any(_beside(basis, q, [to_model(place, *p) for p in pts]) and (el['type'] == 'dim' or num(2 * q['r'], units, kind='dia') in said) for q in rows):
                    out.append(('%s gives a diameter from the side: put it on the full circle, or in a section along it' % name(sheet, el), sheet, el))
                    break
    return out


def _beside(basis, q, pts):
    """True when each of these points of a view stands on the outline of a post the view sees from the side."""
    d = _way(q)
    k = next((i for i in (0, 1) if abs(_dot(d, basis[1 + i])) > 0.999), None)
    if k is None:
        return False
    way, c = _dot(d, basis[1 + k]), _dot(q['base'], basis[2 - k])
    return all(abs(abs(p[1 - k] - c) - q['r']) < SAME and q['t'][0] - SAME <= p[k] * way <= q['t'][1] + SAME for p in pts)
