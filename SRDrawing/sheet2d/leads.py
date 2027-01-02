"""The shape of every annotation leader (ADR-354, handbuilt-cad DRAWING-RULES 108a, `dwg.bent`; credit: handbuilt-cad, read only).

Daniel, 2026-12-26: "All leaders (note, item, balloon, or dim) must come off the feature with a bent leader that finishes with a
horizonal line going to the text." So a leader is three points: its tip on the feature, the knee, and its end at the side of the text,
balloon or flag. The part from the tip to the knee runs at an angle, the part from the knee to the end is level. Whoever places a text
or a balloon looks for a spot where `problem` finds nothing. The lengths and angles are handbuilt-cad's.

A drawing saved before this keeps its straight leaders until a Rebuild (`style`, savedwords). Plain Python."""
import math

LEVEL = 4.0                 # the level part, mm on paper; longer where the angled part would come out too flat
LEVEL_MIN = 1.5             # shorter than this does not read as a level end
LEG_MIN = 4.0               # the angled part: the arrowhead and at least 1 mm of line
LEG = 8.0                   # what a placer gives it where there is room
FLAT, STEEP = 15.0, 80.0    # degrees from level: outside these the angled part reads as a level or an upright line
GOOD = (30.0, 65.0)         # what a placer looks for first

KEY = 'leaders'             # the drawing file's word for it: 'bent', or 'straight' in a drawing saved before ADR-354
TYPES = ('balloon', 'note_flag', 'hole', 'dim', 'text_note', 'flat_item', 'part_dims', 'part_radii', 'gdt')


def style(doc):
    """'bent', or 'straight' for a saved drawing that is not rebuilt yet."""
    from .savedwords import keep
    return keep(doc, KEY, 'bent')


def used(sheets):
    """True when something on these sheets (dicts) can have a leader."""
    return any(el.get('type') in TYPES for s in sheets or [] for el in s.get('elements') or [])


def angle(a, b):
    """Degrees between the line a-b and level, 0 to 90."""
    return math.degrees(math.atan2(abs(b[1] - a[1]), abs(b[0] - a[0])))


def bent(tip, end, side, r=0.0, level=LEVEL):
    """[tip, knee, end] of a leader. side: 1 when the text lies right of `end`, -1 left of it. r: the paper radius of a circle whose
    middle is `tip`: the leader then points at the middle and its tip is on the circle, on the side of the knee. An angled part flatter
    than GOOD gets its knee nearer the feature, so the level part grows. Level with its feature it cannot bend: `problem` says so."""
    cx, cy, ex, ey = float(tip[0]), float(tip[1]), float(end[0]), float(end[1])
    kx = ex - side * level
    dx, dy = (kx - cx) * side, abs(ey - cy)
    if dx > 0 and dy > 1e-6 and math.degrees(math.atan2(dy, dx)) < GOOD[0]:
        kx = cx + side * dy / math.tan(min(math.radians(45), math.asin(min(1.0, dy / (r + LEG_MIN)))))
        if (ex - kx) * side < level:
            kx = ex - side * level
    run = math.hypot(kx - cx, ey - cy)
    at = (cx + (kx - cx) / run * r, cy + (ey - cy) / run * r) if r and run > 1e-9 else (cx, cy)
    return [at, (kx, ey), (ex, ey)]


def problem(path):
    """What is wrong with a leader's shape, in words, or None."""
    p, k, e = path
    a = angle(p, k)
    leg = math.dist(p, k)
    if leg < 1e-6 or a < FLAT:
        return 'it runs level into the feature: move its text or balloon higher or lower'
    if a > STEEP:
        return 'it runs upright into the feature: move its text or balloon to one side'
    if abs(e[0] - k[0]) < LEVEL_MIN - 1e-6:
        return 'its level part is too short to see'
    if leg < LEG_MIN - 1e-6:
        return 'its angled part is too short to see: move its text or balloon away from the feature'
    return None


def doubles_back(path):
    """True when the level part goes back over the angled one, like a hook."""
    return (path[1][0] - path[0][0]) * (path[2][0] - path[1][0]) < 0


def cost(path):
    """How far the shape is from what reads best, in mm of extra length a placer trades for it."""
    a = angle(path[0], path[1])
    return 0.5 * max(GOOD[0] - a, a - GOOD[1], 0.0) + 3 * max(0.0, LEG - math.dist(path[0], path[1])) + 60 * doubles_back(path)


def balloon(x, y, ax, ay, r):
    """The leader of a circle of radius r at (x, y): into its side nearer the tip."""
    side = 1 if x >= ax else -1
    return bent((ax, ay), (x - side * r, y), side)


def legs(path):
    return list(zip(path, path[1:]))


def on_round(el, end, side):
    """The leader of a sheet element with its tip at ax, ay: `round` when that is on a circle of the view
    (`anchors.write_round`), which counts only for the tip it was written with."""
    ax, ay = float(el['ax']), float(el['ay'])
    x, y, r, tx, ty = el.get('round') or (ax, ay, 0.0, ax, ay)
    if abs(ax - tx) > 0.001 or abs(ay - ty) > 0.001:
        x, y, r = ax, ay, 0.0
    return bent((x, y), end, side, r)


def of_sheet(doc, sheet):
    """[(element, its bent leader)] of everything on the sheet that was put there one by one: balloons, flags, notes, callouts."""
    from .canvas import balloon_radius, note_flag_shape
    from .gdt import leader_path
    from .model import item_of, note_number
    from .partpick import balloon_tip
    from .richtext import leader_of
    out = []
    for el in sheet.get('elements') or []:
        kind = el.get('type')
        num = lambda *keys: [float(el[k]) for k in keys]
        try:
            if kind == 'balloon' and item_of(doc, el.get('bom_key')) is not None:
                (x, y), (ax, ay), r = num('x', 'y'), balloon_tip(doc, el), balloon_radius(item_of(doc, el['bom_key']))
                if math.hypot(ax - x, ay - y) > r:
                    out.append((el, balloon(x, y, ax, ay, r)))
            elif kind == 'note_flag' and note_number(doc, el.get('note_key')) is not None:
                x, y, ax, ay = num('x', 'y', 'ax', 'ay')
                front = note_flag_shape(x, y, note_number(doc, el['note_key']), ax)[1]
                out.append((el, on_round(el, front, 1 if front[0] < x else -1)))
            elif kind == 'hole':
                x, y, ax = num('x', 'y', 'ax')
                out.append((el, on_round(el, (x, y), 1 if ax <= x else -1)))
            elif kind == 'text_note' and el.get('ax') is not None:
                out.append((el, leader_of(el)))
            elif kind == 'gdt':
                path = leader_path(el, doc.properties)          # a datum's line is square to its edge: no bent leader (ADR-381)
                if path:
                    out.append((el, path))
            elif kind == 'dim' and el.get('measure') in ('diameter', 'radius', 'chamfer'):
                x, y, tx, ty = num('x1', 'y1', 'tx', 'ty')
                out.append((el, bent((x, y), (tx, ty), 1 if tx >= x else -1, 0.0 if el['measure'] == 'chamfer' else float(el.get('r') or 0.0))))
        except (KeyError, TypeError, ValueError):
            continue
    return out
