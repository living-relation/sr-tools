"""Where the tags of a hole table stand on a view (handbuilt-cad DRAWING-RULES 52, `tabletags.settle`; credit: handbuilt-cad, read only; ADR-400).

A reader takes a tag for the hole it stands in or is nearest to. So each tag stands right beside its own feature or in it, with no line
of the view between the two and no other feature as near. Where its letters do not fit, all tags of that table get smaller, down to
MIN_H; where that is not enough, a leader runs from the tag to its feature. The Dimensions sheet (`partdims`) and the flat pattern
(`flatsheet`) both place their tags here.

A feature's outline is a circle (x, y, r) or a list of points, in mm on the sheet. Plain Python."""
import math

from . import leads
from .autodims import _gap_to, _seg_hits
from .callouts import crosses
from .font import text_width_mm

HEIGHTS = (2.0, 1.8, 1.6, 1.4)      # letter heights, mm on paper: one for all tags of a table
REACH = 6.0             # from the feature's outline to the tag's letters
NEARER = 0.2            # another feature this close to being as near counts as near
GAPS = (0.5, 1.2, 2.0, 3.0)
SIDE = 0.25             # kept between a tag's letters and the outline they stand in
TEXT_GAP = 1.0          # between a leader's end and the tag
OFF_HOLES = 1.5         # a leader keeps this far from a hole it does not point at, where it can (rule 27b)
FEW = 12                # with more tags than this left over, trying another order does not help: the view is too small
LINE_OFF = 0.5          # letters stay this far from another tag's leader
FAR = 27.0              # how far from its feature a tag with a leader is looked for


def _round(shape):
    return isinstance(shape, tuple)


def holds(shape, p):
    """True when the point is inside the outline."""
    if _round(shape):
        return math.dist(shape[:2], p) < shape[2]
    inside = False
    for a, b in zip(shape, shape[1:] + shape[:1]):
        if (a[1] > p[1]) != (b[1] > p[1]) and p[0] < a[0] + (p[1] - a[1]) * (b[0] - a[0]) / (b[1] - a[1]):
            inside = not inside
    return inside


def _to_line(p, a, b):
    dx, dy = b[0] - a[0], b[1] - a[1]
    t = min(1.0, max(0.0, ((p[0] - a[0]) * dx + (p[1] - a[1]) * dy) / ((dx * dx + dy * dy) or 1.0)))
    return a[0] + t * dx, a[1] + t * dy


def _clamped(p, box):
    return min(max(p[0], box[0]), box[2]), min(max(p[1], box[1]), box[3])


def nearest(box, shape):
    """(point of the box, point of the outline, distance): 0 when they meet or one is in the other."""
    if _round(shape):
        x, y, r = shape
        p = _clamped((x, y), box)
        d = math.dist(p, (x, y))
        return p, ((x + (p[0] - x) * r / d, y + (p[1] - y) * r / d) if d > 1e-9 else p), max(0.0, d - r)
    mid = ((box[0] + box[2]) / 2, (box[1] + box[3]) / 2)
    best = (mid, mid, 0.0) if holds(shape, mid) else None
    for a, b in zip(shape, shape[1:] + shape[:1]):
        if best is not None and best[2] == 0.0:
            break
        if _seg_hits(a, b, box):
            return mid, mid, 0.0
        for p, q in [(_clamped(c, box), c) for c in (a, b)] + [((x, y), _to_line((x, y), a, b)) for x in box[::2] for y in box[1::2]]:
            d = math.dist(p, q)
            if best is None or d < best[2]:
                best = (p, q, d)
    return best


def _fits(box, shape):
    """True when the letters stand in the outline, clear of it."""
    corners = [(x, y) for x in box[::2] for y in box[1::2]]
    if _round(shape):
        return all(math.dist(c, shape[:2]) <= shape[2] - SIDE for c in corners)
    grown = (box[0] - SIDE, box[1] - SIDE, box[2] + SIDE, box[3] + SIDE)
    return all(holds(shape, c) for c in corners) and not any(_seg_hits(a, b, grown) for a, b in zip(shape, shape[1:] + shape[:1]))


def misread(box, own, others):
    """True when a tag whose letters fill the box does not read as its own feature's."""
    if holds(own, ((box[0] + box[2]) / 2, (box[1] + box[3]) / 2)):
        return False
    d = nearest(box, own)[2]
    return d > REACH or any(nearest(box, s)[2] < d + NEARER for s in _by(_grown(box, d + NEARER), others))


def _extent(shape):
    if _round(shape):
        x, y, r = shape
        return x - r, y - r, x + r, y + r
    xs, ys = [p[0] for p in shape], [p[1] for p in shape]
    return min(xs), min(ys), max(xs), max(ys)


def _spots(own, w, h):
    """Lower left corners for a tag w x h, the best first: right beside the feature, in it, then a little farther."""
    x0, y0, x1, y1 = _extent(own)
    cx, cy = (x0 + x1) / 2, (y0 + y1) / 2
    out = []
    for g in GAPS:
        if _round(own):
            d = 0.71 * (own[2] + g) + 0.05
            left, right, low, high = cx - d, cx + d, cy - d, cy + d
        else:
            left, right, low, high = x0 - g, x1 + g, y0 - g, y1 + g
        out += [(right, high), (left - w, high), (right, low - h), (left - w, low - h), (cx - w / 2, y1 + g), (cx - w / 2, y0 - g - h),
                (x1 + g, cy - h / 2), (x0 - g - w, cy - h / 2)]
        if g == GAPS[0]:        # in it: off the center mark of a round hole
            out += [(cx + 0.8, cy + 0.8), (cx - 0.8 - w, cy + 0.8), (cx + 0.8, cy - 0.8 - h), (cx - 0.8 - w, cy - 0.8 - h)] if _round(own) else [(cx - w / 2, cy - h / 2)]
    return out


def _meet(a, b):
    return a[0] < b[2] and b[0] < a[2] and a[1] < b[3] and b[1] < a[3]


def _grown(box, by=LINE_OFF):
    return box[0] - by, box[1] - by, box[2] + by, box[3] + by


def _by(box, shapes):
    """The outlines that can reach into the box."""
    return [s for s in shapes if _meet(_extent(s), box)]


def _hit(leg, rects):
    """True when a leg of a leader meets one of the rectangles."""
    (a, b), (c, d) = leg
    span = _grown((min(a, c), min(b, d), max(a, c), max(b, d)), 1e-6)
    return any(_meet(span, r) and _seg_hits(*leg, r) for r in rects)


def _beside(tag, h, own, others, lines, taken):
    """The box of a tag that reads as its own feature's and covers nothing, or None."""
    w = text_width_mm(tag, h)
    for x, y in _spots(own, w, h):
        box = (x, y, x + w, y + h)
        inside = holds(own, (x + w / 2, y + h / 2))
        if inside and not _fits(box, own) or any(_meet(box, t) for t in taken) or lines.covers(box) or misread(box, own, others):
            continue
        p, q, _d = nearest(box, own)
        if inside or _round(own) and own[2] >= 8.0 or not lines.crossed(p, (q[0] + (p[0] - q[0]) * 0.1, q[1] + (p[1] - q[1]) * 0.1)):
            return box
    return None


def _clear_of(leg, shape):
    """How far a leg of a leader stays from an outline."""
    if _round(shape):
        return _gap_to(shape[:2], *leg) - shape[2]
    edges = list(zip(shape, shape[1:] + shape[:1]))
    if holds(shape, leg[0]) or any(crosses(*leg, a, b) for a, b in edges):
        return 0.0
    return min([_gap_to(p, *leg) for p in shape] + [_gap_to(p, a, b) for p in leg for a, b in edges])


def _led(tag, h, own, others, lines, taken, led, room):
    """(box, leader) of a tag that stands apart, its leader running to its own feature clear of every other, or None."""
    w = text_width_mm(tag, h)
    x0, y0, x1, y1 = _extent(own)
    c, r = ((x0 + x1) / 2, (y0 + y1) / 2), max(x1 - x0, y1 - y0) / 2
    solid = [_grown(t) for t in taken]
    best = None
    for far in range(int(r) + 5, int(r + FAR), 2):
        if best and far - r - w > best[0]:
            break
        for turn in range(0, 360, 15):
            x, y = c[0] + far * math.cos(math.radians(turn)) - w / 2, c[1] + far * math.sin(math.radians(turn)) - h / 2
            box = (x, y, x + w, y + h)
            if x < room[0] or y < room[1] or x + w > room[2] or y + h > room[3] or any(_meet(box, t) for t in solid) or lines.covers(box) \
                    or any(nearest(box, s)[2] < SIDE for s in _by(_grown(box), [own] + others)) or any(_hit(leg, [_grown(box)]) for path in led for leg in leads.legs(path)):
                continue
            side = 1 if x + w / 2 > c[0] else -1
            path = leads.bent(c, (x - TEXT_GAP if side > 0 else x + w + TEXT_GAP, y + h / 2), side, own[2] if _round(own) else 0.0)
            if not _round(own):
                from .cutouts import edge_toward
                path[0] = tuple(edge_toward(own, c, path[1]))
            legs = leads.legs(path)
            if leads.problem(path) or leads.doubles_back(path) or any(_hit(leg, solid) for leg in legs) \
                    or any(crosses(p, q, a, b) for p, q in legs for other in led for a, b in leads.legs(other)):
                continue
            gap = min([_clear_of(leg, s) for leg in legs for s in _by(_grown((min(leg[0][0], leg[1][0]), min(leg[0][1], leg[1][1]), max(leg[0][0], leg[1][0]), max(leg[0][1], leg[1][1])), OFF_HOLES), others)] or [OFF_HOLES])
            if gap < SIDE:
                continue
            cost = math.dist(path[0], path[1]) + math.dist(path[1], path[2]) + leads.cost(path) + 20 * (gap < OFF_HOLES) + 3 * sum(lines.crossed(p, q) for p, q in legs)
            if best is None or cost < best[0]:
                best = cost, box, path
    return best and best[1:]


def settle(tags, shapes, lines, room, taken=()):
    """[(tag, x, y, letter height, leader or None, True when it reads as its own feature's)]. tags: [(tag, a point in its feature, that feature's
    outline)]; shapes: the outlines of everything the view shows; lines: `autodims.Grid` of its other lines; room: where a tag with a leader
    may stand; taken: boxes already in use."""
    near = []
    for _tag, c, own in tags:
        a = _extent(own)
        reach = (a[0] - FAR, a[1] - FAR, a[2] + FAR, a[3] + FAR)
        apart = lambda s: not holds(s, c) and not (nearest(c + c, s)[2] < own[2] - 0.05 if _round(own) else holds(own, _extent(s)[:2]))
        near.append([s for s in shapes if _meet(_extent(s), reach) and apart(s)])
    rows = [(tag, own, others) for (tag, _c, own), others in zip(tags, near)]
    best = None
    for h in HEIGHTS:       # the largest letters with which every tag stands at its feature, else the ones that need the fewest leaders
        got = _stand(rows, h, lines, room, taken, set(), False)
        if best is None or got.count(None) < best[1].count(None):
            best = h, got
        if None not in got:
            break
    h, got = best
    if None in got:
        best = None
        for small in dict.fromkeys((h, HEIGHTS[-1])):
            first = set()
            for _try in range(6):       # a leader that found no way out goes first the next time: the others then stand clear of it
                got = _stand(rows, small, lines, room, taken, first, True)
                lost = {i for i, g in enumerate(got) if g is None}
                if best is None or len(lost) < best[1].count(None):
                    best = small, got
                if not lost - first or len(lost) > FEW:
                    break
                first |= lost
            if None not in best[1]:
                break
        h, got = best
    out, used = [], list(taken) + [g[0] for g in got if g]
    for (tag, own, others), g in zip(rows, got):
        right = g is not None
        if not right:
            w = text_width_mm(tag, h)
            boxes = [(x, y, x + w, y + h) for x, y in _spots(own, w, h)[:8]]
            g = min(boxes, key=lambda b: (sum(_meet(b, t) for t in used), misread(b, own, others), lines.covers(b))), None
            used.append(g[0])
        out.append((tag, g[0][0], g[0][1], h, g[1], right))
    return out


def _along(path):
    """Small boxes along a leader."""
    out = []
    for p, q in leads.legs(path):
        n = max(1, int(math.dist(p, q)))
        pts = [(p[0] + (q[0] - p[0]) * i / n, p[1] + (q[1] - p[1]) * i / n) for i in range(n + 1)]
        out += [_grown((min(a[0], b[0]), min(a[1], b[1]), max(a[0], b[0]), max(a[1], b[1]))) for a, b in zip(pts, pts[1:])]
    return out


def _stand(rows, h, lines, room, taken, first, leaders):
    """[(box, leader or None) or None] of the tags [(tag, own outline, the others near it)] with letters h high. first: the ones that get their
    leader before the others have a place; leaders: False leaves out the ones that do not stand at their feature."""
    got, used, led = [None] * len(rows), list(taken), []

    def keep(i, found):
        got[i] = found
        used.append(_grown(found[0]) if found[1] else found[0])
        if found[1]:
            led.append(found[1])

    def lead(i):
        found = _led(rows[i][0], h, *rows[i][1:], lines, used, led, room)
        if found:
            keep(i, found)
            used.extend(_along(found[1]))
    for i in sorted(first):
        lead(i)
    for i, (tag, own, others) in enumerate(rows):
        box = None if i in first else _beside(tag, h, own, others, lines, used)
        if box:
            keep(i, (box, None))
    for i in range(len(rows)) if leaders else ():
        if got[i] is None and i not in first:
            lead(i)
    return got


def unclear(spots, view):
    """The line in Checks for the tags nothing could be done for."""
    off = [s[0] for s in spots if not s[5]]
    return ['hole table: %s in the %s %s no clear place at %s own %s: give the view a larger scale' % (
        ', '.join(off), view, *(('has', 'its', 'hole') if len(off) == 1 else ('have', 'their', 'holes')))] if off else []


def boxes(spots):
    """The rectangles the tags and their leaders take, for whatever is placed after them."""
    return [(x, y, x + text_width_mm(tag, h), y + h) for tag, x, y, h, _path, _right in spots] + [b for s in spots if s[4] for b in _along(s[4])]


def draw(sh, spots):
    from .canvas import leader
    for tag, x, y, h, path, _right in spots:
        if path:
            leader(sh, path)
        sh.txt(x, y, tag, h=h, ha='left', va='bottom')


def outlines(geom, place):
    """Every closed outline a view shows, on the sheet: circles, and lines and arcs that close with nothing else meeting them (a slot, a pocket,
    a raised shape)."""
    from .anchors import to_sheet
    out, bits = [], []
    for ln in geom.get('lines') or []:
        if (ln.get('style') or 'vis') != 'vis':
            continue
        if ln['kind'] == 'circle':
            out.append(tuple(to_sheet(place, *ln['c'])) + (ln['r'] * place['s'],))
        elif ln['kind'] == 'arc':
            n = max(2, int(abs(ln['a1'] - ln['a0']) / 0.26))
            turns = [ln['a0'] + (ln['a1'] - ln['a0']) * i / n for i in range(n + 1)]
            bits.append([(ln['c'][0] + ln['r'] * math.cos(t), ln['c'][1] + ln['r'] * math.sin(t)) for t in turns])
        elif ln['kind'] == 'poly' and len(ln['pts']) > 1:
            bits.append([tuple(p[:2]) for p in ln['pts']])
    nodes, at = {}, []

    def node(p):
        i, j = round(p[0] / 0.1), round(p[1] / 0.1)
        for k in [(i, j)] + [(i + a, j + b) for a in (-1, 0, 1) for b in (-1, 0, 1)]:
            if k in nodes and math.dist(at[nodes[k]][0], p) < 0.05:
                return nodes[k]
        nodes[(i, j)] = len(at)
        at.append((p, []))
        return len(at) - 1
    ends = []
    for n, pts in enumerate(bits):
        ends.append((node(pts[0]), node(pts[-1])))
        for e in ends[-1]:
            at[e][1].append(n)
    seen = set()
    for n, pts in enumerate(bits):
        if n in seen:
            continue
        loop, (start, here), last = list(pts), ends[n], n
        seen.add(n)
        whole = True
        while here != start:
            nxt = [m for m in at[here][1] if m != last]
            if len(at[here][1]) != 2 or not nxt or nxt[0] in seen:
                whole = False
                break
            last = nxt[0]
            seen.add(last)
            a, b = ends[last]
            loop += bits[last][1:] if a == here else bits[last][-2::-1]
            here = b if a == here else a
        if whole and len(at[start][1]) == 2 and len(loop) > 3:
            out.append([tuple(to_sheet(place, *p)) for p in loop[:-1]])
    return out
