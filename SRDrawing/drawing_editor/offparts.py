"""A balloon's leader in an exploded view keeps off the other parts where a free place exists (handbuilt-cad DRAWING-RULES 24a, `offparts.py`,
read only, credit: handbuilt-cad, ADR-009).

Used after the balloons have their places: only a leader that runs over another part is moved, to another point of its own part or a place
farther out, and only where it then runs over fewer parts and nothing else gets worse. So a view with no such leader keeps its balloons, and a
leader with no such place stays. The engineer's own balloons are never moved."""
import math

import numpy as np

from sheet2d.model import DrawingDocument
from sheet2d.viewsheet import view_geometry

from . import links

OVER = 1.0                      # mm of a leader on another part that count
TIPS = 24                       # points of the part tried
NEAREST = 80                    # places tried for each
FARTHER = (0, 8, 16, 26, 38)    # mm the places stand farther out than usual
STEP = 2.5                      # mm between two places
WORTH = 1000.0                  # one part less under a leader counts before any length


class _Parts:
    """Which BOM item is seen at each point of the sheet in an exploded view."""

    def __init__(self, step, drawing, el, geom):
        from sheet2d.partpick import _frame, bom_key_of, names_apart, picture
        ids, self.extent, names = picture(step, drawing, el, geom)
        keys = [bom_key_of(drawing, name) or i for i, name in enumerate(names_apart(step, drawing, names))]
        self.rows = {key: i for i, key in enumerate(dict.fromkeys(keys))}
        self.ids = np.append(np.array([self.rows[key] for key in keys], int), -1)[ids]
        to_view, _ = _frame(drawing, el, geom)
        (u0, v0), (u1, v1) = to_view(0.0, 0.0), to_view(1.0, 1.0)
        self.at, self.by = np.array([u0, v0]), np.array([u1 - u0, v1 - v0])

    def under(self, paths, key):
        """(how many other parts each leader runs over, for how many mm in all). paths: (n, 3, 2)."""
        paths = np.asarray(paths, float)
        runs = np.hypot(*np.moveaxis(paths[:, 1:] - paths[:, :-1], -1, 0))
        t = (np.arange(200) + 0.5) / 200
        pts = paths[:, :-1, None] + (paths[:, 1:] - paths[:, :-1])[:, :, None] * t[None, None, :, None]
        u, v = np.moveaxis(pts * self.by + self.at, -1, 0)
        (u0, u1, v0, v1), (h, w) = self.extent, self.ids.shape
        c, r = np.floor((u - u0) / (u1 - u0) * w).astype(int), np.floor((v1 - v) / (v1 - v0) * h).astype(int)
        on = (c >= 0) & (c < w) & (r >= 0) & (r < h)
        seen = np.where(on, self.ids[np.clip(r, 0, h - 1), np.clip(c, 0, w - 1)], -1)
        count, length = np.zeros(len(paths), int), np.zeros(len(paths))
        for other in set(np.unique(seen).tolist()) - {-1, self.rows.get(key, -1)}:
            mm = ((seen == other).sum(-1) * runs / len(t)).sum(-1)
            count += mm > OVER
            length += mm * (mm > OVER)
        return count, length


def _places(box, out):
    """Places round the rectangle, the circle's middle `out` mm outside it and then farther."""
    spots = []
    for more in FARTHER:
        x0, y0, x1, y1 = box[0] - out - more, box[1] - out - more, box[2] + out + more, box[3] + out + more
        xs, ys = np.arange(x0, x1, STEP), np.arange(y0, y1, STEP)
        spots += [(x, y) for x in xs for y in (y0, y1)] + [(x, y) for y in ys for x in (x0, x1)]
    return np.array(spots)


def over_parts(step, doc, vid, parts=None):
    """{balloon of view `vid`: how many other parts its leader runs over}, those over none left out."""
    from sheet2d.callouts import path_of
    from sheet2d.partpick import balloon_tip
    drawing = DrawingDocument.from_dict(doc)
    sheet, el = links.find_view(doc, vid)
    parts, out = parts or _Parts(step, drawing, el, view_geometry(el['geom'])), {}
    for b in sheet['elements']:
        if b.get('type') == 'balloon' and b.get('view') == vid and not b.get('off'):
            n = int(parts.under([path_of((float(b['x']), float(b['y'])) + tuple(balloon_tip(drawing, b)))], b['bom_key'])[0][0])
            if n:
                out[b['id']] = n
    return out


def keep_off(ses, doc, vid, only=None):
    """The drawing with the program's leaders of the exploded view `vid` off the other parts where they can be. only: ids of the balloons
    that may move; None for all."""
    from sheet2d.callouts import bends
    from sheet2d.canvas import balloon_radius
    from sheet2d.model import find_element, item_of
    from sheet2d.partpick import balloon_tip, bom_key_of, leader_tips, parts_shown
    from .first_explode import tie
    from .viewroom import crossed
    el = links.find_view(doc, vid)[1]
    if ses.step is None or el.get('kind') != 'exploded' or view_geometry(el.get('geom')) is None:
        return doc
    try:
        drawing, points = DrawingDocument.from_dict(doc), {}
        geom = view_geometry(el['geom'])
        parts = _Parts(ses.step, drawing, el, geom)
        had = over_parts(ses.step, doc, vid, parts)
        if had:
            leader_tips(drawing, el, geom, parts_shown(ses.step, drawing, el, geom), outer=True, keep=points)
    except Exception:  # noqa: BLE001 - no picture of the parts: the balloons stay as they are
        return doc
    tangled = crossed(doc, vid) if had else {}
    tips = {}
    for name, (solid, pts) in points.items():
        tips.setdefault(bom_key_of(drawing, name), []).extend((tuple(p), solid) for p in pts)
    for one in sorted(had, key=lambda k: (-had[k], k)):
        b = next(e for e in links.find_view(doc, vid)[0]['elements'] if e.get('id') == one)
        if not b.get('auto') or b.get('by_hand') or only is not None and one not in only:
            continue
        got = _better(doc, vid, one, had[one], parts, tips.get(b['bom_key']) or [])
        if got is None:
            continue
        (x, y), (ax, ay), solid = got
        new = dict(doc, sheets=[dict(s, elements=[dict(e, x=round(x, 4), y=round(y, 4), ax=round(ax, 4), ay=round(ay, 4))
                                                  if e.get('id') == one else dict(e) for e in s.get('elements') or []]) for s in doc['sheets']])
        tie(new, vid, {b['bom_key']: {'solid': solid}}, room=False)
        now, mess = over_parts(ses.step, new, vid, parts), crossed(new, vid)
        made = DrawingDocument.from_dict(new)
        bent = bends((x, y) + tuple(balloon_tip(made, find_element(made, one)[1])), balloon_radius(item_of(made, b['bom_key']) or ''))     # its arrow may sit on another side of a round edge now
        if bent and sum(now.values()) < sum(had.values()) and sum(mess.values()) <= sum(tangled.values()):
            doc, had, tangled = new, dict(had, **{k: now.get(k, 0) for k in had}), mess
    return doc


def _better(doc, vid, one, had, parts, tips):
    """(balloon's middle, its tip, the tip's solid) where the leader of balloon `one` runs over fewer parts than `had`, touching nothing;
    None when there is no such place. tips: [(point on the part, its solid)]."""
    from sheet2d.callouts import BALLOON_R, CLEAR, PAD, TIP_MIN_SEP, _free, bends, faces, path_of, runs_into, tangled
    from sheet2d.canvas import balloon_radius
    from sheet2d.commands import _balloon_blockers
    from sheet2d.model import find_element, item_of, size_of
    from sheet2d.partpick import balloon_tip
    drawing = DrawingDocument.from_dict(doc)
    sheet, el = find_element(drawing, vid)
    mine = next(b for b in sheet['elements'] if b.get('id') == one)
    r = max(BALLOON_R, balloon_radius(item_of(drawing, mine['bom_key']) or ''))
    clear = max(CLEAR, r + 1.2)
    tips = tips[::max(1, len(tips) // TIPS)]
    rest = [(float(b['x']), float(b['y'])) + tuple(balloon_tip(drawing, b)) for b in sheet['elements']
            if b.get('type') == 'balloon' and not b.get('off') and b.get('id') != one]
    box = (float(el['x']), float(el['y']), float(el['x']) + float(el['w']), float(el['y']) + float(el['h']))
    blockers = _balloon_blockers(drawing, sheet, el)
    others = [k for k in blockers if max(abs(p - q) for p, q in zip(k, box)) > 1e-6]
    spec = size_of(drawing, sheet.get('size') or 'B')
    wide, high = float(spec['width']), float(spec['height'])
    spots = [q for q in _places(box, max(PAD, clear + 1.3)).tolist() if _free(q[0], q[1], blockers, [o[:2] for o in rest], wide, high, clear)]
    best = None
    for tip, solid in tips:
        if any(math.dist(tip, o[2:]) < TIP_MIN_SEP for o in rest):
            continue
        near = sorted((math.dist(q, tip), q) for q in spots)[:NEAREST]
        ways = [(q[0], q[1]) + tip for _far, q in near]
        ways = [p for p in ways if bends(p, r)]
        if not ways:
            continue
        paths = [path_of(p) for p in ways]
        count, mm = parts.under(paths, mine['bom_key'])
        cost = [WORTH * n + m + math.dist(a, k) + math.dist(k, e) for n, m, (a, k, e) in zip(count, mm, paths)]
        for i in sorted(range(len(ways)), key=lambda i: cost[i]):
            if count[i] >= had or best and cost[i] >= best[0]:
                break
            p = ways[i]
            if not any(tangled(p, o, clear) or faces(p, o) for o in rest) and not any(runs_into(p, k) for k in others):
                best = cost[i], p[:2], tip, solid
                break
    return best and best[1:]
