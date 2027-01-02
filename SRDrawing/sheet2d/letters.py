"""Letters cut into a part or raised on it get no sizes (ADR-341) and one note that says the text (ADR-355). Fusion says which faces a text made: the read of the design
(`fusion_read.letter_boxes`) gives the box of each one, model mm, kept in the drawing's properties under KEY. The outline of a
letter is then no edge, corner, hole or step to size, in any view. Nothing is told from its shape: a part whose model has no text has
no boxes, and a shape that only looks like a letter keeps its sizes. The text itself, its depth, the way it faces, its font and size and the
line it stands on are kept under NOTES (ADR-355); the note and the line go on the view that looks straight at it."""
import math

KEY, NOTES = 'letters', 'texts'
TOL = 0.05      # mm


def boxes(props):
    return (props or {}).get(KEY) or []


def inside(box, others, tol=TOL):
    """True when `box` ([low corner + high corner], any number of axes) lies in one of the others."""
    n = len(box) // 2
    return any(all(o[k] - tol <= box[k] and box[n + k] <= o[n + k] + tol for k in range(n)) for o in others)


def without(features, props):
    """The model's holes without the round ones a letter made, such as the ring of an O: their bore is that letter's own face. A hole
    drilled inside a letter does not fill the letter's box and stays."""
    text = boxes(props)
    holes, bores = (features or {}).get('holes') or [], (features or {}).get('bores') or []
    if not text or len(holes) != len(bores):
        return features

    def lettered(rec, bore):
        d, r = rec['dir'], rec['dia'] / 2.0
        reach = [r * max(0.0, 1.0 - c * c) ** 0.5 for c in d]
        box = [min(p[k] for p in bore) - reach[k] for k in range(3)] + [max(p[k] for p in bore) + reach[k] for k in range(3)]
        return any(all(abs(a - b) <= TOL for a, b in zip(box, o)) for o in text)
    keep = [not lettered(h, b) for h, b in zip(holes, bores)]
    if all(keep):
        return features
    return dict(features, holes=[h for h, k in zip(holes, keep) if k], bores=[b for b, k in zip(bores, keep) if k])


def in_view(props, basis):
    """[[u0, v0, u1, v1]]: the letters' boxes in a view's plane; one that lies in another is left out."""
    out = []
    for o in boxes(props):
        lo, hi = [], []
        for axis in basis[1:]:
            ends = [sorted((o[k] * axis[k], o[3 + k] * axis[k])) for k in range(3)]
            lo.append(round(sum(e[0] for e in ends), 5))
            hi.append(round(sum(e[1] for e in ends), 5))
        if not inside(lo + hi, out, 0.0):
            out = [b for b in out if not inside(b, [lo + hi], 0.0)] + [lo + hi]
    return out


def shape_lines(lines, text):
    """A view's lines without those of a letter: a line, arc or circle that lies whole in the box of a letter's face."""
    return [ln for ln in lines if not inside(_line_box(ln), text)] if text else lines


def facing(props, basis):
    """[{'text', 'depth', 'raised', 'box' [u0, v0, u1, v1]}]: the texts that face a view's reader and whose depth the model gives."""
    out = []
    for t in (props or {}).get(NOTES) or []:
        if t.get('text') and t.get('depth') and sum(a * b for a, b in zip(t['toward'], basis[0])) > 1.0 - 1e-6:
            ends = [sorted(sum(t['box'][3 * e + k] * axis[k] for k in range(3)) for e in (0, 1)) for axis in basis[1:]]
            row = {'text': t['text'], 'depth': t['depth'], 'raised': t['raised'], 'box': [round(ends[k][e], 5) for e in (0, 1) for k in (0, 1)]}
            row.update({k: t[k] for k in ('font', 'size') if t.get(k)})
            if t.get('line'):
                row['line'] = [[round(sum(a * b for a, b in zip(p, axis)), 5) for axis in basis[1:]] for p in t['line']]
            out.append(row)
    return out


BELOW = set('gjpqyQJ,;_()[]{}@$|/\\')      # letters that may hang under the line the others stand on
ABOVE = set('-\'"*^~\u00b0+=\u00b7\u2022')     # and marks that stand above it


def foot(curves, text, turn=(1.0, 0.0)):
    """The two ends of the line a text stands on, in its sketch: from the left side of its first letter to the right side of its last, on the
    feet of the letters (handbuilt-cad `lettering.line`). curves: [[(x, y)]], points along each outline. turn: the way the text reads.
    A text of several rows gets its line under the lowest one. None without outlines."""
    (cx, cy), got = turn, []
    for pts in curves:
        a, b = [x * cx + y * cy for x, y in pts], [y * cx - x * cy for x, y in pts]
        got.append([min(a), min(b), max(a), max(b)])
    if not got:
        return None
    rows = []                           # outlines that share a height stand in one row of text
    for g in sorted(got, key=lambda g: g[1]):
        if rows and g[1] < rows[-1][0][1]:
            rows[-1][0][1] = max(rows[-1][0][1], g[3])
            rows[-1][1].append(g)
        else:
            rows.append([[g[1], g[3]], [g]])
    said = [t for t in str(text or '').split('\n') if t.strip()] or ['']
    own = sorted(rows[0][1]) if len(said) > 1 and len(rows) >= len(said) else sorted(got)
    said, each = [c for c in said[-1] if not c.isspace()], []
    for g in own:                       # the pieces of one letter: the bowl of an O, the dot of an i
        t = each[-1] if each else None
        if t and min(t[2], g[2]) - g[0] > .5 * min(t[2] - t[0], g[2] - g[0]):
            t[:] = [t[0], min(t[1], g[1]), max(t[2], g[2]), max(t[3], g[3])]
        else:
            each.append(list(g))
    stand = [i for i, c in enumerate(said) if c not in BELOW | ABOVE] if len(said) == len(each) else []
    lows = [each[i][1] for i in stand] or [t[1] for t in each]
    tol = .03 * (max(t[3] for t in each) - min(t[1] for t in each))      # an O or S reaches a little under the line
    y = max(lows, key=lambda y: (sum(abs(v - y) < 1e-4 for v in lows), sum(abs(v - y) < tol for v in lows), y))
    return [(x * cx - y * cy, x * cy + y * cx) for x in (min(t[0] for t in each), max(t[2] for t in each))]


def points(lines, box):
    """Where a view draws the letters in a box: the ends of its solid lines there. None drawn, none given."""
    out = []
    for ln in lines:
        if (ln.get('style') or 'vis') == 'vis' and inside(_line_box(ln), [box]):
            if ln.get('kind') == 'ellipse':
                continue
            if ln.get('kind') in ('arc', 'circle') and ln.get('c'):
                turns = (ln['a0'], ln['a1']) if ln['kind'] == 'arc' else (0.0, math.pi / 2)
                out += [(ln['c'][0] + ln['r'] * math.cos(t), ln['c'][1] + ln['r'] * math.sin(t)) for t in turns]
            else:
                out += [tuple(p[:2]) for p in ln.get('pts') or [ln['a'], ln['b']]]
    return out


def _line_box(ln):
    if ln.get('kind') == 'ellipse':         # a hole in an angled face; a piece of one counts as all of it
        cs, sn = math.cos(ln.get('rot') or 0.0), math.sin(ln.get('rot') or 0.0)
        w, h = math.hypot(ln['rx'] * cs, ln['ry'] * sn), math.hypot(ln['rx'] * sn, ln['ry'] * cs)
        return [ln['c'][0] - w, ln['c'][1] - h, ln['c'][0] + w, ln['c'][1] + h]
    if ln.get('kind') in ('arc', 'circle') and ln.get('c'):
        (x, y), r = ln['c'], ln['r']
        if ln['kind'] == 'circle':
            return [x - r, y - r, x + r, y + r]
        a0, a1 = sorted((ln['a0'], ln['a1']))
        turns = [a0, a1] + [q * math.pi / 2 for q in range(int(a0 // (math.pi / 2)), int(a1 // (math.pi / 2)) + 1) if a0 < q * math.pi / 2 < a1]
        pts = [(x + r * math.cos(t), y + r * math.sin(t)) for t in turns]
    else:
        pts = ln.get('pts') or [ln['a'], ln['b']]
    return [min(p[0] for p in pts), min(p[1] for p in pts), max(p[0] for p in pts), max(p[1] for p in pts)]
