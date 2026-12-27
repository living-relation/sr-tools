"""The slots of a part, read from the solid: how deep each one goes (handbuilt-cad DRAWING-RULES 53, its `feat.slots`; ADR-359).

A slot is two half-round ends of one radius that face each other across a gap. Ends that face the wrong way (a rib between two notches)
and arcs under a half circle are none. Its radius and its two centers are read from the lines of a view (`sheet2d.partdims._slots`);
only its depth needs the solid."""
import math


def blind_slots(solid, faces):
    """[{'axis', 'd', 'r', 'ends': (base, base), 'up', 'depth', 'floor'}] of the slots with a floor. up: it is open toward +d. floor: where
    along d. A narrow slot in the floor of a wide one is as deep as from the face the wide one is cut from. faces: `holes._round_faces`."""
    ends = {}
    for f in faces:                     # a half circle can be cut into several faces
        if f['kind'] == 'cyl' and f['concave']:
            key = (f['axis'], round(f['r'], 3)) + tuple(round(c, 2) for c in f['base']) + (round(f['t0'], 1), round(f['t1'], 1))
            ends.setdefault(key, dict(f, span=0.0))['span'] += f['span']
    half = [f for f in ends.values() if abs(f['span'] - math.pi) < 0.05]
    if len(half) < 2:
        return []
    from .inside import Inside
    inside, found, used = Inside(solid, 1e-6), [], set()
    for i, a in enumerate(half):
        best = None
        for j, b in enumerate(half[i + 1:], i + 1):
            lo, hi, L = max(a['t0'], b['t0']), min(a['t1'], b['t1']), math.dist(a['base'], b['base'])
            if i in used or j in used or a['axis'] != b['axis'] or abs(a['r'] - b['r']) > 1e-3 or hi - lo < 0.05 or L < 0.05 or best and L >= best[0]:
                continue
            d, r, m = a['d'], a['r'], (lo + hi) / 2
            along = [(q - p) / L for p, q in zip(a['base'], b['base'])]
            across = [d[1] * along[2] - d[2] * along[1], d[2] * along[0] - d[0] * along[2], d[0] * along[1] - d[1] * along[0]]
            mid = [(p + q) / 2 for p, q in zip(a['base'], b['base'])]
            spots = lambda k: [[c + s * k * v for c, v in zip(at, way)] for at, way, s in (
                (mid, across, 1), (mid, across, -1), (a['base'], along, -1), (b['base'], along, 1))]
            at = lambda p, t: tuple(c + t * v for c, v in zip(p, d))
            air = [mid] + spots(.95 * r)
            if any(inside(at(p, m)) for p in air) or not all(inside(at(p, m)) for p in spots(r + .05)):
                continue
            shut = [sum(bool(inside(at(p, t))) for p in air) > 2 for t in (lo - .05, hi + .05)]
            best = (L, j, {'axis': a['axis'], 'd': d, 'r': r, 'ends': (a['base'], b['base']), 'mid': mid, 't0': lo, 't1': hi, 'shut': shut})
        if best:
            used |= {i, best[1]}
            found.append(best[2])
    out = []
    for s in found:
        if s['shut'][0] == s['shut'][1]:            # through, or closed at both ends: no depth to give
            continue
        up, lo, hi = s['shut'][0], s['t0'], s['t1']
        for q in sorted((q for q in found if q['axis'] == s['axis'] and q['r'] > s['r'] and math.dist(q['mid'], s['mid']) < .05), key=lambda q: q['t0'] if up else -q['t1']):
            if up and abs(q['t0'] - hi) < .05:
                hi = q['t1']
            elif not up and abs(q['t1'] - lo) < .05:
                lo = q['t0']
        out.append({'axis': s['axis'], 'd': s['d'], 'r': s['r'], 'ends': s['ends'], 'up': up, 'depth': hi - lo, 'floor': s['t0'] if up else s['t1']})
    return out
