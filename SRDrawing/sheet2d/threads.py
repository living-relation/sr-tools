"""Real threads in detail and section views (ADR-114, Daniel T8a).

A view's thread symbol lines carry 'thread' (the thread's index) and the view keeps, for each thread seen from the
side, its 2D facts ('threads': axis ends p0 and p1, unit normal n, minor and major radius r0 and r1, pitch,
internal, ends). With "Show real threads" on, a detail view swaps the visible symbol lines of each such thread
for a SOLIDWORKS-like realistic thread built from those facts: the 60 degree V profile on both sides, and crest
and root lines across at pitch spacing, slanted half a pitch like the helix seen from the side. Drawn only where
the symbol was visible, so the detail's own clip keeps it inside the view's region. Hidden (dashed) symbol lines
stay as they are. Pure 2D: no model read, so it adds no noticeable time to a redraw.

Pure Python. No Fusion import.
"""
import math

GAP_MM = 1.0        # the thin line and the thick one stand at least this far apart on paper: twice the thick line (ISO 6410-1, 3.2.2)
SMALL_MM = 1.6      # a crest circle with a smaller radius on paper has no room for a second line
SAME = 0.08         # a chamfer's edge this close to the thread's own circle is left out of an end view

FLANK_DEG = 30.0  # half of the ISO / unified 60 degree thread angle

# ISO 261 coarse pitch by nominal diameter (mm): used only when a view has no measured pitch.
ISO_COARSE = ((1.6, 0.35), (2, 0.4), (2.5, 0.45), (3, 0.5), (4, 0.7), (5, 0.8), (6, 1.0), (8, 1.25),
              (10, 1.5), (12, 1.75), (14, 2.0), (16, 2.0), (20, 2.5), (24, 3.0), (30, 3.5), (36, 4.0))


def coarse_pitch(major_d):
    """ISO coarse pitch for the nearest listed diameter."""
    return min(ISO_COARSE, key=lambda row: abs(row[0] - major_d))[1]


def _project(p, origin, d):
    return (p[0] - origin[0]) * d[0] + (p[1] - origin[1]) * d[1]


def _line_pts(line):
    return line.get('pts') or []


def visible_span(info, lines):
    """(t0, t1) along the axis where this thread's symbol is visible, or None. t is model units from p0."""
    p0, p1 = info['p0'], info['p1']
    length = math.hypot(p1[0] - p0[0], p1[1] - p0[1])
    if length < 1e-9:
        return None
    d = ((p1[0] - p0[0]) / length, (p1[1] - p0[1]) / length)
    ts = [_project(p, p0, d) for line in lines
          if line.get('thread') == info['thread'] and line.get('style') != 'hid'
          and line.get('thread_part') in ('major', 'minor') for p in _line_pts(line)]
    if not ts:
        return None
    return max(0.0, min(ts)), min(length, max(ts))


def real_thread_lines(info, span):
    """Realistic thread lines of one side-view thread over span (t0, t1)."""
    p0 = info['p0']
    p1 = info['p1']
    length = math.hypot(p1[0] - p0[0], p1[1] - p0[1])
    d = ((p1[0] - p0[0]) / length, (p1[1] - p0[1]) / length)
    n = info['n']
    r0, r1 = float(info['r0']), float(info['r1'])
    pitch = info.get('pitch') or coarse_pitch(2.0 * r1)
    depth = r1 - r0
    flank = min(depth * math.tan(math.radians(FLANK_DEG)), 0.5 * pitch)
    flat = max(0.0, 0.5 * pitch - flank)  # crest and root flats share what the flanks leave
    t0, t1 = span
    crest_r, root_r = (r0, r1) if info.get('internal') else (r1, r0)

    def at(t, s):
        return (p0[0] + d[0] * t + n[0] * s, p0[1] + d[1] * t + n[1] * s)

    out = []
    # One side's profile, then the other's shifted half a pitch: the helix rises half a pitch across the diameter.
    for side, shift in ((1.0, 0.0), (-1.0, 0.5 * pitch)):
        ts, rs = [], []
        k = math.floor((t0 - shift) / pitch) - 1
        while True:
            base = shift + k * pitch
            if base > t1:
                break
            for dt, r in ((0.0, crest_r), (0.5 * flat, crest_r), (0.5 * flat + flank, root_r),
                          (1.5 * flat + flank, root_r), (1.5 * flat + 2 * flank, crest_r), (pitch, crest_r)):
                ts.append(base + dt)
                rs.append(r)
            k += 1
        pts = []
        for i, (t, r) in enumerate(zip(ts, rs)):
            if t0 <= t <= t1:
                pts.append(at(t, side * r))
            elif i and ts[i - 1] < t0 < t:  # cut the profile at the span's ends
                f = (t0 - ts[i - 1]) / (t - ts[i - 1])
                pts.append(at(t0, side * (rs[i - 1] + f * (r - rs[i - 1]))))
            elif i and ts[i - 1] < t1 < t:
                f = (t1 - ts[i - 1]) / (t - ts[i - 1])
                pts.append(at(t1, side * (rs[i - 1] + f * (r - rs[i - 1]))))
        if len(pts) >= 2:
            out.append({'kind': 'poly', 'style': 'vis', 'pts': pts, 'thread': info['thread'],
                        'thread_part': 'real'})
    # Crest lines (thick) and root lines (thin) across, from one side's crest to the other's half a pitch on.
    k = math.floor(t0 / pitch) - 1
    while k * pitch <= t1:
        for off, r, style in ((0.25 * flat, crest_r, 'vis'), (0.5 * pitch + 0.25 * flat, root_r, 'thr')):
            a_t = k * pitch + off
            b_t = a_t + 0.5 * pitch
            if t0 <= a_t and b_t <= t1:
                out.append({'kind': 'poly', 'style': style, 'pts': [at(a_t, r), at(b_t, -r)],
                            'thread': info['thread'], 'thread_part': 'real'})
        k += 1
    # The thread-end lines stay: a realistic thread still stops at them.
    return out


def thin_radius(crest, root, scale):
    """Where the thin line of a thread is drawn, model units: at its root, or further from the crest when the two lines would run
    together on paper. None: too small for two lines, so it gets no symbol (handbuilt-cad DRAWING-RULES 16b, ADR-351)."""
    if crest * scale < SMALL_MM:
        return None
    if abs(root - crest) * scale >= GAP_MM:
        return root
    gap = GAP_MM / scale
    return crest + gap if root > crest else max(crest - gap, 0.4 * crest)


def on_paper(lines, infos, scale):
    """A view's lines with its thread symbols as they print at this scale: the thin lines clear of the thick ones, and in an end
    view no chamfer edge on the thread's circle."""
    if not any(line.get('thread_part') for line in lines):
        return lines
    sides = {info['thread']: info for info in infos or ()}
    out, ends = [], []
    for line in lines:
        part, info = line.get('thread_part'), sides.get(line.get('thread'))
        if line.get('end') and part == 'arc':
            cx, cy, crest, root = line['end']
            ends.append((cx, cy, crest, root))
            r = thin_radius(crest, root, scale)
            if r is not None:
                out.append(line if r == root else
                           dict(line, pts=[(cx + (p[0] - cx) * r / root, cy + (p[1] - cy) * r / root) for p in line['pts']]))
            continue
        if info and part in ('major', 'minor', 'end') and line['kind'] == 'poly':
            crest, root = (info['r0'], info['r1']) if info['internal'] else (info['r1'], info['r0'])
            r, (nx, ny), (px, py) = thin_radius(crest, root, scale), info['n'], info['p0']
            if part == ('major' if info['internal'] else 'minor'):
                if r is None:
                    continue
                if r != root:
                    off = (line['pts'][0][0] - px) * nx + (line['pts'][0][1] - py) * ny
                    move = (r - root) * (1.0 if off > 0 else -1.0)
                    line = dict(line, pts=[(p[0] + move * nx, p[1] + move * ny) for p in line['pts']])
            elif part == 'end' and info['internal']:
                if r is None:
                    continue
                if r != root:       # the thick end line reaches the thin lines
                    offs = [(p[0] - px) * nx + (p[1] - py) * ny for p in line['pts']]
                    line = dict(line, pts=[(p[0] + off * (r / root - 1.0) * nx, p[1] + off * (r / root - 1.0) * ny)
                                           for p, off in zip(line['pts'], offs)])
        out.append(line)
    return without_chamfers(out, ends)


def shown(doc, el):
    """Whether a view shows its threads. An assembly drawing shows none until the engineer turns them on for the view, as in
    SOLIDWORKS (handbuilt-cad DRAWING-RULES 16e, ADR-379); a part and a weldment always do."""
    from .model import is_assembly
    return not is_assembly(doc) or bool(el.get('real_threads')) or turned_on(doc, el)


def turned_on(doc, el):
    """The view's own choice; a view that follows another shows what that one shows (ADR-209), and so does a detail nobody chose for."""
    from . import family
    from .model import find_element
    seen = set()
    while el is not None and el.get('id') not in seen:
        seen.add(el.get('id'))
        up = family.driver(doc, el)
        if up is None and el.get('kind') == 'detail' and el.get('cosmetic_threads') is None:
            up = find_element(doc, el.get('parent'))[1]
        if up is None:
            return bool(el.get('cosmetic_threads'))
        el = up
    return False


def for_view(doc, el, geom):
    """The view's geometry as this drawing shows it: with its thread lines, or the plain outline without them."""
    if not geom or shown(doc, el):
        return geom
    kept = geom.get('_plain')
    if not kept or kept[0] is not geom.get('lines'):
        lines = geom.get('lines') or []
        plain = [line for line in lines if not line.get('mark')]
        out = geom if len(plain) == len(lines) else dict({k: v for k, v in geom.items() if not k.startswith('_')}, lines=plain)
        kept = geom['_plain'] = (geom.get('lines'), None if out is geom else out)
    return kept[1] or geom


def without_chamfers(lines, ends):
    """The lines of an end view without the round edges a chamfer leaves on a thread's own circle; its thin arc is there instead.
    ends: [(center u, center v, crest radius, root radius)]."""
    def gone(line):
        if line.get('style') != 'vis' or line.get('kind') not in ('circle', 'arc') or line.get('thread_part'):
            return False
        return any(math.dist(line['c'], (cx, cy)) < SAME * root and abs(line['r'] - root) < SAME * root
                   and (line['r'] - crest) * (root - crest) > 0 for cx, cy, crest, root in ends)
    return [line for line in lines if not gone(line)] if ends else lines


def with_real_threads(lines, threads):
    """The view's lines with each side-view thread drawn real where its symbol was visible."""
    if not threads:
        return list(lines)
    swap = {}
    for info in threads:
        span = visible_span(info, lines)
        if span and span[1] - span[0] > 1e-6:
            swap[info['thread']] = span
    if not swap:
        return list(lines)
    out = [line for line in lines
           if not (line.get('thread') in swap and line.get('style') != 'hid'
                   and line.get('thread_part') in ('major', 'minor'))]
    for info in threads:
        if info['thread'] in swap:
            out.extend(real_thread_lines(info, swap[info['thread']]))
    return out
