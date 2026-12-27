"""Broken-out section views (ADR-382, finish list line 5): inside a shape drawn on a view, the front of the part is taken
away down to a depth and the cut faces are hatched, so one inside feature shows without a view of its own.

    el['breakout'] = [{'id': 'o1', 'boundary': 'circle', 'center': [u, v], 'r': r} or
                      {'id': 'o1', 'boundary': 'profile', 'points': [[u, v], ...], 'smooth': True},
                      with 'at': where the cut stops along the view's line of sight (model mm), when it was picked in
                      another view, or 'depth': mm behind the point of the part nearest the viewer, when it was typed]

The shape is kept in the view's true model units, as a crop is. The lines come from the model (vieweng.xq.render_broken_out);
their record says what they were made for (`breakout_sig`) and how deep each cut stands in the part (`breakouts`).
"""
import json
import math

from .viewcuts import LEAST_MM, _box, _label, _view, polygon

ROUND = 96              # corners of a circle's cut


def specs(el):
    """What the engine cuts: [{'points': [[u, v], ...], 'at' or 'depth'}]."""
    out = []
    for b in el.get('breakout') or []:
        if b['boundary'] == 'circle':
            (u, v), r = b['center'], b['r']
            pts = [[u + r * math.cos(2 * math.pi * i / ROUND), v + r * math.sin(2 * math.pi * i / ROUND)] for i in range(ROUND)]
        else:
            pts = [list(p) for p in polygon(b)]
        out.append(dict({'points': pts}, **{k: b[k] for k in ('at', 'depth') if b.get(k) is not None}))
    return out


def signature(el):
    """What the broken-out sections of a view ask of its lines, as text; '' for none."""
    rows = [{k: b.get(k) for k in ('boundary', 'center', 'r', 'points', 'smooth', 'at', 'depth')} for b in el.get('breakout') or []]
    return json.dumps(rows, sort_keys=True) if rows else ''


def right(geom, el):
    """True when the lines were made for the view's broken-out sections as they are now."""
    return ((geom or {}).get('breakout_sig') or '') == signature(el)


def project(step, basis, el, window=None, **opts):
    """The view's lines from the model with its broken-out sections cut."""
    from vieweng.xq import render_broken_out
    view, _timing = render_broken_out(step, basis, specs(el), window=window, **opts)
    return dict(view, breakout_sig=signature(el))


# ---------------------------------------------------------------- the engineer's edits
NOT = {'detail': 'a detail view shows what its parent shows: draw it on the parent',
       'section': 'a section view is cut already',
       'exploded': 'an exploded view shows every part whole',
       'flat': 'a flat pattern has nothing inside',
       'auxiliary': 'this view shows one face only: use a section view'}


def refused(doc, sheet, el):
    """Why this view takes no broken-out section, or None."""
    from . import anchors as A
    if el.get('kind') in NOT:
        return NOT[el['kind']]
    place = A.view_place(doc, sheet, el)
    if place is None:
        return 'the view is still being drawn'
    if A.view_basis(place) is None:
        return 'this view has no model behind it'
    if any(e.get('type') == 'part_dims' and e.get('view') == el['id'] for e in sheet.get('elements') or []):
        return 'this view carries the sizes of the whole part: draw it on the same view on another sheet'
    return None


def broken_out(doc, args):
    """broken_out: id; a shape on the sheet (mm): cx, cy, r or points (smooth: a closed curve through them); how deep: depth (mm behind the
    front of the part) or to {'view', 'x', 'y'}: a point clicked in another view that shows the depth. out: change that one (its shape, its
    depth or both)."""
    from . import anchors as A
    sheet, el, place = _view(doc, args)
    why = refused(doc, sheet, el)
    if why:
        raise ValueError(why)
    rows = list(el.get('breakout') or [])
    old = next((b for b in rows if b['id'] == args.get('out')), None)
    if args.get('out') and old is None:
        raise ValueError('that broken-out section is gone')
    new = {k: v for k, v in (old or {}).items() if k in ('boundary', 'center', 'r', 'points', 'smooth')}
    if args.get('r') is not None or args.get('points'):
        new = _shape(place, args)
    if not new:
        raise ValueError('draw a shape around what the cut must show')
    if args.get('to'):
        new['at'] = _depth_at(doc, place, args['to'])
    elif args.get('depth') not in (None, ''):
        new['depth'] = round(float(args['depth']), 4)
        if not 0 < new['depth'] < 1e6:
            raise ValueError('the depth is measured from the front of the part: type more than 0')
    elif old:
        new.update({k: old[k] for k in ('at', 'depth') if k in old})
    else:
        raise ValueError('say how deep the cut goes: click it in another view, or type it')
    ring = polygon(new) if new['boundary'] == 'profile' else specs({'breakout': [new]})[0]['points']
    if _crosses(ring, ring, same=True):
        raise ValueError('the shape crosses itself: draw it again')
    for other in rows:
        if other is not old and _over(ring, specs({'breakout': [other]})[0]['points']):
            raise ValueError('it lies over the other broken-out section of this view: move it clear, or change that one')
    new['id'] = old['id'] if old else next('o%d' % n for n in range(1, 1000) if 'o%d' % n not in {b['id'] for b in rows})
    el['breakout'] = [new if b is old else b for b in rows] if old else rows + [new]
    return {'id': el['id'], 'out': new['id'], 'redraw': [el['id']]}


def remove_broken_out(doc, args):
    """Take a broken-out section off (out), or every one of the view."""
    _sheet, el, _place = _view(doc, args)
    rows = [b for b in el.get('breakout') or [] if args.get('out') not in (None, '', b['id'])]
    gone = len(el.get('breakout') or []) - len(rows)
    if rows:
        el['breakout'] = rows
    else:
        el.pop('breakout', None)
    return {'id': el['id'], 'removed': gone, 'redraw': [el['id']] if gone else []}


def _shape(place, args):
    from . import anchors as A
    if args.get('points'):
        pts = [[round(c, 4) for c in A.to_model(place, *p)] for p in args['points']]
        if len(pts) < 3:
            raise ValueError('a shape needs three points or more')
        new = {'boundary': 'profile', 'points': pts}
        if args.get('smooth'):
            new['smooth'] = True
        clip = {'boundary': 'profile', 'points': polygon(new)}
    else:
        new = {'boundary': 'circle', 'center': [round(c, 4) for c in A.to_model(place, args['cx'], args['cy'])], 'r': round(float(args['r']) / place['s'], 4)}
        clip = new
    box = _box(clip)
    if min(box[1] - box[0], box[3] - box[2]) * place['s'] < LEAST_MM:
        raise ValueError('the shape is too small: draw it larger')
    return new


def _depth_at(doc, place, to):
    """Where along the view's line of sight a point clicked in another view stands."""
    from . import anchors as A
    from .viewcuts import whole_of
    _s, _el, other = _view(doc, {'id': to.get('view')})
    mine, look = A.view_basis(place), A.view_basis(other)
    if look is None or abs(sum(a * b for a, b in zip(mine[0], look[0]))) > 1e-4:
        raise ValueError('that view does not show how deep the cut goes: click in one that looks at the part from the side, or type the depth')
    ku, kv = (sum(a * b for a, b in zip(mine[0], look[i])) for i in (1, 2))
    u, v = A.to_model(other, float(to['x']), float(to['y']))
    e = whole_of(other['geom'])['extent']
    ends = [ku * a + kv * b for a in e[:2] for b in e[2:]]
    at = ku * u + kv * v
    if not min(ends) < at < max(ends):
        raise ValueError('click on the part: that point is past it')
    return round(at, 4)


def _crosses(one, two, same=False):
    """True when the outlines of two closed shapes cross (same: one shape with itself, its joints left out)."""
    def side(a, b, p):
        return (b[0] - a[0]) * (p[1] - a[1]) - (b[1] - a[1]) * (p[0] - a[0])
    n, m = len(one), len(two)
    for i in range(n):
        a, b = one[i], one[(i + 1) % n]
        for j in range(i + 1 if same else 0, m):
            if same and (j - i in (0, 1) or (j + 1) % m == i):
                continue
            c, d = two[j], two[(j + 1) % m]
            if side(a, b, c) * side(a, b, d) < 0 and side(c, d, a) * side(c, d, b) < 0:
                return True
    return False


def _over(one, two):
    from .detail import _in_polygon
    return _crosses(one, two) or _in_polygon(*two[0], one) or _in_polygon(*one[0], two)


# ---------------------------------------------------------------- what the page and the checks read
def handles(place, el):
    """[{'id', a shape on the sheet as a crop's (viewcuts.outline), 'depth' (mm), 'nothing'}] for the editor."""
    from .viewcuts import outline
    told = place['geom'].get('breakouts') or []
    out = []
    for i, b in enumerate(el.get('breakout') or []):
        row = dict(outline(place, b), id=b['id'])
        if i < len(told) and right(place['geom'], el):
            row['depth'] = round(told[i]['front'] - told[i]['at'], 4)
            row['nothing'] = bool(told[i].get('nothing'))
        elif b.get('depth') is not None:
            row['depth'] = b['depth']
        out.append(row)
    return out


def warnings(doc):
    from .viewsheet import view_geometry
    out = []
    for sheet in doc.sheets:
        for el in sheet.get('elements') or []:
            geom = view_geometry(el.get('geom')) if el.get('type') == 'view' and el.get('breakout') else None
            if geom and any(t.get('nothing') for t in geom.get('breakouts') or []):
                out.append('%s: a broken-out section cuts nothing at its depth. Change its depth or its shape, or remove it.' % _label(el))
    return out
