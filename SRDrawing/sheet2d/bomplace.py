"""Where a parts list lands when the engineer lets go of it (ADR-370, Daniel 2026-12-26: "inside the drawing editor the
engineer can always drag the bom anywhere they want including in the middle of a sheet but as it gets dragged closer to the
title block borders it snaps to it so it helps us align it but we can still move it around").

A dragged list goes anywhere on the sheet. Within SNAP mm of the border or of the title block it lines up with that line.
Set down where the program puts it (a little above the title block, against the right border) it is the program's again. Anywhere
else its header stays where it was put and the list grows upward with new rows; a piece cut off by Split keeps its height."""
from .model import FRAME_MARGIN, DrawingDocument, _sheet_wh, bom_regions, layout_bom, list_base, title_rects

SNAP = 4.0      # mm of paper


def _pull(pairs):
    """The smallest move, within SNAP, that puts one of the (edge, line) pairs on its line; 0.0 when none is that near."""
    moves = [line - edge for edge, line in pairs if abs(line - edge) <= SNAP]
    return min(moves, key=abs) if moves else 0.0


def lines(doc, sheet):
    """The lines a dragged table lines up with on this sheet, by the edge of the table that goes on them. The first of
    'right' and of 'base' are where the program puts the list. The page draws its ghost from the same lists."""
    width, height = _sheet_wh(doc, sheet)
    right = width - FRAME_MARGIN
    rects = title_rects(doc, sheet)
    title = rects.get('the title block', (right, 0, right, 0))[0]
    return {'right': [right, min([title] + [r[0] for r in rects.values()])], 'left': [FRAME_MARGIN, title],        # the left ends of the blocks
            'base': [list_base(doc, sheet), FRAME_MARGIN],
            'top': [height - FRAME_MARGIN], 'snap': SNAP}


def dropped(doc_dict, args):
    """The move_bom of a drag, as the engine takes it. args: id, x1 and ytop of the table's top right corner where it was
    let go, free (Alt held: no line-up)."""
    doc = DrawingDocument.from_dict(doc_dict)
    seg = next((s for s in layout_bom(doc)['segments'] if s.get('id') == args.get('id')), None)
    found = next(((sh, el) for sh, el in bom_regions(doc) if el.get('id') == args.get('id')), None)
    if seg is None or found is None or float(seg['ytop']) - float(seg['bottom']) <= 0:
        return args
    sheet, el = found
    high = float(seg['ytop']) - float(seg['bottom'])
    x1 = float(seg['x1'] if args.get('x1') is None else args['x1'])
    base = float(seg['ytop'] if args.get('ytop') is None else args['ytop']) - high
    from .scene import piece_geometry
    piece = next((p for p in piece_geometry(doc_dict, sheet.get('id')) if p.get('id') == el.get('id')), None)
    wide = float(piece['x1'] - piece['x0']) if piece else 0.0
    to = lines(doc, sheet)
    right, on_title = to['right'][0], to['base'][0]
    if not args.get('free'):
        x1 += _pull([(x1, t) for t in to['right']] + [(x1 - wide, t) for t in to['left']])
        base += _pull([(base, t) for t in to['base']] + [(base + high, t) for t in to['top']])
    out = {k: v for k, v in args.items() if k not in ('x1', 'ytop', 'free')}
    own = float(el.get('max_height') or 0) > 0 and bool(el.get('start_key') or _split_after(doc, el))
    if own:         # a piece of a split table keeps the height the engineer gave it
        return dict(out, x1=round(x1, 4), ytop=round(base + high, 4), max_height=float(el['max_height']))
    if not args.get('free') and abs(x1 - right) < 1e-6 and abs(base - on_title) < 1e-6:
        return dict(out, anchor='above_title')
    return dict(out, x1=round(x1, 4), ybase=round(base, 4))


def split_off(doc_dict, args):
    """The split_table of a click, as the engine takes it: 'above' and 'below' as the table reads on the sheet (bottom to top, ADR-353), and
    the new piece on the free spot nearest to the table, on its left side where that is free. args: row, where."""
    from .commands import execute
    from .layoutcheck import element_box, keepouts
    doc = DrawingDocument.from_dict(doc_dict)
    seg = next((s for s in layout_bom(doc)['segments'] if args.get('row') in s['rows']), None)
    if seg is None:
        return args
    out = dict(args, anchor='free')
    if seg['up']:
        out['where'] = 'above' if (args.get('where') or 'below') == 'below' else 'below'
    after = execute(doc_dict, 'split_table', dict(out, x1=float(seg['x1']), ybase=FRAME_MARGIN))
    tried = DrawingDocument.from_dict(after['document'])
    from .scene import piece_geometry
    pieces = {p['id']: p for p in piece_geometry(after['document'], seg['sheet'])}
    new, old = pieces[after['result']['id']], pieces[seg['id']]
    wide, high = new['x1'] - new['x0'], new['y1'] - new['y0']
    index, sheet = next((i, s) for i, s in enumerate(tried.sheets) if s['id'] == seg['sheet'])
    width, height = _sheet_wh(tried, sheet)
    taken = [box for _name, box in keepouts(tried, sheet, index, width, height)] + [(p['x0'], p['y0'], p['x1'], p['y1']) for i, p in pieces.items() if i != new['id']]
    taken += [box for el in sheet.get('elements') or [] if el.get('type') != 'bom' for box in [element_box(tried, el)] if box]
    gap = SNAP / 2

    def over(x0, y0):
        return sum(max(0.0, min(x0 + wide, b[2]) - max(x0, b[0])) * max(0.0, min(y0 + high, b[3]) - max(y0, b[1]))
                   for b in ((b[0] - gap, b[1] - gap, b[2] + gap, b[3] + gap) for b in taken))
    xs = [old['x0'] - gap - wide - 5.0 * k for k in range(int(width / 5))] + [old['x1'] + gap + 5.0 * k for k in range(int(width / 5))] + \
        [old['x0'] + 5.0 * k for k in range(-int(width / 5), int(width / 5))]
    ys = [old['y0'] + 5.0 * k for k in range(-int(height / 5), int(height / 5))]
    spots = [(x, y) for x in xs for y in ys if x >= FRAME_MARGIN and x + wide <= width - FRAME_MARGIN and y >= FRAME_MARGIN and y + high <= height - FRAME_MARGIN]
    if not spots:
        return dict(out, x1=float(seg['x1']), ybase=FRAME_MARGIN)
    x, y = min(spots, key=lambda p: (round(over(*p), 3), abs(p[0] + wide - old['x0']) + abs(p[1] - old['y0'])))
    return dict(out, x1=round(x + wide, 4), ybase=round(y, 4))


def _split_after(doc, el):
    """True when another piece carries on from this one on the same drawing."""
    regions = [e for _s, e in bom_regions(doc)]
    at = next((i for i, e in enumerate(regions) if e is el), None)
    return at is not None and any(e.get('start_key') for e in regions[at + 1:])
