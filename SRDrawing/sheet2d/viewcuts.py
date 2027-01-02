"""Cropped and broken views (ADR-382, finish list line 5).

A cropped view shows only what is inside a boundary the engineer drew on it. A broken view has a band taken out of its
length and the gap closed, so a long part fits its sheet at a readable scale. Both are properties of the view:

    el['crop'] = {'boundary': 'circle', 'center': [u, v], 'r': r} or {'boundary': 'profile', 'points': [[u, v], ...],
                  'smooth': True}, with 'outline': False when its edge is not drawn
    el['breaks'] = [{'set': 'b1', 'axis': 'u' | 'v', 'a': from, 'b': to}], el['break_gap'] (sheet mm), el['break_line']
    el['away'] = [{'sheet': id, 'el': element}]: what points at something these took off the view; it comes back with it

Everything is kept in the view's true model units: a size across a break is the true size, a hole is where the model has it.
Only the step from model units to the sheet closes the gap (`fold`), and the way back opens it (`unfold`). The lines record
keeps the whole view next to what shows (`whole`), so a crop or break is changed or taken off with no model open.

Plain Python: no Fusion and no OCP.
"""
import copy
import hashlib
import json
import math

GAP_MM = 5.0                    # the gap a break leaves on paper
LINES = ('zigzag', 'curve', 'straight')
PAST_MM = 2.0                   # a break line runs this far past the part
KEPT = ('lines', 'extent', 'hatch', 'marks', 'shade', 'clip')
FAR = 1e12
LEAST_MM = 2.0                  # a crop smaller than this on paper is a slip of the hand


# ---------------------------------------------------------------- the gap
def fold(breaks, u, v):
    """Where the true point (u, v) stands once the gaps are closed (model units)."""
    out = [float(u), float(v)]
    for k in (0, 1):
        x, less = out[k], 0.0
        for axis, a, b, gap in breaks or ():
            if axis != k or x <= a:
                continue
            less += b - a - gap if x >= b else (x - a) * (1.0 - gap / (b - a))
        out[k] = x - less
    return out[0], out[1]


def unfold(breaks, u, v):
    """The true point behind a closed-up one."""
    out = [float(u), float(v)]
    for k in (0, 1):
        x = out[k]
        for axis, a, b, gap in breaks or ():        # from the low end up: each one passed gives its length back
            if axis == k and x > a:
                x += b - a - gap if x >= a + gap else (x - a) * ((b - a) / gap - 1.0)
        out[k] = x
    return out[0], out[1]


def breaks_of(geom):
    return (geom or {}).get('breaks') or []


def paper_extent(geom):
    """The box a view's lines take up as drawn: its extent with the gaps closed."""
    u0, u1, v0, v1 = geom['extent']
    breaks = breaks_of(geom)
    if not breaks:
        return u0, u1, v0, v1
    (u0, v0), (u1, v1) = fold(breaks, u0, v0), fold(breaks, u1, v1)
    return u0, u1, v0, v1


def maps(geom, cx, cy, s):
    """(model (u, v) -> sheet (x, y), sheet -> model) of a view whose middle is at (cx, cy) at scale s."""
    breaks = breaks_of(geom)
    u0, u1, v0, v1 = paper_extent(geom)
    uc, vc = (u0 + u1) / 2.0, (v0 + v1) / 2.0

    def to_sheet(u, v):
        if breaks:
            u, v = fold(breaks, u, v)
        return cx + (u - uc) * s, cy + (v - vc) * s

    def to_view(x, y):
        u, v = uc + (float(x) - cx) / s, vc + (float(y) - cy) / s
        return unfold(breaks, u, v) if breaks else (u, v)
    return to_sheet, to_view


# ---------------------------------------------------------------- the lines
def polygon(boundary):
    """The corners of a drawn boundary; a smooth one runs through them as a closed curve."""
    pts = [tuple(map(float, p)) for p in boundary['points']]
    if not boundary.get('smooth') or len(pts) < 3:
        return pts
    out, n = [], len(pts)
    for i in range(n):
        p0, p1, p2, p3 = (pts[(i + d) % n] for d in (-1, 0, 1, 2))
        for step in range(12):
            t = step / 12.0
            out.append(tuple(0.5 * (2 * b + (c - a) * t + (2 * a - 5 * b + 4 * c - d) * t * t + (3 * b - a - 3 * c + d) * t ** 3)
                             for a, b, c, d in zip(p0, p1, p2, p3)))
    return out


def _clip(crop):
    """The boundary as sheet2d.detail reads it."""
    if crop['boundary'] == 'circle':
        return {'boundary': 'circle', 'center': tuple(crop['center']), 'r': float(crop['r'])}
    return {'boundary': 'profile', 'points': polygon(crop)}


def _box(clip):
    if clip['boundary'] == 'circle':
        (u, v), r = clip['center'], clip['r']
        return u - r, u + r, v - r, v + r
    us, vs = zip(*clip['points'])
    return min(us), max(us), min(vs), max(vs)


def without_bands(lines, breaks):
    """The lines with what lies in a break's band taken out. One that reaches into a band ends at its edge."""
    from .detail import _SHAPE_KEYS, _line_box, _line_points
    for k, a, b, _gap in breaks or ():
        out = []
        for line in lines:
            box = _line_box(line)
            lo, hi = box[k], box[k + 2]
            if hi <= a + 1e-9 or lo >= b - 1e-9:
                out.append(line)
                continue
            pts = _line_points(line)
            if line.get('closed') and pts and pts[0] != pts[-1]:
                pts = pts + [pts[0]]
            keep = {key: v for key, v in line.items() if key not in _SHAPE_KEYS and key != 'closed'}
            for low, high in ((-FAR, a), (b, FAR)):
                for run in _between(pts, k, low, high):
                    out.append(dict(keep, kind='poly', pts=run, style=line.get('style') or 'vis'))
        lines = out
    return lines


def _between(pts, k, low, high):
    """The pieces of a polyline with coordinate k from low to high, cut exactly at the edge."""
    runs, cur = [], []
    for p, q in zip(pts, pts[1:]):
        d = q[k] - p[k]
        if abs(d) < 1e-12:
            t0, t1 = (0.0, 1.0) if low <= p[k] <= high else (1.0, 0.0)
        else:
            t = sorted(((low - p[k]) / d, (high - p[k]) / d))
            t0, t1 = max(0.0, t[0]), min(1.0, t[1])
        if t1 - t0 <= 1e-12:
            if len(cur) > 1:
                runs.append(cur)
            cur = []
            continue
        at = lambda t: tuple(low if i == k and abs(p[i] + (q[i] - p[i]) * t - low) < 1e-9 else high if i == k and abs(p[i] + (q[i] - p[i]) * t - high) < 1e-9
                             else p[i] + (q[i] - p[i]) * t for i in (0, 1))
        if not cur or t0 > 0.0:
            if len(cur) > 1:
                runs.append(cur)
            cur = [at(t0) if t0 > 0.0 else tuple(p)]
        cur.append(at(t1) if t1 < 1.0 else tuple(q))
        if t1 < 1.0:
            runs.append(cur)
            cur = []
    if len(cur) > 1:
        runs.append(cur)
    return runs


def folded(lines, breaks):
    """The lines where they are drawn: what is in a band gone, the rest moved up to close the gap."""
    if not breaks:
        return lines
    from .detail import _line_box
    out = []
    for line in without_bands(lines, breaks):
        box = _line_box(line)
        mid = (box[0] + box[2]) / 2.0, (box[1] + box[3]) / 2.0
        if line.get('kind') == 'arc':           # its middle may lie past the break its line does not reach
            from .engines.curves import arc_points
            mid = arc_points(line, 2)[1]
        to = fold(breaks, *mid)
        du, dv = to[0] - mid[0], to[1] - mid[1]
        if not du and not dv:
            out.append(line)
        elif line.get('pts'):
            out.append(dict(line, pts=[(p[0] + du, p[1] + dv) for p in line['pts']]))
        else:
            out.append(dict(line, c=(line['c'][0] + du, line['c'][1] + dv)))
    return out


def whole_of(geom):
    """The view's lines record with nothing cropped or broken."""
    if not geom or not geom.get('cut'):
        return geom
    return dict({k: v for k, v in geom.items() if not k.startswith('_') and k not in ('cut', 'whole', 'breaks')}, **geom['whole'])


def whole(key):
    """The key of the lines of view lines `key` with nothing cropped or broken: what another view starts from."""
    from .viewsheet import register_view_geometry, view_geometry
    geom = view_geometry(key)
    if geom is None or not geom.get('cut'):
        return key
    return register_view_geometry('whole~' + _plain(key), whole_of(geom))


def _plain(key):
    return key.split('~', 1)[1] if '~' in key and key.startswith(('cut-', 'whole~')) else key


def shaped(view, cut):
    """The lines record `view` (whole) as `cut` = {'crop', 'breaks'} shows it."""
    view = whole_of(view)
    if not cut:
        return view
    out = dict(view, cut=cut, whole={k: view.get(k) for k in KEPT})
    lines, extent = view['lines'], tuple(view['extent'])
    if cut.get('crop'):
        from .detail import clip_lines
        clip = _clip(cut['crop'])
        same = {id(line) for line in lines}
        lines = [line if id(line) in same else {k: v for k, v in line.items() if k != 'closed'} for line in clip_lines(lines, clip)]
        box = _box(clip)
        extent = (max(extent[0], box[0]), min(extent[1], box[1]), max(extent[2], box[2]), min(extent[3], box[3]))
        if extent[0] >= extent[1] or extent[2] >= extent[3]:        # a changed model has nothing left there
            extent = box
        out['clip'] = clip
        out['marks'] = [m for m in view.get('marks') or [] if inside(cut, *m[0])]
    breaks = [list(b) for b in cut.get('breaks') or [] if extent[2 * b[0]] < b[1] and b[2] < extent[2 * b[0] + 1]]
    if breaks:
        lines = without_bands(lines, breaks)
        out['breaks'] = breaks
        out['marks'] = [m for m in out.get('marks') or [] if inside({'breaks': breaks}, *m[0])]
    if view.get('shade') and cut.get('crop'):
        from .picture import cropped
        out['shade'] = cropped(view['shade'], out['clip'])
    out.update(lines=lines, extent=extent)
    return out


def shades(geom):
    """The shaded picture of a view in the pieces that are drawn: [(picture, how far it moves (u, v))]."""
    pic, breaks = geom.get('shade'), breaks_of(geom)
    if not pic or not breaks:
        return [(pic, (0.0, 0.0))] if pic else []
    kept = geom.get('_shades')
    if kept is None:
        from .picture import trimmed
        spans = []
        for k in (0, 1):
            at, ends = -math.inf, []
            for _k, a, b, _gap in sorted(b for b in breaks if b[0] == k):
                ends.append((at, a))
                at = b
            spans.append(ends + [(at, math.inf)])
        kept = []
        for u in spans[0]:
            for v in spans[1]:
                part = trimmed(pic, u + v)
                if part:
                    mid = (part['extent'][0] + part['extent'][1]) / 2.0, (part['extent'][2] + part['extent'][3]) / 2.0
                    to = fold(breaks, *mid)
                    kept.append((part, (to[0] - mid[0], to[1] - mid[1])))
        geom['_shades'] = kept
    return kept


# ---------------------------------------------------------------- break lines and the crop's edge
def _reach(geom, k, at):
    """From where to where the view's lines end on the edge `at` of a break, along the other axis."""
    from .detail import _line_points
    tol = 1e-6 * max(1.0, abs(at))
    rows = [p[1 - k] for line in geom['lines'] if line.get('kind') not in ('circle', 'ellipse') for p in _line_points(line) if abs(p[k] - at) <= tol]
    return (min(rows), max(rows)) if rows else tuple(geom['extent'][2 * (1 - k):2 * (1 - k) + 2])


def break_line(style, lo, hi):
    """[(along, aside)] of one break line from lo to hi, sheet mm."""
    long = hi - lo
    if style == 'straight':
        return [(lo, 0.0), (hi, 0.0)]
    if style == 'curve':            # a hand-drawn S, the same on both sides of the gap
        n = max(16, int(long))
        return [(lo + long * i / n, 1.2 * math.sin(2 * math.pi * i / n)) for i in range(n + 1)]
    out, n = [(lo, 0.0)], 1 if long < 40 else 2
    for i in range(n):
        mid = lo + long * (i + 1) / (n + 1)
        out += [(mid - 1.2, 0.0), (mid - 0.5, 2.0), (mid + 0.5, -2.0), (mid + 1.2, 0.0)]
    return out + [(hi, 0.0)]


def marks(el, geom, s):
    """[[(u, v)]] of the thin lines a cropped or broken view gets, in the units its lines are drawn in (gaps closed)."""
    out, breaks = [], breaks_of(geom)
    crop = el.get('crop') or {}
    if geom.get('clip') and (geom.get('cut') or {}).get('crop') and crop.get('outline', True):
        clip = geom['clip']
        if clip['boundary'] == 'circle':
            (u, v), r = clip['center'], clip['r']
            ring = [(u + r * math.cos(math.pi * i / 72), v + r * math.sin(math.pi * i / 72)) for i in range(145)]
        else:
            ring = list(clip['points']) + [clip['points'][0]]
        out += [line['pts'] for line in folded([{'kind': 'poly', 'pts': ring, 'style': 'thin'}], breaks)]
    for k, a, b, _gap in breaks:
        spans = [_reach(geom, k, a), _reach(geom, k, b)]
        lo, hi = min(p[0] for p in spans), max(p[1] for p in spans)      # both lines as long as the longer one
        for at in (a, b):
            ends = [fold(breaks, *((at, w) if k == 0 else (w, at))) for w in (lo, hi)]
            base, low, high = ends[0][k], ends[0][1 - k] - PAST_MM / s, ends[1][1 - k] + PAST_MM / s
            pts = [(w / s, base + d / s) for w, d in break_line(el.get('break_line') or LINES[0], low * s, high * s)]
            out.append([(d, w) if k == 0 else (w, d) for w, d in pts])
    return out


# ---------------------------------------------------------------- what a view shows
def inside(cut, u, v, slack=1e-3):
    """True when the true point (u, v) is still on the view."""
    if any(a + slack < (u, v)[k] < b - slack for k, a, b, _gap in (cut or {}).get('breaks') or ()):
        return False
    crop = (cut or {}).get('crop')
    if not crop:
        return True
    clip = _clip(crop)
    if clip['boundary'] == 'circle':
        return math.dist((u, v), clip['center']) <= clip['r'] + slack
    from .detail import _in_polygon
    pts = clip['points']
    return _in_polygon(u, v, pts) or any(_near((u, v), p, q) <= slack for p, q in zip(pts, pts[1:] + pts[:1]))


def _near(p, a, b):
    dx, dy = b[0] - a[0], b[1] - a[1]
    run = dx * dx + dy * dy
    t = 0.0 if run < 1e-18 else max(0.0, min(1.0, ((p[0] - a[0]) * dx + (p[1] - a[1]) * dy) / run))
    return math.hypot(p[0] - a[0] - t * dx, p[1] - a[1] - t * dy)


def _scale(doc, sheet, el):
    from .annotate import scale_value
    from .model import resolved_view, sheet_scale
    return float(scale_value(resolved_view(doc, sheet, el).get('scale') or sheet_scale(doc, sheet)) or 1.0)


def wanted(doc, sheet, el):
    """What the view's own crop and breaks ask of its lines, or None. The gap is a paper size, so it goes by the scale."""
    out = {}
    if el.get('crop'):
        out['crop'] = {k: el['crop'][k] for k in ('boundary', 'center', 'r', 'points', 'smooth') if k in el['crop']}
    if el.get('breaks'):
        gap = round(float(el.get('break_gap') or GAP_MM) / _scale(doc, sheet, el), 6)
        out['breaks'] = [[0 if b['axis'] == 'u' else 1, b['a'], b['b'], min(gap, (b['b'] - b['a']) * 0.9)]
                         for b in sorted(el['breaks'], key=lambda b: (b['axis'], b['a']))]
    return out or None


def settle(doc):
    """Bring every view's lines to its crop and breaks: after an edit, a scale change or new lines. The view keeps its middle.
    Returns the ids changed. `anchors.reanchor` then puts the annotations where they belong."""
    from .viewsheet import register_view_geometry, view_geometry
    changed = []
    for sheet in doc.sheets:
        for el in list(sheet.get('elements') or []):
            geom = view_geometry(el.get('geom')) if el.get('type') == 'view' else None
            if geom is None:
                continue
            want = wanted(doc, sheet, el)
            if want != geom.get('cut'):
                old = el['geom']
                name = hashlib.md5(json.dumps([want, old], sort_keys=True).encode()).hexdigest()[:10]
                el['geom'] = 'cut-%s~%s' % (name, _plain(old))
                register_view_geometry(el['geom'], shaped(geom, want))
                _size(doc, sheet, el)
                changed.append(el['id'])
            if want or el.get('away'):
                _away(doc, el, want)
    return changed


def _size(doc, sheet, el):
    """The view's frame fits what shows, around the same middle."""
    from .viewsheet import view_geometry
    u0, u1, v0, v1 = paper_extent(view_geometry(el['geom']))
    s, cx, cy = _scale(doc, sheet, el), float(el['x']) + float(el['w']) / 2.0, float(el['y']) + float(el['h']) / 2.0
    el['w'], el['h'] = round((u1 - u0) * s, 4), round((v1 - v0) * s, 4)
    el['x'], el['y'] = round(cx - el['w'] / 2.0, 4), round(cy - el['h'] / 2.0, 4)


def _shows(cut, item):
    return all(inside(cut, float(a['u']), float(a['v'])) for a in (item.get('anchors') or {}).values())


def _away(doc, el, cut):
    """Take what points at something that is off the view with it, and put back what shows again."""
    sheets = {s.get('id'): s for s in doc.sheets}
    left = []
    for row in el.pop('away', None) or []:
        if row['sheet'] in sheets and _shows(cut, row['el']):
            sheets[row['sheet']]['elements'].append(row['el'])
        else:
            left.append(row)
    for sheet in doc.sheets:
        for item in list(sheet.get('elements') or []):
            if (item.get('bind') or {}).get('view') == el['id'] and not _shows(cut, item):
                sheet['elements'].remove(item)
                left.append({'sheet': sheet.get('id'), 'el': item})
    if left:
        el['away'] = left


def warnings(doc):
    from .anchors import NAMES
    out = []
    for sheet in doc.sheets:
        for el in sheet.get('elements') or []:
            away = el.get('away') if el.get('type') == 'view' else None
            if away:
                names = {}
                for row in away:
                    kind = NAMES.get(row['el'].get('type'), 'note')
                    names[kind] = names.get(kind, 0) + 1
                said = ', '.join('%d %s%s' % (n, k, 's' if n > 1 else '') for k, n in sorted(names.items()))
                out.append('%s is %s: %s on what it leaves out %s not printed. Give %s in another view if the shop needs %s'
                           % (_label(el), ' and '.join(w for w, on in (('cropped', el.get('crop')), ('broken', el.get('breaks'))) if on), said,
                              'is' if len(away) == 1 else 'are', *(('it', 'it') if len(away) == 1 else ('them', 'them'))))
    return out


def _label(el):
    label = str(el.get('label') or el.get('name') or el.get('id') or '')
    return label if 'view' in label.lower() or label.startswith(('Section', 'Detail')) else '%s view' % label


# ---------------------------------------------------------------- the engineer's edits
def _view(doc, args):
    from . import anchors as A
    from .model import find_element
    sheet, el = find_element(doc, args.get('id'))
    if el is None or el.get('type') != 'view':
        raise ValueError('no view %r' % (args.get('id'),))
    place = A.view_place(doc, sheet, el)
    if place is None:
        raise ValueError('%s has no lines yet' % _label(el))
    return sheet, el, place


NOT = {'detail': 'a detail view has its own boundary: draw it around what you need',
       'exploded': 'an exploded view shows every part: use a detail view of it',
       'flat': 'the flat pattern is always shown whole'}


def refused(doc, sheet, el):
    """Why this view takes no crop, no break and no broken-out section: {'crop', 'break', 'out': words or None}."""
    from .brokenout import refused as no_out
    return dict(_refused(doc, sheet, el), out=no_out(doc, sheet, el))


def _refused(doc, sheet, el):
    from . import anchors as A
    if el.get('kind') in NOT:
        return {'crop': NOT[el['kind']] + ', so it is not cropped', 'break': NOT[el['kind']] + ', so it is not broken'}
    place = A.view_place(doc, sheet, el)
    if place is None:
        return {'crop': 'the view is still being drawn', 'break': 'the view is still being drawn'}
    sized = any(e.get('type') == 'part_dims' and e.get('view') == el['id'] for e in sheet.get('elements') or [])
    return {'crop': 'this view carries the sizes of the whole part: crop the same view on another sheet, or add a detail view' if sized else None,
            'break': 'a 3D view is not broken: break the view that looks straight at the length' if A.is_pictorial(place) else None}


def _allowed(doc, sheet, el, what):
    why = _refused(doc, sheet, el)[what]
    if why:
        raise ValueError(why)


def crop(doc, args):
    """crop_view: id and a boundary on the sheet (mm): cx, cy, r for a circle, or points (3 or more; smooth: a curve through them). outline: False
    hides its edge. Only outline: the same crop with or without its edge."""
    from . import anchors as A
    sheet, el, place = _view(doc, args)
    _allowed(doc, sheet, el, 'crop')
    old = el.get('crop')
    if args.get('r') is None and not args.get('points'):
        if not old or 'outline' not in args:
            raise ValueError('draw the crop around what the view must show')
        old['outline'] = bool(args['outline'])
        return {'id': el['id'], 'crop': old}
    if args.get('points'):
        pts = [[round(c, 4) for c in A.to_model(place, *p)] for p in args['points']]
        if len(pts) < 3:
            raise ValueError('a boundary needs three points or more')
        new = {'boundary': 'profile', 'points': pts}
        if args.get('smooth'):
            new['smooth'] = True
    else:
        if float(args['r']) * 2 < LEAST_MM:
            raise ValueError('the circle is too small: draw it larger')
        new = {'boundary': 'circle', 'center': [round(c, 4) for c in A.to_model(place, args['cx'], args['cy'])], 'r': round(float(args['r']) / place['s'], 4)}
    box, ext = _box(_clip(new)), whole_of(place['geom'])['extent']
    if min(box[1], ext[1]) - max(box[0], ext[0]) < LEAST_MM / place['s'] or min(box[3], ext[3]) - max(box[2], ext[2]) < LEAST_MM / place['s']:
        raise ValueError('nothing of the view is inside: draw the crop around what the view must show')
    if not args.get('outline', (old or {}).get('outline', True)):
        new['outline'] = False
    _reshape(doc, sheet, el, place, lambda: el.update(crop=new))
    return {'id': el['id'], 'crop': new, 'away': len(el.get('away') or [])}


def uncrop(doc, args):
    sheet, el, place = _view(doc, args)
    if not el.get('crop'):
        return {'id': el['id'], 'removed': False}
    _reshape(doc, sheet, el, place, lambda: el.pop('crop'))
    return {'id': el['id'], 'removed': True}


def _reshape(doc, sheet, el, before, change):
    """Change a view's crop with what stays on it standing still on the sheet, so views in line with it stay in line."""
    from . import anchors as A
    change()
    settle(doc)
    after = A.view_place(doc, sheet, el)
    small = min((before, after), key=lambda p: (p['geom']['extent'][1] - p['geom']['extent'][0]) * (p['geom']['extent'][3] - p['geom']['extent'][2]))
    at = unfold(breaks_of(small['geom']), small['uc'], small['vc'])
    (x0, y0), (x1, y1) = A.to_sheet(before, *at), A.to_sheet(after, *at)
    el['x'], el['y'] = round(float(el['x']) + x0 - x1, 4), round(float(el['y']) + y0 - y1, 4)


def in_line(doc, sheet, el, k, at):
    """The views of the sheet that stand in line with `el` along its axis k (0 across, 1 up): they show the same model length at
    the same place, so a break in one goes through all of them."""
    from . import anchors as A
    mine = A.view_place(doc, sheet, el)
    basis = A.view_basis(mine) if mine else None
    out = []
    for other in sheet.get('elements') or []:
        if other is el or other.get('type') != 'view' or other.get('kind') in NOT:
            continue
        place = A.view_place(doc, sheet, other)
        look = A.view_basis(place) if place else None
        if not basis or not look or abs(place['s'] - mine['s']) > 1e-9 or A.is_pictorial(place):
            continue
        if sum(a * b for a, b in zip(basis[1 + k], look[1 + k])) < 0.9999:
            continue
        point = (at, 0.0) if k == 0 else (0.0, at)
        if abs(A.to_sheet(mine, *point)[k] - A.to_sheet(place, *point)[k]) < 0.5:
            out.append(other)
    return out


def _room(geom, k, a, b, others):
    """Why a band from a to b cannot be taken out of the view, or None."""
    lo, hi = whole_of(geom)['extent'][2 * k:2 * k + 2]
    if (geom.get('cut') or {}).get('crop'):
        lo, hi = geom['extent'][2 * k:2 * k + 2]
    if a <= lo + 1e-6 or b >= hi - 1e-6:
        return 'keep both ends of the part: put the two break lines inside it'
    if any(a < q and p < b for p, q in others):
        return 'the two breaks would overlap: move this one, or take the other off first'
    return None


def break_view(doc, args):
    """break_view: id, axis (u: a part that runs across the sheet, v: up), from and to (sheet mm along that axis). set: change that
    break; from_by and to_by (sheet mm) move its two lines instead: outward takes more out, inward gives it back. in_line (True): the views in line with it break at the same place. gap (sheet mm) and line for all breaks of the view."""
    from . import anchors as A
    sheet, el, place = _view(doc, args)
    _allowed(doc, sheet, el, 'break')
    mine = [b for b in el.get('breaks') or [] if b['set'] == args.get('set')]
    if args.get('set') and not mine:
        raise ValueError('that break is gone')
    views = [el]
    moved = mine and (args.get('from_by') is not None or args.get('to_by') is not None)
    if moved or args.get('from') is not None and args.get('to') is not None:
        axis = args.get('axis') or (mine[0]['axis'] if mine else None)
        if axis not in ('u', 'v'):
            raise ValueError('axis must be u or v')
        k = 'uv'.index(axis)
        if moved:
            a = round(mine[0]['a'] + float(args.get('from_by') or 0) / place['s'], 4)
            b = round(mine[0]['b'] + float(args.get('to_by') or 0) / place['s'], 4)
        else:
            ends = [A.to_model(place, *((float(p), place['cy']) if k == 0 else (place['cx'], float(p))))[k] for p in (args['from'], args['to'])]
            a, b = round(min(ends), 4), round(max(ends), 4)
        gap = float(args.get('gap') or el.get('break_gap') or GAP_MM)
        if (b - a) * place['s'] <= gap:
            raise ValueError('the two break lines are too close: take out more than the %g mm gap they leave' % gap)
        name = args.get('set') or _next_set(doc)
        with_it = _sharing(sheet, name) if mine else in_line(doc, sheet, el, k, a) if args.get('in_line', True) else []
        for view in [el] + [v for v in with_it if v is not el]:
            rest = [r for r in view.get('breaks') or [] if r['set'] != name]
            there = A.view_place(doc, sheet, view)
            why = _room(there['geom'], k, a, b, [(r['a'], r['b']) for r in rest if r['axis'] == axis]) or _in_the_way(doc, sheet, view, k, a, b)
            if why and view is el:
                raise ValueError(why)
            if not why:
                view['breaks'] = rest + [{'set': name, 'axis': axis, 'a': a, 'b': b}]
                views.append(view)
    elif 'gap' not in args and 'line' not in args:
        raise ValueError('click where the break starts and where it ends')
    views += [v for b in el.get('breaks') or [] for v in _sharing(sheet, b['set'])]
    if args.get('gap') not in (None, ''):
        gap = float(args['gap'])
        if not 1.0 <= gap <= 50.0:
            raise ValueError('the gap is 1 to 50 mm on paper')
        for view in views:
            view['break_gap'] = gap
    if args.get('line'):
        if args['line'] not in LINES:
            raise ValueError('line must be one of %s' % ', '.join(LINES))
        for view in views:
            view['break_line'] = args['line']
    settle(doc)
    return {'id': el['id'], 'breaks': el.get('breaks') or [], 'views': sorted({v['id'] for v in views}),
            'away': sum(len(v.get('away') or []) for v in {v['id']: v for v in views}.values())}


def _next_set(doc):
    used = {b['set'] for s in doc.sheets for e in s.get('elements') or [] for b in e.get('breaks') or []}
    return next('b%d' % n for n in range(1, 10000) if 'b%d' % n not in used)


def _sharing(sheet, name):
    return [e for e in sheet.get('elements') or [] if any(b['set'] == name for b in e.get('breaks') or [])]


def _in_the_way(doc, sheet, view, k, a, b):
    """A size of the Dimensions sheet that starts in the band: it is laid out from the whole view, so the break has to miss it."""
    if not any(e.get('type') == 'part_dims' and e.get('view') == view['id'] for e in sheet.get('elements') or []):
        return None
    from .partdims import places_in
    at = places_in(doc, view['id'], k)
    hit = next((p for p in at if a - 1e-3 < p < b + 1e-3), None)
    return hit is not None and 'a size of this view starts between the two break lines: move them clear of it' or None


def unbreak(doc, args):
    """Take a break off (set), or every break of the view, in the views it goes through too."""
    sheet, el, _place = _view(doc, args)
    gone = {b['set'] for b in el.get('breaks') or [] if args.get('set') in (None, '', b['set'])}
    for view in sheet.get('elements') or []:
        if view.get('breaks'):
            view['breaks'] = [b for b in view['breaks'] if b['set'] not in gone]
            if not view['breaks']:
                del view['breaks']
    settle(doc)
    return {'id': el['id'], 'removed': len(gone)}


# ---------------------------------------------------------------- views that go together
def inherit(doc, vid):
    """A new view in line with a broken one is broken at the same place, and stands in line with a cropped one."""
    from . import anchors as A
    from .model import find_element
    sheet, el = find_element(doc, vid)
    parent = el and find_element(doc, el.get('parent') or (el.get('link') or {}).get('parent'))[1]
    if not parent or not (parent.get('breaks') or parent.get('crop')) or el.get('kind') in NOT:
        return
    line_up(doc, only=vid)
    place, there = A.view_place(doc, sheet, el), A.view_place(doc, sheet, parent)
    if place is None or there is None:
        return
    look, mine = A.view_basis(there), A.view_basis(place)
    for b in parent.get('breaks') or []:
        k = 'uv'.index(b['axis'])
        if look and mine and sum(p * q for p, q in zip(look[1 + k], mine[1 + k])) > 0.9999 and _side(el) in (None, k) \
                and not _room(place['geom'], k, b['a'], b['b'], ()):
            el.setdefault('breaks', []).append(dict(b))
    for key in ('break_gap', 'break_line'):
        if el.get('breaks') and parent.get(key):
            el[key] = parent[key]
    settle(doc)
    line_up(doc, only=vid)


def _side(el):
    """The axis a projected view shares with its parent: across (0) for one above or below, up (1) for one beside it."""
    side = (el.get('link') or {}).get('side')
    return {'top': 0, 'bottom': 0, 'left': 1, 'right': 1}.get(side)


def line_up(doc, only=None):
    """Put a view that is in line with its parent where the same model point stands on both, when either is cropped or broken: then
    the two middles say nothing."""
    from . import anchors as A
    from .model import find_element
    for sheet in doc.sheets:
        for el in sheet.get('elements') or []:
            link = el.get('link') or {}
            k = _side(el)
            if el.get('type') != 'view' or only not in (None, el['id']) or k is None or not link.get('linked'):
                continue
            home, parent = find_element(doc, link.get('parent'))
            if parent is None or home is not sheet or not any(v.get('crop') or v.get('breaks') for v in (el, parent)):
                continue
            mine, there = A.view_place(doc, sheet, el), A.view_place(doc, sheet, parent)
            if not mine or not there or abs(mine['s'] - there['s']) > 1e-9:
                continue
            at = unfold(breaks_of(there['geom']), there['uc'], there['vc'])
            move = A.to_sheet(there, *at)[k] - A.to_sheet(mine, *at)[k]
            field = 'xy'[k]
            el[field] = round(float(el[field]) + move, 4)


def opened(doc):
    """Take every crop and break off for a while (Rebuild draws the whole views again). Returns what `closed` puts back."""
    from . import anchors as A
    kept = {}
    for sheet in doc.sheets:
        for el in sheet.get('elements') or []:
            if el.get('type') == 'view' and (el.get('crop') or el.get('breaks')):
                place = A.view_place(doc, sheet, el)
                if place is None:
                    continue
                fields = {k: copy.deepcopy(el[k]) for k in ('crop', 'breaks') if el.get(k)}
                _reshape(doc, sheet, el, place, lambda: [el.pop(k, None) for k in ('crop', 'breaks')])
                now = A.view_place(doc, sheet, el)
                kept[el['id']] = fields, ((place['cx'] - now['cx']) / now['s'], (place['cy'] - now['cy']) / now['s'])
    return kept


def closed(doc, kept):
    """Every crop and break of `opened` back on. Each view's middle stands where it stood from the whole view's, so a view nobody moved
    stays where it is, rebuild after rebuild."""
    from . import anchors as A
    from .model import find_element
    for vid, (fields, (du, dv)) in kept.items():
        sheet, el = find_element(doc, vid)
        whole_one = A.view_place(doc, sheet, el) if el else None
        if whole_one is None:
            continue
        el.update(fields)
        settle(doc)
        now = A.view_place(doc, sheet, el)
        el['x'] = round(float(el['x']) + whole_one['cx'] + du * whole_one['s'] - now['cx'], 4)
        el['y'] = round(float(el['y']) + whole_one['cy'] + dv * whole_one['s'] - now['cy'], 4)
    line_up(doc)


def outline(place, c):
    """A drawn shape where it stands on the sheet: {'cx', 'cy', 'r'} or {'points', 'smooth'}."""
    from . import anchors as A
    if c['boundary'] == 'circle':
        x, y = A.to_sheet(place, *c['center'])
        return {'cx': round(x, 4), 'cy': round(y, 4), 'r': round(c['r'] * place['s'], 4)}
    return {'points': [[round(v, 4) for v in A.to_sheet(place, *p)] for p in c['points']], 'smooth': bool(c.get('smooth'))}


def handles(doc, sheet, el):
    """What the editor draws and drags on a cropped or broken view (sheet mm): {'crop': {...}, 'breaks': [...], 'gap', 'line'}."""
    from . import anchors as A
    if el.get('type') != 'view' or not (el.get('crop') or el.get('breaks') or el.get('breakout')):
        return None
    place = A.view_place(doc, sheet, el)
    if place is None:
        return None
    from .brokenout import handles as outs
    out = {'gap': el.get('break_gap') or GAP_MM, 'line': el.get('break_line') or LINES[0], 'breaks': [], 'outs': outs(place, el)}
    c = el.get('crop')
    if c:
        out['crop'] = dict(outline(place, c), outline=c.get('outline', True))
    for b in el.get('breaks') or []:
        k = 'uv'.index(b['axis'])
        ends = [A.to_sheet(place, *((p, place['vc']) if k == 0 else (place['uc'], p)))[k] for p in (b['a'], b['b'])]
        out['breaks'].append({'set': b['set'], 'axis': b['axis'], 'from': round(ends[0], 4), 'to': round(ends[1], 4),
                              'out': round((b['b'] - b['a']), 4)})
    return out
