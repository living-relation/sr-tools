"""How a drawing sizes its slots (handbuilt-cad DRAWING-RULES 53a, ADR-359). One way for the whole drawing, picked by the engineer and never
by how the part is made; the flat pattern and the Dimensions sheets read alike.

    radius            the default: the end radius and a place for each of the two radius centers; nothing is kept in the drawing for it
    center_to_center  SLOT 10 X 26 CENTER TO CENTER THRU
    overall           SLOT 10 X 36 OVERALL THRU
    separate          the width and the distance between the radius centers as two dimensions on the slot; one that leans keeps the callout

The last three place a slot by its middle. Their center marks: `all` (both radius centers and the middle), `ends` or `center`."""
import math

from . import ownsize
from .features import DEPTH
from .units import degrees_text

STYLES = (('radius', 'End radius'), ('center_to_center', 'Center to center'), ('overall', 'Overall length'), ('separate', 'Two dimensions'))
MARKS = (('all', 'All three'), ('ends', 'Radius centers'), ('center', 'Middle'))
LEVEL = 0.005           # degrees: a slot this close to level or upright does not lean


def style(props):
    return (props or {}).get('slot_style') or STYLES[0][0]


def marks(props):
    return (props or {}).get('slot_marks') or MARKS[0][0]


def by_middle(props):
    return style(props) != STYLES[0][0]


def put(props, key, value):
    """Keep one of the two answers; the default is kept by keeping nothing, so a drawing nobody touched stays as it is."""
    ways = [k for k, _name in {'slot_style': STYLES, 'slot_marks': MARKS}[key]]
    if value not in ways:
        raise ValueError('%s: use one of %s' % (key, ', '.join(ways)))
    props.pop(key, None)
    if value != ways[0]:
        props[key] = value


def lean(ends):
    """Degrees a slot leans from level, 0 to 90; None when it is level or upright."""
    a = abs(math.degrees(math.atan2(ends[1][1] - ends[0][1], ends[1][0] - ends[0][0]))) % 180
    a = min(a, 180 - a)
    return None if min(a, 90 - a) < LEVEL else a


def middle(ends):
    return ((ends[0][0] + ends[1][0]) / 2, (ends[0][1] + ends[1][1]) / 2)


def marked(ends, r, props):
    """[(point, radius)] of a slot's center marks when it is placed by its middle; smaller on a short slot, so they never touch."""
    from .canvas import CMARK_FRAC
    a, b = ends
    r = min(r, 0.2 * math.dist(a, b) / CMARK_FRAC)
    return [(p, r) for p in {'all': (a, middle(ends), b), 'ends': (a, b), 'center': (middle(ends),)}[marks(props)]]


def of_blank(blank, props):
    """A blank (`sheetmetal`) with its slots placed by their middle, sized by a callout or two dimensions and no end radius."""
    def cut(q):
        if q['kind'] != 'slot':
            return q
        c = middle(q['ends'])
        return dict(q, at=[c], anchors=([c + (True,)], [c[::-1] + (True,)]), radii=[], centers=marked(q['ends'], q['w'] / 2, props))
    return dict(blank, cuts=[cut(q) for q in blank['cuts']])


def in_pair(ends, props):
    """True when a slot gets two dimensions, not a callout, which alone can give the angle of one that leans."""
    return style(props) == 'separate' and lean(ends) is None


def size_of(ends, r, deep=0.0):
    """The numbers that tell a slot's size from the others."""
    return (2 * r, math.dist(*ends), lean(ends) or 0.0, deep)


def _end(own, deep, units, props):
    from .partdims import _deep
    return '%s %s' % (DEPTH, ownsize.sized(own, 'depth', deep, units, props, decimals=_deep(units), kind='depth')) if deep else 'THRU'


def _depth_part(deep):
    return (('depth', 'Depth', False),) if deep else ()


def callout(el, ends, r, deep, units, props, along=None, count=''):
    """(text, (kind, numbers, parts)) of a slot's one callout. along: the units of its length, on a flat pattern across a bend."""
    from .annotate import with_own_text
    whole = style(props) == 'overall'
    p, part = size_of(ends, r, deep), 'overall' if whole else 'centers'
    own = ownsize.find(el, 'slot', p)
    lines = ['%sSLOT %s X %s %s %s' % (count, ownsize.sized(own, 'size', 2 * r, units, props), ownsize.sized(
        own, part, p[1] + 2 * r * whole, along or units, props), 'OVERALL' if whole else 'CENTER TO CENTER', _end(own, deep, units, props))]
    if p[2]:
        lines.append('%s\u00b0 TO HORIZONTAL' % degrees_text(p[2]))
    return '\n'.join(with_own_text(own, lines)), ('slot', p, (
        ('size', 'Width', False), (part, 'Overall length' if whole else 'Between radius centers', False)) + _depth_part(deep))


def pair(el, ends, r, deep, units, props, along=None):
    """[(text, (kind, numbers, parts))] of the two dimensions: the width with THRU or the depth, then the distance between the centers."""
    p, out = size_of(ends, r, deep), []
    for kind, name, more in (('slot_width', 'Width', True), ('slot_run', 'Between radius centers', False)):
        own = ownsize.find(el, kind, p)
        text = ownsize.sized(own, 'size', p[0] if more else p[1], units if more else along or units, props)
        out.append((ownsize.worded(own, text + (' ' + _end(own, deep, units, props) if more else '')),
                    (kind, p, (('size', name, False),) + (_depth_part(deep) if more else ()))))
    return out


def lay(jobs, taken, light, bounds, inside):
    """Where the two dimensions of each slot stand (handbuilt-cad `dwg.slot_dims`). jobs: [(its two radius centers and its radius on paper, `pair`)]. The
    distance goes beside the slot and the width across it, past an end, each where its value meets nothing in taken, crosses the fewest
    of light and stays inside the view when it can. Returns [(dimension, text, key, text box)]; a box laid joins taken."""
    from .autodims import _hits, _seg_hits
    from .canvas import dimension_layout, dimension_text_box
    out = []

    def cost(el, text):
        box, a = dimension_text_box(el, text, 1.6), dimension_layout(el, text)
        runs = [(a['a'], a['b'])] + a['ext']
        off = box[0] < bounds[0] or box[1] < bounds[1] or box[2] > bounds[2] or box[3] > bounds[3]
        out_of = not (inside[0] <= box[0] and inside[1] <= box[1] and box[2] <= inside[2] and box[3] <= inside[3])
        return 200 * off + 20 * sum(_hits(box, t) for t in taken) + 8 * sum(_hits(box, t) for t in light) + sum(
            3 * any(_seg_hits(p, q, t) for p, q in runs) for t in taken) + sum(_seg_hits(*runs[0], t) for t in light) + 4 * out_of
    for (a, b, r), (width, run) in jobs:
        d = [(q - p) / math.dist(a, b) for p, q in zip(a, b)]
        n = (-d[1], d[0])
        to = lambda p, w, k: (p[0] + w[0] * k, p[1] + w[1] * k)
        plans = [(run, [(a, b, s * (r + k)) for k in (7, 11, 15) for s in (1, -1)]),
                 (width, [(to(p, n, r), to(p, n, -r), s * (r + k)) for k in (6, 10, 16) for p, s in ((b, 1), (a, -1))])]
        for (text, key), tries in plans:
            els = [{'x1': p[0], 'y1': p[1], 'x2': q[0], 'y2': q[1], 'offset': off, 'orient': 'aligned'} for p, q, off in tries]
            el = min(els, key=lambda e: cost(e, text))
            box, line = dimension_text_box(el, text), dimension_layout(el, text)
            out.append((el, text, key, box))
            p, q = line['a'], line['b']
            taken = taken + [box, (min(p[0], q[0]) - 0.5, min(p[1], q[1]) - 0.5, max(p[0], q[0]) + 0.5, max(p[1], q[1]) + 0.5)]
    return out


def boxes(laid):
    """The rectangles the dimensions of `lay` fill, for what is placed after them."""
    from .canvas import dimension_layout
    out = [box for _el, _t, _k, box in laid]
    for el, text, _k, _b in laid:
        a = dimension_layout(el, text)
        out += [(min(p[0], q[0]) - 0.5, min(p[1], q[1]) - 0.5, max(p[0], q[0]) + 0.5, max(p[1], q[1]) + 0.5) for p, q in [(a['a'], a['b'])] + a['ext']]
    return out


def draw(sh, el, laid):
    from .canvas import draw_dimension
    for dim, text, (k, p, numbers), box in laid:
        ownsize.hit(sh, el, k, p, text, box, numbers)
        draw_dimension(sh, dim, text)


def summary(doc):
    """What the Sheet tab shows, None for a drawing that sizes no part."""
    from .partdims import dims_sheets
    if not dims_sheets(doc) and not any(s.get('id') == 'flat' for s in doc.sheets):
        return None
    return {'style': style(doc.properties), 'marks': marks(doc.properties), 'styles': STYLES, 'ways': MARKS}


def view_marks(doc, el):
    """[(ends, [(point, radius)])] of the slots a view shows, when the drawing places them by their middle."""
    if not by_middle(doc.properties):
        return []
    from .partdims import _all_parts
    return [(s['ends'], marked(s['ends'], s['r'], doc.properties)) for _e, view, _p, what in _all_parts(doc)
            if view.get('geom') and view.get('geom') == el.get('geom') for s in what['slots']]
