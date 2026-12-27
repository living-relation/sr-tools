"""An exploded view moves the rows of the drawing's parts list, never what is inside one (ADR-348, ADR-034): a sub-assembly
or a bought part that is one row is one piece, and so is a part of several bodies. Its inside is exploded on its own drawing,
by the rows there. The one place that says which solids are a piece, for the automatic views, the engineer's own (the 3D
explode window) and the check that stops Save to vault.
"""
import re

from .partpick import clean_name

SAME = 0.01         # mm: two moves this close are the same move
VERSION = re.compile(r' v\d+$')     # Fusion can write a file's version behind its name


def _rows(bom):
    """{component name, small letters: its row}."""
    out = {}
    for row in bom or []:
        for name in list(row.get('names') or []) or [row.get('component_name') or row.get('name')]:
            if clean_name(name):
                out.setdefault(clean_name(name).lower(), row)
    return out


def _title(row):
    return ' '.join(str(row.get('desc') or row.get('description') or row.get('name') or '').split())


def pieces(bom, tree):
    """[{'id': 'p<first solid>', 'name', 'item', 'parts': ['p<solid>', ...]}]: what moves in one piece, one for each time it is
    placed; a part that is one solid is not listed. tree: every solid's path from the top down to its own component
    (vieweng.explode_copy.cached_tree). The outermost component that the parts list names is the row; a part it does not name is
    one piece too. Equal screws that one component holds, each counted in the list, move one by one (fusion_read.pieces)."""
    from .meshparts import is_hardware
    rows, found = _rows(bom), {}
    for solid, path in enumerate(tree):
        if not path:
            continue
        at = None
        for key, name in path:
            name = clean_name(name).lower()
            row = rows.get(name) or rows.get(VERSION.sub('', name))
            if row is not None:
                at = (key, row)
                break
        key, row = at or (path[-1][0], None)
        found.setdefault(key, {'row': row, 'own': key == path[-1][0], 'name': clean_name(path[-1][1]), 'solids': []})['solids'].append(solid)
    count, held = {}, {}
    for f in found.values():
        count[id(f['row'])] = count.get(id(f['row']), 0) + 1
        held[id(f['row'])] = held.get(id(f['row']), 0) + len(f['solids'])
    out = []
    for f in found.values():
        row = f['row'] or {}
        each = f['own'] and is_hardware(f['name']) and count[id(f['row'])] < held[id(f['row'])] == row.get('qty')
        if len(f['solids']) > 1 and not each:
            out.append({'id': 'p%d' % f['solids'][0], 'name': _title(row) or f['name'], 'item': row.get('item'),
                        'parts': ['p%d' % i for i in f['solids']]})
    return out


def solids_of(piece):
    return [int(p[1:]) for p in piece['parts']]


def _moved(ex, solid):
    return [float(c) for c in (ex.get('moves') or {}).get(str(solid)) or (0.0, 0.0, 0.0)]


def split(ex, whole):
    """The pieces an exploded view's record takes apart: solids of one row that end up moved differently. A part the engineer
    hid does not count."""
    shown, hidden = ex.get('shown'), {int(i) for i in ex.get('hidden') or []}
    shown = None if shown is None else {int(i) for i in shown}
    out = []
    for piece in whole:
        moves = [_moved(ex, i) for i in solids_of(piece) if i not in hidden and (shown is None or i in shown)]
        if any(abs(a - b) > SAME for m in moves[1:] for a, b in zip(m, moves[0])):
            out.append(piece)
    return out


def inside_of(ex, whole):
    """The piece a view shows the inside of: a sub-assembly's own exploded view on the drawing of the assembly it sits in. None
    when it shows more than one."""
    shown = ex.get('shown')
    if not shown:
        return None
    return next((p for p in whole if set(int(i) for i in shown) <= set(solids_of(p))), None)


def in_one(ex, whole, sizes=()):
    """Every piece of the view's record moves as one, in place: all its solids take the steps, the line choice and the hiding of
    one of them, one the engineer edited before the others, the largest first. sizes: each solid's size. True when it changed."""
    paths, moves, edited, picks = (ex.setdefault(k, {}) for k in ('paths', 'moves', 'edited', 'picks'))
    names, hidden = ex.setdefault('pick_names', {}), {int(i) for i in ex.get('hidden') or []}
    shown = None if ex.get('shown') is None else {int(i) for i in ex['shown']}
    changed = False

    def put(where, solid, value):
        nonlocal changed
        if where.get(str(solid)) != value:
            changed = True
            if value is None:
                where.pop(str(solid), None)
            else:
                where[str(solid)] = value
    for piece in whole:
        mine = [i for i in solids_of(piece) if shown is None or i in shown]
        if len(mine) < 2:
            continue
        lead = max(mine, key=lambda i: (str(i) in edited, i not in hidden, sizes[i] if i < len(sizes) else 0.0, -i))
        by_hand = str(lead) in edited
        for i in mine:
            put(paths, i, paths.get(str(lead)))
            put(moves, i, moves.get(str(lead)))
            put(picks, i, picks.get(str(lead)))
            put(names, i, None if str(lead) not in picks else names.get(str(i)) or names.get(str(lead)) or '')
            put(edited, i, (edited.get(str(i)) or edited[str(lead)]) if by_hand else None)
        gone = hidden & set(mine)
        if gone and gone != set(mine):          # a row shows, or it does not
            hidden -= gone
            changed = True
    if changed:
        ex['hidden'] = sorted(hidden)
        ex['hidden_names'] = {k: v for k, v in (ex.get('hidden_names') or {}).items() if int(k) in hidden}
    return changed
