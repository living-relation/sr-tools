"""A section along a hole that no view can show, on a sheet of its own, with the hole's callout at its wall and the places of the holes it cuts
through (handbuilt-cad DRAWING-RULES 21c, 21d; ADR-309, ADR-387). It is an ordinary section view: el['along'] on it keeps which hole it was cut for and
which dimensions give the places, so all of it goes along when the model changes. A diameter no end view shows, a neck or a groove inside a bore, is cut the
same way (`posts.with_lands`, rule 49a, ADR-394): one section for all of them in one plane, each size called out on its profile."""
import math

from . import auxview, troughs
from .autodims import _drawn_circle
from .features import holes_in_view, rims
from .section import _cross, _dot, _norm

GAP = 34.0          # sheet mm between the two views: the cut line's arrow and letter, and the caption
SIDE = 26.0         # beside them: the cut line's ends
PROBE = 'cutview:'  # views drawn only to look for holes in
CALLOUT = 60.0      # and the callout
OFF, NEXT = 10.0, {'h': 7.0, 'v': 10.0}     # the first place dimension stands this far out, the next ones this much farther
LINE = 6.0          # how far the cut line goes past the view
PAST = 14.0         # and the dimension of its own place past that
# the view that is cut, which way the section looks at the viewer, and its cut line along right or up of that view (`auxview.section_sheet`)
CUTS = (('top', (0.0, -1.0, 0.0), 'right'), ('front', (1.0, 0.0, 0.0), 'up'), ('front', (0.0, 0.0, 1.0), 'right'))


def is_cut(el):
    return bool(el and el.get('type') == 'view' and el.get('kind') == 'section' and el.get('along'))


def is_callout(el):
    """A callout at the wall of a hole that a section was cut along: there is no round edge there to match it by."""
    return el.get('type') == 'hole' and bool(el.get('along'))


def is_place(el):
    """A dimension that this module made for where such a hole is."""
    return el.get('type') == 'dim' and bool(el.get('along'))


def _open_ends(rec):
    """The directions a viewer looks at the hole from: its open end, or both ends of a through hole."""
    d = tuple(rec['dir'])
    back = tuple(-c for c in d)
    return [d, back] if rec['through'] else [d if (rec.get('open') or 1) > 0 else back]


def _shown(features, place, basis):
    """The model's holes this view shows whole."""
    holes = holes_in_view(features, basis)
    wide = lambda h: not h['rec'].get('angled') and _drawn_circle(place['geom'], (h['u'], h['v']), [h['r'], h['rmax'] or h['r']] + rims(h['rec']), 0.05)
    seen = [h for h in holes if not h.get('far') and (auxview.rim(place, h) or wide(h))]
    return {h['index'] for h in seen}


def hidden(doc, step, features, angled=()):
    """The model's holes that no view can show whole: not one on the drawing, and not one from the front, top, right or behind. angled: those
    in angled faces that `auxview.place` found covered."""
    from . import anchors as A
    from .engines import small_part_pct
    from .formedpart import is_told
    from .partdims import BEHIND, VIEWS
    from .viewsheet import clear_view_geometry, project_display, register_view_geometry, view_geometry
    holes = features['holes']
    own = lambda rec: rec.get('land') or rec.get('groove')
    lands = {i for i, rec in enumerate(holes) if own(rec)}
    features, left = dict(features, holes=[rec for rec in holes if not own(rec)]), {i for i, rec in enumerate(holes) if i not in lands and not is_told(doc, rec)}
    done = set()
    for sheet in doc.sheets:
        for el in sheet.get('elements') or []:
            place = A.view_place(doc, sheet, el) if el.get('type') == 'view' and el.get('kind') in (None, 'standard', 'auxiliary') else None
            basis = A.view_basis(place) if place else None
            if basis and left:
                left -= _shown(features, place, basis)
                done.add(tuple(round(c) for c in basis[0]) if max(abs(c) for c in basis[0]) > 0.9999 else None)
    ours = {tuple(e['along']['key']) for s in doc.sheets for e in s.get('elements') or [] if is_cut(e)}
    left = {i for i in left if holes[i]['axis'] or i in angled or _key(holes[i]) in ours}
    if not any(holes[i]['axis'] for i in left):
        return left | lands
    front = next((e for e in doc.sheets[0].get('elements') or [] if e.get('id') == 'v_front'), {})
    for name in [n for n, _ident in VIEWS] + list(BEHIND.values()):
        toward = A.view_basis({'geom': {'name': name}})[0]
        if tuple(round(c) for c in toward) in done or not any(_dot(w, toward) > 0.9999 for i in left if holes[i]['axis'] for w in _open_ends(holes[i])):
            continue
        geom = view_geometry(register_view_geometry(PROBE + name, project_display(step, name, dict(front, breakout=None), small_part_pct(doc.properties.get('small_part_pct')))))
        left -= _shown(features, {'geom': geom}, A.view_basis({'geom': geom}))
    clear_view_geometry(PROBE)
    return left | lands


def _seen(rec):
    """(the direction the hole is read from, its record as a callout prints it, its key)."""
    if rec.get('land'):
        return tuple(rec['dir']), {k: rec[k] for k in ('land', 'dir', 'dia', 'center')}, ('profile',)
    if rec.get('groove'):
        return tuple(rec['dir']), {k: rec[k] for k in ('groove', 'dir', 'dia', 'center')}, ('groove',)
    toward = max(_open_ends(rec))
    found = holes_in_view({'holes': [rec]}, auxview._any_basis(toward))
    return toward, found[0]['rec'], found[0]['key']


def _key(rec):
    toward, _rec, key = _seen(rec)
    return (auxview._told_key(toward, key),)


def _groups(features, which):
    """[(key, [holes of that callout which one section cuts through])]: a count covers only what its view shows, and a section shows the holes
    whose axes lie in its cutting plane (handbuilt-cad `auxview.one_cut`, ADR-387)."""
    out = []
    for i in sorted(which):
        rec = features['holes'][i]
        key, choice = _key(rec), _choice(rec)
        level = _dot(rec['center'], choice[1]) if choice else 0.0
        same = next((g for g in out if g[0] == key and g[2] is choice and abs(g[3] - level) < 0.01), None)
        if same:
            same[1].append(i)
        else:
            out.append((key, [i], choice, level))
    return [g[:2] for g in out]


def _calls(features, ids):
    """The holes of one section by callout: all of them are one, and diameters in profile one for each size."""
    out = {}
    for i in ids:
        land = features['holes'][i].get('land')
        out.setdefault(land and (land[0], round(land[1], 3)), []).append(i)
    return list(out.values())


def update(doc, step, features, angled=(), workers=None):
    """Give each hole that no view can show its section, and let the ones there are follow the model: a new place, a new size, or gone. A
    section the engineer deleted stays deleted; Checks lists its holes."""
    old = [e for s in doc.sheets for e in s['elements'] if is_cut(e)]
    if not old and not features.get('holes'):
        return
    groups, told = _groups(features, hidden(doc, step, features, angled)), doc.properties.setdefault('cut_told', [])     # told: once for each section
    middle = lambda i: features['holes'][i]['center']
    far = lambda el, ids: min(math.dist(middle(i), el['along']['at']) for i in ids)
    pairs = sorted(((far(el, g[1]), n, m) for n, el in enumerate(old) for m, g in enumerate(groups) if g[0] == tuple(el['along']['key'])), key=lambda p: p[0])
    kept, taken = {}, set()
    for _d, n, m in pairs:              # each section keeps to the nearest cut of its own holes
        if n not in kept and m not in taken:
            kept[n] = m
            taken.add(m)
    for n, el in enumerate(old):
        m, key = kept.get(n), el['along']['key'][0]
        if m is None:                   # another size now: the nearest hole the same way that has no section yet
            way = key.split('|')[0]
            m = min(((far(el, g[1]), i) for i, g in enumerate(groups) if i not in taken and g[0][0].split('|')[0] == way and g[0][0] not in told), default=(0, None))[1]
            if key in told:             # its own holes are gone or can be seen
                told.remove(key)
            if m is None:
                drop(doc, el)
                continue
            taken.add(m)
            told.append(groups[m][0][0])
        key, ids = groups[m]
        _aim(doc, step, features, el, ids, key, workers)
    left = {}
    for key, ids in [g for i, g in enumerate(groups) if i not in taken]:
        left.setdefault(key[0], []).append((key, ids))
    for name, rows in left.items():
        gone = told.count(name) - sum(1 for e in (e for s in doc.sheets for e in s['elements'] if is_cut(e)) if e['along']['key'][0] == name)
        for key, ids in rows[max(0, gone):]:        # as many as the engineer deleted stay deleted
            if _make(doc, step, features, ids, key, workers):
                told.append(name)
    if not told:
        doc.properties.pop('cut_told')


def unplaced(doc):
    """The letters of these sections that give a hole's size and not where it is: a hole in an angled face, or a place the engineer deleted."""
    dims = [e for s in doc.sheets for e in s.get('elements') or [] if e.get('type') == 'dim']
    there, own = {e['id'] for e in dims}, {e.get('view') for e in dims if not is_place(e)}
    given = lambda e: e['along']['key'][0].endswith(('|profile', '|groove')) or e['along'].get('places') and all(i in there for i in e['along']['places']) or e['id'] in own
    return [e['letter'] for s in doc.sheets for e in s.get('elements') or [] if is_cut(e) and not given(e)]


def drop(doc, el):
    """Take a section off with its callout and its places, and its sheet when nothing else was put there."""
    from .anchors import unbind_view
    for s in doc.sheets:
        for view in troughs.mine(s, el):
            troughs.drop_view(doc, s, view)
    mine = el['along'].get('places') or []
    for sheet in doc.sheets:
        sheet['elements'] = [e for e in sheet['elements'] if e is not el and not (is_callout(e) and e.get('view') == el['id']) and not (is_place(e) and e['id'] in mine)]
    unbind_view(doc, el['id'])
    doc.sheets[:] = [s for s in doc.sheets if not str(s.get('id')).startswith('cut') or any(e.get('id') != 'v_' + s['id'] for e in s['elements'])]


def _line(where, box, at, way):
    """The two ends of the cut line across the parent view, sheet mm, so that the arrows point away from the viewer of the section."""
    from . import anchors as A
    u0, u1, v0, v1 = box
    x, y = A.to_sheet(where, *at)
    (x0, y0), (x1, y1), room = A.to_sheet(where, u0, v0), A.to_sheet(where, u1, v1), LINE
    return [[round(c, 4) for c in p] for p in {
        'top': ((x1 + room, y), (x0 - room, y)), 'side': ((x, y1 + room), (x, y0 - room)), 'front': ((x0 - room, y), (x1 + room, y))}[way]]


def _choice(rec):
    """The first of CUTS that cuts along a hole, or across a groove, or None."""
    return next((c for c in CUTS if abs(abs(_dot(c[1], rec['dir'])) - bool(rec.get('groove'))) < 1e-3), None)


def _way(choice):
    return 'side' if choice[2] == 'up' else 'front' if choice[1][2] else 'top'


def _across(basis, vec):
    """0 when vec runs across a view with this basis, 1 when up, or None."""
    return next((k for k in (0, 1) if abs(abs(_dot(basis[k + 1], vec)) - 1.0) < 1e-3), None)


def _spots(features, ids, basis):
    """(0 | 1, [(place, hole)] from the low edge up): where the holes of one cut stand across the section and in what order. (None, []) for a hole in an
    angled face: its place is the engineer's to give."""
    holes, choice = features['holes'], _choice(features['holes'][ids[0]])
    k = _across(basis, _cross(holes[ids[0]]['dir'], choice[1])) if choice and holes[ids[0]]['axis'] and not (holes[ids[0]].get('land') or holes[ids[0]].get('groove')) else None
    out = []
    for at, i in sorted((_dot(holes[i]['center'], basis[k + 1]), i) for i in ids) if k is not None else ():
        if not out or at - out[-1][0] > 0.02:
            out.append((at, i))
    return k, out


def _side(cut, basis, features, ids):
    """(True when the callout stands left of the section, the hole it points at, True when the places stand above it): the side the holes are
    nearest to, and the hole whose leader crosses no other one's lines."""
    holes, ext = features['holes'], cut['extent']
    k, _rows = _spots(features, ids, basis)
    at = lambda i: _tip({'geom': cut}, holes[i])
    left = sum(at(i)['u'] for i in ids) / len(ids) < (ext[0] + ext[1]) / 2
    pick = ids[0] if k is None else max(ids, key=lambda i: at(i)['v']) if k else (min if left else max)(ids, key=lambda i: at(i)['u'])
    return left, pick, k == 0 and at(pick)['v'] > (ext[2] + ext[3]) / 2


def _places(doc, el, features, ids):
    """The dimensions that say where the holes of a section are: from the low edge of the section to each axis, and in the view it is cut from to the
    cut line (handbuilt-cad `auxview.section_sheet` ord_at, ADR-387). They follow the model; where the engineer moved one it stays, and one the
    engineer deleted stays deleted."""
    from . import anchors as A
    from .autodims import edge_point
    from .model import alloc_id, find_element
    from .smartdim import _finish, _offset_through
    sheet, parent = find_element(doc, el['parent'])
    here, where = A.view_place(doc, sheet, el), A.view_place(doc, sheet, parent)
    basis, holes, jobs = A.view_basis(here), features['holes'], []
    k, rows = _spots(features, ids, basis)
    if k is not None:
        left, _pick, above = _side(here['geom'], basis, features, ids)
        side = ('left' if left else 'right') if k else ('above' if above else 'below')
        sign = 1 if side in ('right', 'above') else -1
        box = here['geom']['extent']
        edge = A.to_sheet(here, box[1 if sign > 0 else 0], box[3 if sign > 0 else 2])[0 if k else 1]
        for n, (at, i) in enumerate(rows):
            rec, orient = holes[i], 'hv'[k]
            deep = rec.get('depth') or 0.0
            ends = [_dot(rec['center'], basis[2 - k]), _dot([c - deep * a for c, a in zip(rec['center'], _open_ends(rec)[0])], basis[2 - k])]
            far = (max if sign > 0 else min)(ends)
            p1, p2 = edge_point(here['geom'], orient, 'min', side, here['s']), ((far, at) if k else (at, far))
            jobs.append((el['id'], here, orient, p1, p2, edge + sign * (OFF + n * NEXT[orient])))
        look = _choice(holes[ids[0]])[1]
        j = _across(A.view_basis(where), look)
        orient, side = 'hv'[j], ('left' if j else 'below')
        end = min(el['cut'], key=lambda p: p[1 - j])
        jobs.append((parent['id'], where, orient, edge_point(where['geom'], orient, 'min', side, where['s']), A.to_model(where, *end), end[1 - j] - PAST))
    orient, edge, ends = _grooves(features, ids, here)
    for n, p in enumerate(ends):        # both ends of a groove inside a bore, from the low end of the part
        side = 'below' if orient == 'h' else 'right'
        jobs.append((el['id'], here, orient, edge_point(here['geom'], orient, 'min', side, here['s']), p, edge + (-1 if orient == 'h' else 1) * (OFF + n * NEXT[orient])))
    beside = [0, 0]
    for k, p in troughs.deep(doc, [holes[i] for i in ids if holes[i].get('groove')], basis):      # how high the center of a groove lies
        orient, side, box = 'hv'[k], ('below', 'left')[k], here['geom']['extent']
        edge = A.to_sheet(here, box[0], box[2])[1 - k]
        jobs.append((el['id'], here, orient, edge_point(here['geom'], orient, 'min', side, here['s']), p, edge - OFF - beside[k] * NEXT[orient]))
        beside[k] += 1
    names = el['along'].setdefault('places', [])
    for name in names[len(jobs):]:
        sheet['elements'] = [e for e in sheet['elements'] if not (is_place(e) and e['id'] == name)]
    del names[len(jobs):]
    for n, (vid, place, orient, a, b, line) in enumerate(jobs):
        old = next((e for e in sheet['elements'] if n < len(names) and e.get('id') == names[n]), None)
        if n < len(names) and old is None:
            continue                    # the engineer deleted it
        ends = [{'u': round(p[0], 5), 'v': round(p[1], 5), 'kind': 'point'} for p in (a, b)]
        s1, s2 = A.to_sheet(place, *a), A.to_sheet(place, *b)
        if old is None:
            made = {'id': alloc_id(doc, 'dim'), 'view': vid, 'type': 'dim', 'measure': 'linear', 'orient': orient, 'along': True, 'anchors': {'p1': ends[0], 'p2': ends[1]},
                    'x1': 0.0, 'y1': 0.0, 'x2': 0.0, 'y2': 0.0, 'offset': _offset_through(orient, s1, s2, (line, line))}
            _finish(doc, sheet, made, place)
            names.append(made['id'])
        else:
            old.update(view=vid, orient=orient, anchors={'p1': ends[0], 'p2': ends[1]}, bind=A._snapshot(place))
            A._write(old, place, place)


def _grooves(features, ids, here):
    """('h' | 'v', sheet mm of the edge their sizes stand out from, [view points]): the ends along the axis of the grooves a section shows."""
    from . import anchors as A
    basis, out, ext = A.view_basis(here), [], here['geom']['extent']
    rows = [features['holes'][i] for i in ids if (features['holes'][i].get('land') or [False])[0]]
    if not rows:
        return 'h', 0.0, []
    k = _across(basis, rows[0]['dir'])
    for rec in rows:
        r = rec['dia'] / 2.0 * (-1 if k == 0 else 1)        # on the side where the sizes stand
        for end in rec['ends']:
            p = [_dot(end, basis[1]), _dot(end, basis[2])]
            p[1 - k] += r
            if not any(abs(p[k] - q[k]) < 0.02 for q in out):
                out.append(tuple(p))
    return 'hv'[k], A.to_sheet(here, ext[1], ext[2])[1 - k], sorted(out, key=lambda p: p[k])


def _room(features, ids, cut, basis):
    """(mm the places take beside the section, below it, above it)."""
    if features['holes'][ids[0]].get('groove'):
        up = any(_dot(features['holes'][i]['open_to'], basis[2]) > 0.9 for i in ids)
        return 0.0, (20.0 if any(abs(_dot(features['holes'][i]['open_to'], basis[1])) > 0.9 for i in ids) else 0.0), (20.0 if up else 0.0)
    if features['holes'][ids[0]].get('land'):
        orient, _edge, ends = _grooves(features, ids, {'geom': cut, 'cx': 0.0, 'cy': 0.0, 'uc': 0.0, 'vc': 0.0, 's': 1.0})
        deep = OFF + (len(ends) - 1) * NEXT[orient] + 4.0 if ends else 0.0
        level = _across(basis, features['holes'][ids[0]]['dir']) == 0
        return (0.0 if level else deep), (deep if level else 0.0), (20.0 if level else 0.0)       # the callouts of a level axis stand above
    k, rows = _spots(features, ids, basis)
    deep = OFF + (len(rows) - 1) * NEXT['hv'[k or 0]] + 4.0 if rows else 0.0
    above = bool(rows) and _side(cut, basis, features, ids)[2]
    return (deep + 2.0 if k else 0.0), (deep if k == 0 and not above else 0.0), (deep if above else 0.0)


def _aim(doc, step, features, el, ids, key, workers=None):
    """Cut the section through these holes of the model, and put its callout at the wall of one and its places there."""
    from . import anchors as A
    from .modelchange import _refit
    from .model import find_element
    from .section import project_section
    from .viewsheet import _section_due
    old = el['along'].get('at') or features['holes'][ids[0]]['center']
    rec = features['holes'][min(ids, key=lambda i: math.dist(features['holes'][i]['center'], old))]
    sheet, parent = find_element(doc, el['parent'])
    where = A.view_place(doc, sheet, parent) if parent else None
    choice = _choice(rec)
    if where is None or choice is None:
        return
    basis, at = A.view_basis(where), rec['center']
    if math.dist(at, el['along'].get('at') or (math.inf,) * 3) > 1e-4:
        el['cut'] = _line(where, where['geom']['extent'], (_dot(at, basis[1]), _dot(at, basis[2])), _way(choice))
    el['along'].update(key=list(key), at=[round(float(c), 5) for c in at])
    if _section_due(doc, el):
        project_section(step, doc, el, workers)
        _refit(doc, [el['id']])
    if rec.get('groove'):
        troughs.call_out(doc, step, sheet, el, [features['holes'][i] for i in ids], workers)
        _places(doc, el, features, ids)
        return
    have = [e for e in sheet['elements'] if is_callout(e) and e.get('view') == el['id']]
    here = A.view_place(doc, sheet, el)
    told, calls = el['along'].get('told'), _calls(features, ids)
    size = lambda c: round(features['holes'][c[0]]['dia'], 3)
    pairs = sorted(((abs(float(e.get('dia') or 0.0) - size(c)), n, m) for n, e in enumerate(have) for m, c in enumerate(calls)), key=lambda p: p[0])
    mine, taken = {}, set()
    for _d, n, m in pairs:          # each callout keeps to the nearest size
        if n not in mine and m not in taken:
            mine[n] = m
            taken.add(m)
    for n, m in mine.items():
        _callout(doc, el, have[n], features, _side(here['geom'], A.view_basis(here), features, calls[m])[1], len(calls[m]))
    for e in [e for n, e in enumerate(have) if n not in mine]:
        sheet['elements'].remove(e)
    if told is not None:            # a new size gets its callout; one the engineer deleted stays deleted
        fresh = [c for m, c in enumerate(calls) if m not in taken and size(c) not in told]
        _call_out(doc, sheet, el, features, fresh, have)
        el['along']['told'] = [size(c) for c in calls]
    _places(doc, el, features, ids)


def _call_out(doc, sheet, el, features, calls, have=()):
    """The callouts of diameters in profile, above a level axis or beside an upright one, clear of each other."""
    from . import anchors as A, leads
    from .annotate import hole_callout_lines
    from .font import text_width_mm
    from .model import alloc_id
    here = A.view_place(doc, sheet, el)
    u0, u1, v0, v1 = here['geom']['extent']
    (x0, y0), (x1, y1) = A.to_sheet(here, u0, v0), A.to_sheet(here, u1, v1)
    spot = lambda c: A.to_sheet(here, *(lambda a: (a['u'], a['v']))(_tip(here, features['holes'][c[0]])))
    level = bool(calls) and _across(A.view_basis(here), features['holes'][calls[0][0]]['dir']) == 0
    last = max([float(e['x']) + 30.0 for e in have] if level else [float(e['y']) + 7.0 for e in have], default=-math.inf)
    for c in sorted(calls, key=lambda c: spot(c)[0 if level else 1]):
        tip, rec = spot(c), features['holes'][c[0]]
        if level:
            y = y1 + 12.0           # far enough to the side that its leader leaves the profile at an angle
            x = max(tip[0] + leads.LEVEL + max(4.0, (y - tip[1]) / math.tan(math.radians(leads.GOOD[1]))), last)
            last = x + text_width_mm(hole_callout_lines({'feature': _seen(rec)[1], 'count': len(c), 'dia': rec['dia']}, doc.properties)[0], 3.0) + 12.0
        else:
            x, y = x1 + 12.0, max(tip[1] + 8.0, last)
            last = y + 7.0
        call = {'id': alloc_id(doc, 'hole'), 'type': 'hole', 'view': el['id'], 'ax': 0.0, 'ay': 0.0, 'x': round(x, 4), 'y': round(y, 4)}
        sheet['elements'].append(call)
        _callout(doc, el, call, features, c[0], len(c))


def _tip(place, rec):
    """An anchor on the hole's wall, halfway down its bore; for a diameter in profile on its edge, halfway along it."""
    from . import anchors as A
    toward, right, up = A.view_basis(place)
    d, r = rec['dir'], rec['dia'] / 2.0
    side = _norm(_cross(d, toward))
    side = side if (_dot(side, up), _dot(side, right)) > (1e-6, 0) else tuple(-c for c in side)
    if rec.get('land') and abs(_dot(side, up)) < 1e-6 and _dot(side, right) < 0:
        side = tuple(-c for c in side)          # its callout stands on the right
    deep = 0.0 if rec.get('land') else min(rec.get('depth') or 4 * r, 4 * r) * 0.6
    down = tuple(-c for c in _open_ends(rec)[0])
    p = [c + deep * a + r * b for c, a, b in zip(rec['center'], down, side)]
    u, v = _dot(p, right), _dot(p, up)
    return A.snap(place, u, v, max(0.05, r * 0.1), prefer='edge') or {'u': round(u, 5), 'v': round(v, 5), 'kind': 'point'}


def _callout(doc, el, call, features, i, count):
    from . import anchors as A
    from .model import find_element
    sheet = find_element(doc, el['id'])[0]
    place = A.view_place(doc, sheet, el)
    rec = _seen(features['holes'][i])[1]
    old = A.to_model(place, call['ax'], call['ay'])
    call.update(feature={k: v for k, v in rec.items() if k != 'dir'}, count=count, dia=round(rec['dia'], 4), along=True)
    tip = _tip(place, features['holes'][i])
    if call.get('bind') and math.dist(old, (tip['u'], tip['v'])) > 1e-3:      # the text goes along with the hole
        tip['u0'], tip['v0'] = old
    call['anchors'] = {'a': tip}
    call['bind'] = A._snapshot(place)
    A._write(call, place, place)


def _make(doc, step, features, ids, key, workers=None):
    """A sheet with the view that is cut, the section and its callout. False when no section of front, right or top runs along the hole."""
    from . import anchors as A
    from .annotate import hole_callout_lines, scale_value
    from .layoutcheck import keepouts
    from .model import FRAME_MARGIN, _sheet_wh, alloc_id, projection_of, sheet_scale
    from .section import project_section
    from .viewcuts import whole
    from .viewsheet import STD_SCALES, view_geometry
    rec = features['holes'][ids[0]]
    choice, letter = _choice(rec), auxview._letter(doc)
    src = choice and next((e for e in doc.sheets[0]['elements'] if e.get('id') == 'v_' + choice[0]), None)
    lines = whole(src.get('geom')) if src else None        # the view it cuts shows all of the part (ADR-382)
    geom = view_geometry(lines)
    if geom is None or letter is None:
        return False
    used = {s.get('id') for s in doc.sheets}
    ident = next(i for i in ['cut'] + ['cut%d' % n for n in range(2, 99)] if i not in used)
    at = max(i for i, s in enumerate(doc.sheets) if i == 0 or str(s.get('id')).startswith(('dims', 'aux', 'cut')))
    sheet = {'id': ident, 'name': 'Section %s-%s' % (letter, letter), 'size': doc.sheets[0].get('size') or 'B', 'elements': []}
    parent = {'id': 'v_' + ident, 'type': 'view', 'label': choice[0].upper(), 'x': 0.0, 'y': 0.0, 'w': 1.0, 'h': 1.0, 'geom': lines}
    el = {'id': 'sec_' + letter.lower(), 'type': 'view', 'kind': 'section', 'letter': letter, 'parent': parent['id'], 'x': 0.0, 'y': 0.0, 'w': 1.0, 'h': 1.0,
          'geom': 'section:sec_' + letter.lower(), 'along': {'key': list(key)}}
    for e in (parent, el):
        e.update({k: src[k] for k in ('style', 'quality') if k in src})
    sheet['elements'] = [parent, el]
    doc.sheets.insert(at + 1, sheet)
    basis = A.view_basis({'geom': geom})
    first = max([scale_value(sheet_scale(doc, s)) or 0 for s in doc.sheets if str(s.get('id')).startswith('dims')] or [1.0])

    def lay(s, label):
        sheet['scale'] = label
        u0, u1, v0, v1 = geom['extent']
        parent['w'], parent['h'] = round((u1 - u0) * s, 4), round((v1 - v0) * s, 4)
        el['cut'] = _line(A.view_place(doc, sheet, parent), geom['extent'], (_dot(rec['center'], basis[1]), _dot(rec['center'], basis[2])), _way(choice))
    lay(1.0, '1:1')
    project_section(step, doc, el, workers)
    cut = view_geometry(el['geom'])
    cu0, cu1, cv0, cv1 = cut['extent']
    width, height = _sheet_wh(doc, sheet)
    m = FRAME_MARGIN + 1.0
    taken, bounds = [r for _n, r in keepouts(doc, sheet, 1, width, height)], (m, m, width - m, height - m)
    count, looks = len(ids), A.view_basis(A.view_place(doc, sheet, el))
    on_left, pick, _above = (False, ids[0], False) if rec.get('groove') else _side(cut, looks, features, ids)
    aside, below, over = _room(features, ids, cut, looks)
    own = LINE + PAST + 4.0 if any((aside, below, over)) else 0.0       # the place of the cut line
    lines = hole_callout_lines({'feature': _seen(rec)[1], 'count': count, 'dia': rec['dia']}, doc.properties)
    way, first_angle = _way(choice), projection_of(doc) == 'first'
    for s, label in STD_SCALES:
        if s > first + 1e-9:
            continue
        pw, ph = (geom['extent'][1] - geom['extent'][0]) * s, (geom['extent'][3] - geom['extent'][2]) * s
        cw, ch = (cu1 - cu0) * s, (cv1 - cv0) * s
        beside = way == 'side'
        # third angle: the section stands where the arrows come from
        after = (way != 'front') != first_angle
        gap = GAP + (CALLOUT + aside if on_left == after else 0.0) if beside else GAP + (below if not after else over)
        w = pw + gap + cw if beside else max(pw, cw)
        h = max(ph, ch) if beside else ph + gap + ch
        left, right = (CALLOUT + aside, SIDE) if on_left else (SIDE, CALLOUT + aside)
        if beside:
            left, right = (SIDE if on_left == after else x for x in (left, right))
        else:
            left = max(left, own)
        mid = auxview._free((-w / 2 - left, -h / 2 - max(18.0 + (below if beside or after else 0.0), own if beside else 0.0), w / 2 + right,
                             h / 2 + 24.0 + (over if beside or not after else 0.0)), taken, bounds, (width / 2, height / 2 + 15))
        if mid is None:
            continue
        lay(s, label)
        x0, y0 = mid[0] - w / 2, mid[1] - h / 2
        if beside:
            px, cx = (x0, x0 + pw + gap) if after else (x0 + cw + gap, x0)
            py = y0 + (h - ph) / 2
            cy = py + (cv0 - geom['extent'][2]) * s
        else:
            py, cy = (y0 + ch + gap, y0) if after else (y0, y0 + ph + gap)
            px = x0 + (w - pw) / 2
            cx = px + (cu0 - geom['extent'][0]) * s
        parent['x'], parent['y'], el['x'], el['y'], el['w'], el['h'] = (round(v, 4) for v in (px, py, cx, cy, cw, ch))
        if below:
            el['caption_drop'] = round(below, 3)
        lay(s, label)
        el['along']['at'] = [round(float(c), 5) for c in rec['center']]
        project_section(step, doc, el, workers)
        if rec.get('groove'):
            troughs.call_out(doc, step, sheet, el, [features['holes'][i] for i in ids], workers)
            _places(doc, el, features, ids)
            return True
        if rec.get('land'):
            calls = _calls(features, ids)
            _call_out(doc, sheet, el, features, calls)
            el['along']['told'] = [round(features['holes'][c[0]]['dia'], 3) for c in calls]
            _places(doc, el, features, ids)
            return True
        call = {'id': alloc_id(doc, 'hole'), 'type': 'hole', 'view': el['id'], 'ax': 0.0, 'ay': 0.0, 'x': 0.0, 'y': 0.0}
        here = A.view_place(doc, sheet, el)
        tip = A.to_sheet(here, *(lambda a: (a['u'], a['v']))(_tip(here, features['holes'][pick])))
        call['x'], call['y'] = round(cx - 10.0 - aside if on_left else cx + cw + 10.0 + aside, 4), round(min(max(tip[1] + (16.0 if aside else 12.0), cy + 5.0 * len(lines)), cy + ch + (16.0 if aside else 12.0)), 4)
        sheet['elements'].append(call)
        _callout(doc, el, call, features, pick, count)
        _places(doc, el, features, ids)
        return True
    doc.sheets.remove(sheet)
    return False
