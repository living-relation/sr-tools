"""Round-bottom grooves that no view shows from their end (handbuilt-cad DRAWING-RULES 54c and its `troughs.py`; Dan 2027-01-02, ADR-398).

Both ends of such a groove and its center line are placed in the view that faces it: the front, top or right view, else the one from behind, which is added
for it. Its radius is called out in a section across it (`cutview`), with its center marked; under 2 mm on paper in an enlarged view of the section
beside it. Equal grooves side by side share a section and a count; grooves in line get a section each. Where the center lies below the face, the section
gives its height too. A radius the engineer typed wins. `doc.properties['grooves']` keeps what the model has."""
import math

from .features import _dot

KEY = 'grooves'
MIN_R = 0.6             # model mm: nothing smaller gets a callout, as for a radius
ROOM = 45.0             # sheet mm: the largest circle an enlarged view of several grooves gets
ACROSS = 10.5           # sheet mm: how large an enlarged radius is drawn at most


def _cross(a, b):
    return (a[1] * b[2] - a[2] * b[1], a[2] * b[0] - a[0] * b[2], a[0] * b[1] - a[1] * b[0])


def _way(g):
    return tuple(1.0 if i == g['ax'] else 0.0 for i in range(3))


def _at(g, t):
    return [c + (t if i == g['ax'] else 0.0) for i, c in enumerate(g['base'])]


def read(doc, rounds):
    """Keep the model's grooves that no view along them shows. Bent sheet metal has none, and one whose radius the engineer typed needs none."""
    from . import letters
    from .formedpart import flat_of
    from .partdims import radius_given
    doc.properties.pop(KEY, None)
    if flat_of(doc):
        return
    out, given, text = [], radius_given(doc), letters.boxes(doc.properties)
    for f in rounds or []:
        g = f.get('groove')
        if not g or f['r'] < MIN_R or given(f['r']):
            continue
        ax = max(range(3), key=lambda i: abs(f['d'][i]))
        row = {'ax': ax, 'base': [0.0 if i == ax else round(float(c), 5) for i, c in enumerate(f['base'])], 'r': round(float(f['r']), 5),
               'open': [round(float(c), 6) + 0.0 for c in g['open']], 'runs': [[round(float(t), 5) for t in run] for run in g['runs']]}
        ends = [_at(row, t) for t in (row['runs'][0][0], row['runs'][-1][1])]
        box = [f_(p[i] for p in ends) + s * (0.0 if i == ax else row['r']) for f_, s in ((min, -1), (max, 1)) for i in range(3)]
        if not letters.inside(box, text):
            out.append(row)
    if out:
        doc.properties[KEY] = out


def _all(doc):
    return doc.properties.get(KEY) or []


def turned(doc, other):
    """True when a groove opens toward the reader of the view from behind called `other`."""
    from .project import basis_of
    return any(_dot(g['open'], basis_of(other)[0]) > 0.999 for g in _all(doc))


def give(doc, facts, geoms):
    """Note on each view the grooves it looks straight into: [[0 | 1, the axis of the page it runs along, its center line on the other one, radius, [[from, to]]]]."""
    from .anchors import view_basis
    from .posts import _on_line
    for name, f in facts.items():
        f.pop('troughs', None)
        basis, rows = view_basis({'geom': geoms[name]}), []
        for g in _all(doc):
            if _dot(g['open'], basis[0]) < 0.999:
                continue
            k = 0 if abs(_dot(_way(g), basis[1])) > 0.999 else 1
            way, c = _dot(_way(g), basis[1 + k]), _dot(g['base'], basis[2 - k])
            runs = sorted(sorted(way * t for t in run) for run in g['runs'])
            mid = (runs[0][0] + runs[0][1]) / 2
            if any(_on_line(geoms[name], (mid, c + s * g['r']) if k == 0 else (c + s * g['r'], mid)) for s in (1, -1)):
                rows.append([k, round(c, 5), g['r'], [[round(t, 5) for t in run] for run in runs]])
        if rows:
            f['troughs'] = rows


def sides(rows):
    """The grooves of a view as `partdims._edge_positions` takes a slot: their sides get no size, the center and the radius give them."""
    out = []
    for k, c, r, runs in rows:
        for a, b in runs:
            p, q, m = ((a, c), (b, c), ((a + b) / 2, c)) if k == 0 else ((c, a), (c, b), (c, (a + b) / 2))
            out.append({'ends': (p, q), 'c': m, 'r': r, 'l': b - a + 0.1})
    return out


def places(rows, k):
    """[(place along axis k of the view, where on the other axis, name)]: the ends of each run, and the center line."""
    out = []
    for j, c, _r, runs in rows:
        out += [(t, c, 'EDGE') for run in runs for t in run] if j == k else [(c, runs[0][0], 'CENTER')]
    return out


def is_one(doc, basis, c, r):
    """True when a round corner at c of a view along it is one of these grooves."""
    return any(abs(g['r'] - r) < 0.015 and abs(_dot(_way(g), basis[0])) > 0.999 and math.dist(c, (_dot(g['base'], basis[1]), _dot(g['base'], basis[2]))) < 0.05 for g in _all(doc))


# ---------------------------------------------------------------- the section across them
def _planes(grooves):
    """[(axis, place along it, [(groove, run)])]: the cuts that show every run with the fewest sections."""
    left, out = [(g, tuple(run)) for g in grooves for run in g['runs']], []
    while left:
        ax, t = max(((g['ax'], (a + b) / 2) for g, (a, b) in left), key=lambda q: (sum(g['ax'] == q[0] and a < q[1] < b for g, (a, b) in left), -q[0], -q[1]))
        hit = [row for row in left if row[0]['ax'] == ax and row[1][0] < t < row[1][1]]
        left = [row for row in left if row not in hit]
        out.append((ax, t, hit))
    return out


def with_grooves(doc, features):
    """The model's holes, and after them each run of a groove as `cutview` reads a hole, in the plane it is cut in: 'groove' tells them apart."""
    rows = [{'groove': g['r'], 'dir': _way(g), 'center': _at(g, t), 'open_to': tuple(g['open']), 'dia': 2 * g['r'], 'depth': None, 'through': False, 'open': 1,
             'axis': 'XYZ'[ax], 'steps': []} for ax, t, hit in _planes(_all(doc)) for g, _run in hit]
    return dict(features or {}, holes=list((features or {}).get('holes') or []) + rows) if rows else features


def _half(rec):
    """Across the groove, square to the way it opens."""
    return _cross(rec['dir'], rec['open_to'])


def tip(place, rec):
    """The point of a view its radius leader ends on: on the arc, halfway down the side nearest the right of the sheet."""
    from . import anchors as A
    _toward, right, up = A.view_basis(place)
    s = _half(rec)
    if _dot(s, right) < -1e-6 or abs(_dot(s, right)) < 1e-6 and _dot(s, up) < 0:
        s = tuple(-c for c in s)
    p = [c + rec['groove'] * (a - b) / math.sqrt(2) for c, a, b in zip(rec['center'], s, rec['open_to'])]
    return round(_dot(p, right), 5), round(_dot(p, up), 5)


def middle(place, rec):
    from . import anchors as A
    _toward, right, up = A.view_basis(place)
    return round(_dot(rec['center'], right), 5), round(_dot(rec['center'], up), 5)


def _span(recs):
    """(middle, radius in model mm) of the circle round these grooves in the cutting plane."""
    pts = [[c - 0.6 * r['groove'] * o for c, o in zip(r['center'], r['open_to'])] for r in recs]
    mid = [(min(p[i] for p in pts) + max(p[i] for p in pts)) / 2 for i in range(3)]
    return mid, max(math.dist(p, mid) for p in pts) + 2.5 * recs[0]['groove']


def _large(recs):
    """(scale, its words) of the enlarged view of these grooves."""
    from .viewsheet import STD_SCALES
    want = min(ACROSS / recs[0]['groove'], ROOM / _span(recs)[1])
    return next((q for q in STD_SCALES if q[0] <= want + 1e-9), STD_SCALES[-1])


def clusters(recs, s):
    """[(small, [grooves])] of one section drawn at scale s, one callout each: equal radii share one; where they are under 2 mm on paper, those near enough
    for one enlarged view that shows them all at 2 mm or more."""
    from .partdims import CLEAR_ROUND
    sizes, out = {}, []
    for r in recs:
        sizes.setdefault(round(r['groove'], 3), []).append(r)
    for r, rows in sizes.items():
        if r * s >= CLEAR_ROUND:
            out.append((False, rows))
            continue
        now = []
        for q in sorted(rows, key=lambda q: (q['open_to'], _dot(q['center'], [abs(c) for c in _half(q)]), _dot(q['center'], [abs(c) for c in q['open_to']]))):
            if now and (_dot(now[0]['open_to'], q['open_to']) < 0.999 or _large(now + [q])[0] * r < CLEAR_ROUND):
                out.append((True, now))
                now = []
            now.append(q)
        out.append((True, now))
    return out


def mine(sheet, el):
    """The enlarged views of a section that were made for its grooves."""
    return [e for e in sheet['elements'] if e.get('kind') == 'detail' and e.get('parent') == el['id'] and e.get('along')]


def call_out(doc, step, sheet, el, recs, workers=None):
    """The radius callouts of a section, and the enlarged views of the small ones. They stay as they are while the grooves do; after a change each goes to
    the groove it was for, and one the engineer deleted stays deleted."""
    from . import anchors as A
    here = A.view_place(doc, sheet, el)
    found = clusters(recs, here['s'])
    now = [[small, rows[0]['groove'], [[round(c, 3) for c in r['center']] for r in rows]] for small, rows in found]
    was, told = el['along'].get('sizes'), el['along'].get('told') or []
    calls = [e for e in sheet['elements'] if e.get('type') == 'hole' and (e.get('feature') or {}).get('groove') and e.get('view') in [el['id']] + [d['id'] for d in mine(sheet, el)]]
    if was == now:
        for e in calls:
            _aim(doc, sheet, e, next(rows for _small, rows in found if [round(c, 3) for c in rows[0]['center']] == e['first']))
        return
    left = [round(float(e['feature']['groove']), 3) for e in calls]
    gone = {r for r in told if r not in left}
    for d in mine(sheet, el):
        drop_view(doc, sheet, d)
    sheet['elements'] = [e for e in sheet['elements'] if not any(e is c for c in calls)]
    last = None
    for small, rows in found:
        r = round(rows[0]['groove'], 3)
        if r in gone:
            continue
        old = next((e for e in calls if round(float(e['feature']['groove']), 3) == r), {})
        keep = {k: v for k, v in old.items() if k in ('tol', 'own', 'before', 'after', 'above', 'below', 'decimals')}
        view = _enlarge(doc, step, sheet, el, rows, workers) if small else None
        last = _one(doc, sheet, view or el, rows, keep, last)
    el['along'].update(sizes=now, told=sorted({r for r in told} | {round(rows[0]['groove'], 3) for _s, rows in found}))


def drop_view(doc, sheet, view):
    from .anchors import unbind_view
    sheet['elements'] = [e for e in sheet['elements'] if e is not view and not (e.get('type') == 'hole' and e.get('view') == view['id'])]
    unbind_view(doc, view['id'])


def _one(doc, sheet, view, rows, keep, last):
    """One callout on a view: above it where the groove opens up, else right of it. last: (place, its box) of the callout before it on the same section."""
    from . import anchors as A, leads
    from .annotate import hole_callout_lines
    from .font import text_width_mm
    from .model import alloc_id
    here = A.view_place(doc, sheet, view)
    u0, u1, v0, v1 = here['geom']['extent']
    (_x0, _y0), (x1, y1) = A.to_sheet(here, u0, v0), A.to_sheet(here, u1, v1)
    rec = max(rows, key=lambda r: sum(a * b for a, b in zip(tip(here, r), (1.0, 0.6))))
    t = A.to_sheet(here, *tip(here, rec))
    above = view.get('kind') != 'detail' and _dot(rec['open_to'], A.view_basis(here)[2]) > 0.9
    if above:
        y = y1 + 12.0
        x = max(t[0] + leads.LEVEL + max(4.0, (y - t[1]) / math.tan(math.radians(leads.GOOD[1]))), last[0] if last else -math.inf)
    else:
        x, y = x1 + 8.0, max(t[1] - 4.0, last[1] if last and view.get('kind') != 'detail' else -math.inf)
    call = dict(keep, id=alloc_id(doc, 'hole'), type='hole', view=view['id'], ax=0.0, ay=0.0, x=round(x, 4), y=round(y, 4),
                feature={'groove': rec['groove'], 'dia': rec['dia'], 'center': [round(float(c), 5) for c in rec['center']]}, count=len(rows), dia=round(rec['dia'], 4), along=True)
    sheet['elements'].append(call)
    _aim(doc, sheet, call, rows, rec)
    if view.get('kind') == 'detail':
        return last
    wide = text_width_mm(hole_callout_lines(call, doc.properties)[0], 3.0)
    return (x + wide + 12.0, last[1] if last else -math.inf) if above else (last[0] if last else -math.inf, y + 7.0)


def _aim(doc, sheet, call, rows, rec=None):
    """Put the end of a leader, and the center mark that goes with it, on its groove."""
    from . import anchors as A
    view = next(e for e in sheet['elements'] if e.get('id') == call['view'])
    here = A.view_place(doc, sheet, view)
    rec = rec or min(rows, key=lambda r: math.dist(r['center'], call['feature']['center']))
    u, v = tip(here, rec)
    call['anchors'] = {'a': {'u': u, 'v': v, 'kind': 'point'}}
    call.update(mid=list(middle(here, rec)), first=[round(c, 3) for c in rows[0]['center']])
    call['bind'] = A._snapshot(here)
    A._write(call, here, here)


def _enlarge(doc, step, sheet, el, rows, workers):
    """The enlarged view of small grooves, right of their section where there is room, or None when the sheet has none for it."""
    from . import anchors as A, auxview
    from .detailview import project_detail
    from .model import FRAME_MARGIN, _sheet_wh
    from .partdims import CLEAR_ROUND, blocked
    from .viewsheet import STD_SCALES
    here, letter = A.view_place(doc, sheet, el), auxview._letter(doc)
    if letter is None:
        return None
    mid, span = _span(rows)
    _toward, right, up = A.view_basis(here)
    c, s = A.to_sheet(here, _dot(mid, right), _dot(mid, up)), here['s']
    u0, u1, v0, v1 = here['geom']['extent']
    (_x0, y_low), (x1, y1) = A.to_sheet(here, u0, v0), A.to_sheet(here, u1, v1)
    taken = blocked(doc, sheet)[0] + [_box_of(e) for e in sheet['elements'] if e.get('type') == 'view']
    taken.append((c[0] - span * s - 8, c[1] - span * s - 8, c[0] + span * s + 8, c[1] + span * s + 8))      # its own mark on the section
    width, height = _sheet_wh(doc, sheet)
    m, best = FRAME_MARGIN + 1.0, _large(rows)[0]
    for k, label in [q for q in STD_SCALES if q[0] <= best + 1e-9 and q[0] * rows[0]['groove'] >= CLEAR_ROUND]:
        rd = span * k
        at = auxview._free((-rd - 3, -rd - 18, rd + 34, rd + 3), taken, (m, m, width - m, height - m), (x1 + rd + 30, y1 - rd / 2))
        if at is None:
            continue
        view = {'id': 'det_' + letter.lower(), 'type': 'view', 'kind': 'detail', 'letter': letter, 'parent': el['id'], 'along': True, 'x': round(at[0] - rd, 4), 'y': round(at[1] - rd, 4),
                'w': round(2 * rd, 4), 'h': round(2 * rd, 4), 'scale': label, 'geom': 'detail:det_' + letter.lower(),
                'detail': {'style': 'per_standard', 'outline': 'full', 'boundary': 'circle', 'scale_mode': 'custom', 'scale': label, 'cx': round(c[0], 4), 'cy': round(c[1], 4),
                           'r': round(span * s, 4), 'jagged_intensity': 3, 'pin_position': False, 'scale_hatch': False}}
        view.update({q: el[q] for q in ('style', 'quality') if q in el})
        # its letter stands outside the section, on the side the groove opens to, and the section's name below both
        o = rows[0]['open_to']
        r, side = span * s, (-1 if _dot(o, right) < -0.9 else 1, -1 if _dot(o, up) < -0.9 else 1)
        if side != (1, 1):
            view['detail'].update({'label_' + q: round(v + w * (r + 8) / math.sqrt(2), 4) for q, v, w in zip('xy', c, side)})
        low = min(c[1] - r, view['detail'].get('label_y', c[1]) - 3.0)
        if low < y_low:
            el['caption_drop'] = max(float(el.get('caption_drop') or 0.0), round(y_low - low, 3))
        sheet['elements'].append(view)
        project_detail(step, doc, view, workers)
        return view
    return None


def _box_of(e):
    return float(e['x']), float(e['y']), float(e['x']) + float(e['w']), float(e['y']) + float(e['h'])


def deep(doc, recs, basis):
    """[(0 | 1, view point of the center)]: how high the center of a groove lies, where no flat face of the part lies there (rule 54c)."""
    faces, out = doc.properties.get('model_steps') or [], []
    for r in recs:
        o = max(range(3), key=lambda i: abs(r['open_to'][i]))
        if abs(r['open_to'][o]) < 0.999 or any(a == o and abs(c - r['center'][o]) < 0.03 for a, c in faces):
            continue
        k = 0 if abs(basis[1][o]) > 0.5 else 1
        p = (_dot(r['center'], basis[1]), _dot(r['center'], basis[2]))
        if not any(j == k and abs(q[k] - p[k]) < 0.02 for j, q in out):
            out.append((k, p))
    return sorted(out, key=lambda row: (row[0], row[1][row[0]]))


# ---------------------------------------------------------------- the checks
def unsized(doc, parts):
    """What the drawing says nowhere, for Checks: the radius of a groove, and where it is."""
    from .features import num
    from .partdims import model_gives_rest, radius_given
    from .units import shown_units
    units, out, given, said = shown_units(doc.properties), [], radius_given(doc), {}
    for s in doc.sheets:
        for e in s.get('elements') or []:
            r = (e.get('feature') or {}).get('groove') if e.get('type') == 'hole' else None
            if r:
                said[round(float(r), 3)] = said.get(round(float(r), 3), 0) + int(e.get('count') or 1)
    runs, lost, rest = {}, {}, model_gives_rest(doc)
    for g in _all(doc):
        r = round(g['r'], 3)
        runs[r] = runs.get(r, 0) + len(g['runs'])
        lost[r] = lost.get(r, 0) + 1
    for _el, _v, _p, what in parts:
        for _k, _c, r, _runs in what.get('troughs') or []:
            lost[round(r, 3)] = lost.get(round(r, 3), 0) - 1
    for r, n in sorted(runs.items()):
        if given(r):
            continue
        left = n - said.get(r, 0)
        if left > 0 and not rest:
            out.append('%sR%s round-bottom groove has no radius: no section across it calls it out. Add one, or a note with the radius' % ('%dX ' % left if left > 1 else '', num(r, units, kind='rad')))
        if lost.get(r, 0) > 0 and (said.get(r) or not rest):        # one the drawing calls out needs its place even then
            out.append('%sR%s round-bottom groove has no place: no view on the Dimensions sheet looks straight into it. Add a view, or a note with its ends and center'
                       % ('%dX ' % lost[r] if lost[r] > 1 else '', num(r, units, kind='rad')))
    return out
