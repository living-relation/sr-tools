"""The build direction of a 3D print (handbuilt-cad DRAWING-RULES 58c, ADR-385). A print holds its size within a layer better than
from layer to layer, so its tolerance block has a column for width and length (XY) and one for height (Z), and sheet 1 an arrow
marked Z; MJF holds the same in every direction and has neither (ADR-395). The engineer gives the direction, a model axis; nobody else picks it. With none the block has one column, the height
values, because any size could lie along the build.

Property: `build_direction`, '+X' to '-Z'. Element on sheet 1: {'id', 'type': 'build_mark', 'view', 'dx', 'dy', 'x', 'y'}: x, y is the
lower left corner of its room, dx, dy the same from the lower left corner of its view, which it follows.
Plain Python: no Fusion and no OCP."""

AXES = ('+X', '-X', '+Y', '-Y', '+Z', '-Z')
LONG, WIDE, UPRIGHT = 34.0, 13.0, 24.0         # its room along the arrow and across it, lying and upright (the words beside it), sheet mm
GAPS = (8, 14, 22, 32, 44, 58, 74, 92)          # how far from the view it may stand
ALONG = (0.5, 0.2, 0.8, 0.0, 1.0)
FIRST = ('front', 'right', 'top', 'left', 'back', 'bottom')
ROOM = 'No room on sheet 1 for the build direction arrow beside a view that sees it from the side: move the views apart or make them smaller'


def columns(props):
    """True when the block has the two columns: a print, its direction given, and no block of the engineer's own."""
    return bool(props.get('build_direction') and _print(props) and not props.get('tol')
                and (props.get('tol_tiers_xy') or not props.get('tol_tiers')))


def _print(props):
    """True when a block in force has values of its own for the height."""
    from .annotate import in_force
    return any(b.get('in_height') for b in in_force(props))


def _asked(doc):
    from .model import props_with_process
    return _print(props_with_process(doc))


def _shown(doc):
    from .model import props_with_process
    return columns(props_with_process(doc))


def on_paper(doc, sheet, view):
    """(right, up) of the direction on a view that sees it straight from the side, one of them 0 and the other 1 or -1; else None."""
    from .anchors import view_place
    from .project import basis_of
    place = view_place(doc, sheet, view)
    if place is None:
        return None
    try:
        _toward, right, up = basis_of(place['geom'].get('name'))
    except ValueError:
        return None
    said = doc.properties['build_direction']
    axis, way = 'XYZ'.index(said[1]), -1 if said[0] == '-' else 1
    u, v = right[axis] * way, up[axis] * way
    return (round(u), round(v)) if max(abs(u), abs(v)) > 1 - 1e-6 else None


def _views(doc, sheet):
    """[(view, direction on it)] that can carry the arrow, the front view first."""
    rows = [(el, on_paper(doc, sheet, el)) for el in sheet.get('elements') or [] if el.get('type') == 'view' and el.get('kind', 'standard') == 'standard']
    return sorted((r for r in rows if r[1]), key=lambda r: (FIRST + (_name(r[0]),)).index(_name(r[0])))


def _name(el):
    from .viewsheet import view_geometry
    return (view_geometry(el.get('geom')) or {}).get('name')


def size(d):
    return (UPRIGHT, LONG) if d[1] else (LONG, WIDE)


def _spot(grid, el, d):
    """The nearest place beside a view where the arrow and its words touch nothing."""
    w, h = size(d)
    x0, y0 = float(el['x']), float(el['y'])
    x1, y1 = x0 + float(el['w']), y0 + float(el['h'])
    for gap in GAPS:
        for t in ALONG:
            x, y = x0 + (x1 - x0 - w) * t, y0 + (y1 - y0 - h) * t
            for a, b in ((x0 - gap - w, y), (x1 + gap, y), (x, y1 + gap), (x, y0 - gap - h)):
                if grid.free((a - 0.7, b - 0.7, a + w + 0.7, b + h + 0.7)):
                    return round(a, 3), round(b, 3)
    return None


def mark_of(doc):
    """(sheet, element, view, direction on it) of the arrow, or None. A view that is gone or was turned carries none."""
    for sheet in doc.sheets[:1]:
        for el in sheet.get('elements') or []:
            if el.get('type') == 'build_mark' and _shown(doc):
                view = next((v for v in sheet['elements'] if v.get('id') == el.get('view')), None)
                d = on_paper(doc, sheet, view) if view else None
                return (sheet, el, view, d) if d else None
    return None


def follow(doc):
    """After every change: the arrow goes with its view, is placed when there is none, and goes when the block has one column."""
    have = [(s, el) for s in doc.sheets for el in s.get('elements') or [] if el.get('type') == 'build_mark']
    if not have and not doc.properties.get('build_direction'):
        return
    now = mark_of(doc)
    if now:
        _sheet, el, view, _d = now
        el['x'], el['y'] = round(float(view['x']) + el['dx'], 4), round(float(view['y']) + el['dy'], 4)
        return
    for sheet, el in have:
        sheet['elements'].remove(el)
    if not doc.sheets or not _shown(doc):
        return
    from .model import alloc_id
    from .revmarks import _Grid
    sheet, grid = doc.sheets[0], None
    for view, d in _views(doc, sheet):
        grid = grid or _Grid(doc, sheet, avoid_views=True)
        at = _spot(grid, view, d)
        if at:
            sheet['elements'].append({'id': alloc_id(doc, 'bld'), 'type': 'build_mark', 'view': view['id'], 'x': at[0], 'y': at[1],
                                      'dx': round(at[0] - float(view['x']), 4), 'dy': round(at[1] - float(view['y']), 4)})
            return


def box(doc, el):
    """The room the arrow takes on the sheet, or None when it is not drawn."""
    now = mark_of(doc)
    if not now or now[1] is not el:
        return None
    w, h = size(now[3])
    return (float(el['x']), float(el['y']), float(el['x']) + w, float(el['y']) + h)


def draw(canvas, doc, el):
    from .canvas import _arrow
    room = box(doc, el)
    if room is None:
        return
    u, v = mark_of(doc)[3]
    x0, y0, x1, y1 = room
    if v:
        x, tail, tip = x0 + 2.5, y0 + 0.5, y1 - 0.5
        if v < 0:
            tail, tip = tip, tail
        canvas.line((x, tail), (x, tip), 'thin')
        _arrow(canvas, (x, tip), 0.0, float(v))
        canvas.txt(x + 3, tip, 'Z', h=3.5, ha='left', va='top' if v > 0 else 'bottom', bold=True)
        canvas.txt(x + 3, tail, 'BUILD\nDIRECTION', h=2.3, ha='left', va='bottom' if v > 0 else 'top')
    else:
        y, tail, tip = y0 + 2.5, x0 + 0.5, x1 - 0.5
        if u < 0:
            tail, tip = tip, tail
        canvas.line((tail, y), (tip, y), 'thin')
        _arrow(canvas, (tip, y), float(u), 0.0)
        canvas.txt(tip, y + 2, 'Z', h=3.5, ha='right' if u > 0 else 'left', va='bottom', bold=True)
        canvas.txt(tail, y + 2, 'BUILD DIRECTION', h=2.3, ha='left' if u > 0 else 'right', va='bottom')


def put(doc, axis):
    """The engineer's answer; empty takes it back."""
    axis = str(axis or '').strip().upper()
    axis = '+' + axis if axis in ('X', 'Y', 'Z') else axis
    if axis and axis not in AXES:
        raise ValueError('build direction: a model axis, one of %s' % ', '.join(AXES))
    if axis and not _asked(doc):
        raise ValueError('only an SLS, SLA or FDM print has a build direction: pick how the part is made first')
    if axis != doc.properties.get('build_direction'):
        for sheet in doc.sheets:                # another direction finds its own place
            sheet['elements'] = [el for el in sheet.get('elements') or [] if el.get('type') != 'build_mark']
    doc.properties.pop('build_direction', None)
    if axis:
        doc.properties['build_direction'] = axis
    return summary(doc)


def move(doc, x, y):
    """Drag the arrow; it stays with its view."""
    now = mark_of(doc)
    if not now:
        raise ValueError('no build direction arrow on the drawing')
    _sheet, el, view, _d = now
    el['dx'], el['dy'] = round(float(x) - float(view['x']), 4), round(float(y) - float(view['y']), 4)
    return {'id': el['id']}


def summary(doc, sheet=None):
    """What the Sheet tab shows, with the arrow's room when `sheet` has it; None for a part that is not 3D printed, or by MJF."""
    if not _asked(doc):
        return None
    now = mark_of(doc)
    return {'axis': doc.properties.get('build_direction') or '', 'axes': AXES, 'box': list(box(doc, now[1])) if now and now[0] is (sheet or now[0]) else None}


def problems(doc):
    """[(line, sheet, item)] for Checks."""
    return [(ROOM, None, None)] if doc.sheets and _shown(doc) and not mark_of(doc) else []
