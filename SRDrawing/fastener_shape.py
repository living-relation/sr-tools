"""Measure a solid as a screw, nut or washer (ADR-347). Only plain Fusion object calls; no adsk import, so tests can pass
real solids that answer the same calls (tests/fastener_solids.py).

The outline comes from the points of the solid's mesh, which lie on the true surface, so modeled threads, chamfers and
roundings do not matter. The faces give the axis, the flats and the drive; points on the axis say what is hollow.
Lengths are in cm, as Fusion keeps them.
"""
import math

MOST_FACES = 600            # a screw with real threads has far fewer; a bigger body is no fastener
LONGEST, WIDEST = 40.0, 8.0     # cm: SR Fastener's longest screw and widest washer are well inside
MESH_FINE = 11              # adsk.fusion.TriangleMeshQualityOptions.NormalQualityTriangleMesh
OUTSIDE = 2                 # adsk.fusion.PointContainment.PointOutsidePointContainment
STEPS = 40                  # places looked at along the axis

_seen = {}                  # {Fusion's id of this very shape: its measures}: a design is read several times in one click


def _dot(a, b):
    return a[0] * b[0] + a[1] * b[1] + a[2] * b[2]


def _xyz(p):
    return p.x, p.y, p.z


def _unit(v):
    size = math.sqrt(_dot(v, v)) or 1.0
    return v[0] / size, v[1] / size, v[2] / size


def _less(a, b):
    return a[0] - b[0], a[1] - b[1], a[2] - b[2]


def _faces(body):
    """[(kind, area, a point, a direction, half angle)] of the plain faces."""
    out = []
    for i in range(body.faces.count):
        face = body.faces.item(i)
        g = face.geometry
        kind = str(getattr(g, 'objectType', '')).split('::')[-1]
        if kind == 'Plane':
            out.append((kind, face.area, _xyz(g.origin), _unit(_xyz(g.normal)), 0.0))
        elif kind in ('Cylinder', 'Cone'):
            out.append((kind, face.area, _xyz(g.origin), _unit(_xyz(g.axis)), abs(getattr(g, 'halfAngle', 0.0) or 0.0)))
    return out


def _on_line(point, at, way):
    v = _less(point, at)
    along = _dot(v, way)
    return math.sqrt(max(_dot(v, v) - along * along, 0.0))


def _axis(faces, size):
    """(point, direction) of the line most of the round surface turns about, or None."""
    lines = []
    for kind, area, at, way, _half in faces:
        if kind == 'Plane':
            continue
        for line in lines:
            if abs(_dot(line['way'], way)) > 0.9999 and _on_line(at, line['at'], line['way']) < 0.002 * size + 1e-4:
                line['area'] += area
                break
        else:
            lines.append({'at': at, 'way': way, 'area': area})
    best = max(lines, key=lambda line: line['area'], default=None)
    return (best['at'], best['way']) if best else None


def _nodes(body):
    maker = body.meshManager.createMeshCalculator()
    maker.setQuality(MESH_FINE)
    flat = list(maker.calculate().nodeCoordinatesAsDouble)
    return [tuple(flat[i:i + 3]) for i in range(0, len(flat), 3)]


def _flats(faces, at, way):
    """[(width across, how many faces)] of the flat faces along the axis, widest first."""
    found = []
    for kind, _area, point, normal, _half in faces:
        if kind != 'Plane' or abs(_dot(normal, way)) > 0.01:
            continue
        off = abs(_dot(_less(point, at), normal))
        for f in found:
            if abs(f[0] - off) < 0.015 * max(off, f[0]) + 1e-4:
                f[1].append(normal)
                break
        else:
            found.append([off, [normal]])
    return sorted(((2.0 * off, len(ways), _sides(ways)) for off, ways in found), reverse=True)


def _sides(ways):
    """6 for the flats of a hexagon, 4 for a square, else 0."""
    turns = {round(math.degrees(math.acos(min(1.0, abs(_dot(ways[0], w)))))) for w in ways}
    if len(ways) >= 5 and turns <= {0, 59, 60, 61}:
        return 6
    return 4 if len(ways) == 4 and turns <= {0, 89, 90} and len(turns) > 1 else 0


def measure(body, point):
    """The measures of a solid that may be a screw, nut or washer, or None for one that is not round about one axis.
    point(x, y, z) makes a Fusion point. {'long', 'wide', 'flats', 'bore' (a hole right through), 'blind' (share of the
    axis that is hollow, from the open end)}, and for a screw: 'd', 'under' (length under the head), 'head' (height at the
    full width), 'sunk' (the head is a cone), 'step' (a wider part of the shank), 'drive', 'tip'."""
    key = getattr(body, 'revisionId', None)
    if key and key in _seen:
        return _seen[key]
    got = _measure(body, point)
    if key:
        _seen[key] = got
    return got


def _measure(body, point):
    if not body.faces.count <= MOST_FACES:
        return None
    box = body.boundingBox
    low, high = _xyz(box.minPoint), _xyz(box.maxPoint)
    sides = sorted(high[i] - low[i] for i in range(3))
    if math.sqrt(sum(s * s for s in sides)) > LONGEST or sides[0] > WIDEST * 1.5:
        return None
    faces = _faces(body)
    axis = _axis(faces, sides[2])
    if axis is None:
        return None
    at, way = axis
    side = _unit((way[1], -way[0], 0.0) if abs(way[2]) < 0.9 else (0.0, way[2], -way[1]))
    other = (way[1] * side[2] - way[2] * side[1], way[2] * side[0] - way[0] * side[2], way[0] * side[1] - way[1] * side[0])
    nodes = [_less(n, at) for n in _nodes(body)]
    rows = [(_dot(n, way), math.hypot(_dot(n, side), _dot(n, other)), _dot(n, side), _dot(n, other)) for n in nodes]
    if not rows:
        return None
    first, last = min(r[0] for r in rows), max(r[0] for r in rows)
    wide = max(r[1] for r in rows)
    off = max(abs(max(r[i] for r in rows) + min(r[i] for r in rows)) for i in (2, 3))
    long = last - first
    if long <= 0 or wide > WIDEST or off > 0.06 * wide:
        return None                 # the outline does not sit round the axis: a plate with a hole, a bracket

    def hollow(z, side_step=0.0):
        p = [at[i] + way[i] * z + side[i] * side_step for i in range(3)]
        return int(body.pointContainment(point(*p))) == OUTSIDE
    empty = [hollow(first + long * (i + 0.5) / STEPS) for i in range(STEPS)]
    out = {'long': long, 'wide': 2.0 * wide, 'flats': _flats(faces, at, way), 'bore': None, 'blind': 0.0}
    if all(empty):
        out['bore'] = 2.0 * min(r[1] for r in rows)
        return out
    ends = [next((i for i, e in enumerate(order) if not e), STEPS) / float(STEPS) for order in (empty, empty[::-1])]
    out['blind'] = max(ends)
    deep = 0.9 * out['blind'] * long            # the walls of the hole, not the point of its drill
    out['blind_bore'] = 2.0 * min((r[1] for r in rows if (r[0] - first if ends[0] >= ends[1] else last - r[0]) <= deep), default=0.0)
    out.update(_screw(rows, first, last, wide, ends, faces, at, way, out['flats'], hollow))
    return out


def _screw(rows, first, last, wide, ends, faces, at, way, flats, hollow):
    """What only a screw has. The tip is the end where it is thin; without a head, the end that is not hollow."""
    long = last - first
    widest = [max((r[1] for r in rows if abs(r[0] - end) <= 0.45 * long), default=0.0) for end in (first, last)]
    if abs(widest[0] - widest[1]) > 0.08 * wide:
        tip_first = widest[0] < widest[1]
    else:
        tip_first = ends[0] <= ends[1]
    up = [((r[0] - first) if tip_first else (last - r[0]), r[1]) for r in rows]       # (height over the tip, radius)
    thin = min(widest) if abs(widest[0] - widest[1]) > 0.08 * wide else wide
    under = min((h for h, r in up if r > 1.25 * thin), default=long)
    full = min((h for h, r in up if r >= 0.97 * wide), default=long)
    cones = {}                      # one cone can come as two half faces; chamfers are other cones and small ones
    for kind, area, spot, w, half in faces:
        if kind == 'Cone' and 0.61 < half < 0.96 and abs(_dot(w, way)) > 0.999:
            key = round(_dot(_less(spot, at), way) / (0.02 * wide)), round(half, 2)
            cones[key] = cones.get(key, 0.0) + area
    sunk = wide > 1.25 * thin and max(cones.values(), default=0.0) > 0.5 * math.pi * (wide * wide - thin * thin) / 0.707
    seat = under - 0.3 * thin if not sunk else 0.0
    tip_r = max((r for h, r in up if h <= 0.004 * long + 1e-4), default=0.0)
    tip_h = min((h for h, r in up if r >= 0.95 * thin), default=0.0)
    inner = [f for f in flats if f[0] < 2.2 * thin and f[2] == 6]
    head_hollow = (ends[1] if tip_first else ends[0]) > 0
    lobes = sum(1 for kind, _a, p, w, _h in faces if kind == 'Cylinder' and abs(_dot(w, way)) > 0.999 and 0.1 * thin < _on_line(p, at, way) < 1.6 * thin)
    if not head_hollow:
        drive = 'none'
    elif inner:
        drive = 'hex'
    elif lobes >= 6:
        drive = 'torx'
    elif len([f for f in flats if f[1] == 2]) == 1 and not any(f[1] > 2 for f in flats if f[0] < 2.2 * thin):
        drive = 'slot'
    else:
        drive = 'other'
    if tip_r < 0.35 * thin:
        bulge = any(0.2 * tip_h < h < 0.8 * tip_h and r > 1.12 * (tip_r + (thin - tip_r) * h / tip_h) for h, r in up)
        tip = 'oval' if bulge else 'cone'
    elif tip_h > 1.3 * (thin - tip_r) + 0.05 * thin:
        tip = 'dog'
    else:
        near = first + 0.06 * thin if tip_first else last - 0.06 * thin
        tip = 'cup' if hollow(near) else 'flat'
    return {'d': 2.0 * thin, 'under': under, 'head': long - full, 'sunk': sunk, 'socket': inner[0][0] if inner else None,
            'step': any(1.06 * thin < r and h < seat for h, r in up), 'drive': drive, 'tip': tip}
