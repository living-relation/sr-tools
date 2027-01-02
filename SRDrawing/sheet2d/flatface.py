"""Which face of the sheet a flat pattern shows, against another one of the same part (ADR-270).

The bend directions are read from the side the flat pattern sheet shows. Fusion may look at the other face than the blank
worked out from the bent model does. Seen from the other face an outline is mirrored and each bend goes the other way; the
same face can only be turned round on the paper.

Plain Python; model millimetres.
"""
import math

TOL = .15           # mm: Fusion's blank and ours differ by the rounding of the K factor


def _dist(p, a, b):
    dx, dy = b[0] - a[0], b[1] - a[1]
    n = dx * dx + dy * dy
    s = max(0.0, min(1.0, ((p[0] - a[0]) * dx + (p[1] - a[1]) * dy) / n)) if n else 0.0
    return math.hypot(p[0] - a[0] - s * dx, p[1] - a[1] - s * dy)


def _loops(blank):
    """The outline and every cutout that is no round hole."""
    from .sheetmetal import loop_points
    return [blank['poly']] + [loop_points(lp) for lp in blank['cutouts'] if not (len(lp) == 1 and lp[0].get('kind') == 'circle')]


def _holes_on(holes, others):
    return len(holes) == len(others) and all(any(math.hypot(h['c'][0] - o['c'][0], h['c'][1] - o['c'][1]) < TOL and
                                                 abs(h['d'] - o['d']) < TOL for o in others) for h in holes)


def _covers(loops, others):
    """Every corner of the one lies on a line of the other."""
    lines = [(a, b) for p in others for a, b in zip(p, p[1:] + p[:1])]
    return all(any(_dist(q, a, b) < TOL for a, b in lines) for p in loops for q in p)


def _bends_on(bends, others, flip):
    return all(any(abs(b['angle'] - o['angle']) < .2 and b['dir'] and o['dir'] and (b['dir'] == o['dir']) != flip and
                   _dist(((b['p0'][0] + b['p1'][0]) / 2, (b['p0'][1] + b['p1'][1]) / 2), o['p0'], o['p1']) < TOL for o in others) for b in bends)


def _moves(flat, other):
    """Every way to lay the flat pattern on the other one, seen from the same face or turned over, on which they are one blank:
    [(over, point of `flat` as placed on the sheet -> point of `other`)]."""
    from .sheetmetal import placed_flat
    (ab, a), (bb, b) = placed_flat(flat), placed_flat(other)
    la, lb = _loops(a), _loops(b)
    out = []
    for over in (False, True):
        for turn in range(4):
            def move(p, over=over, cs=((1, 0), (0, 1), (-1, 0), (0, -1))[turn]):
                x, y = (p[0] - a['w'] / 2) * (-1 if over else 1), p[1] - a['h'] / 2
                return (cs[0] * x - cs[1] * y + b['w'] / 2, cs[1] * x + cs[0] * y + b['h'] / 2)
            w, h = (a['w'], a['h']) if turn % 2 == 0 else (a['h'], a['w'])
            if abs(w - b['w']) > TOL or abs(h - b['h']) > TOL or len(la) != len(lb):
                continue
            loops = [[move(p) for p in lp] for lp in la]
            bends = [dict(x, p0=move(x['p0']), p1=move(x['p1'])) for x in ab]
            holes = [dict(x, c=move(x['c'])) for x in a['holes']]
            if (_holes_on(holes, b['holes']) and _covers(loops, lb) and _covers(lb, loops) and _bends_on(bends, bb, over) and _bends_on(bb, bends, over)):
                out.append((over, move))
    return out


def compare(flat, other):
    """(same, over): the two flat patterns are one blank seen from the same face, and from opposite faces. Both for a blank
    that looks alike from either face: it does not matter there. Neither when the part itself is another."""
    found = {over for over, _move in _moves(flat, other)}
    return False in found, True in found


def same_blank(flat, other):
    """True when the two flat patterns are one blank, seen from either face and turned any way."""
    return bool(_moves(flat, other))


def bend_radii_of(flat, own):
    """The inside radius of each bend of a flat pattern (in `placed_flat` order), from the same blank worked out from the bent model, whose
    bends each have theirs: Fusion's does not say which bend has which. [] unless every way to lay the two on each other gives the same."""
    from .sheetmetal import placed_flat
    bends, mine, found = placed_flat(flat)[0], placed_flat(own)[0], set()
    for _over, move in _moves(flat, own):
        at = [move([(p + q) / 2 for p, q in zip(b['p0'], b['p1'])]) for b in bends]
        found.add(tuple(min(mine, key=lambda o: _dist(p, o['p0'], o['p1']))['r'] for p in at))
    return list(found.pop()) if len(found) == 1 else []


def _ways(st):
    """How the blank worked out from the bent model lies on the one the sheet shows (`_moves`)."""
    own, flat = st['unfolded'], st['flat']
    if not own.get('flat'):
        return []
    return [(False, lambda p: p)] if st['from_model'] else _moves(own['flat'], flat)


def moved_edge(e, move):
    """One edge with every point through `move`, a turn, a shift or a mirror."""
    if e['kind'] == 'line':
        return {'kind': 'line', 'a': move(e['a']), 'b': move(e['b'])}
    if e['kind'] == 'curve':
        return {'kind': 'curve', 'pts': [move(p) for p in e['pts']]}
    c = move(e['c'])
    if e['kind'] == 'circle':
        return {'kind': 'circle', 'c': c, 'r': e['r']}
    at = lambda a: move((e['c'][0] + e['r'] * math.cos(a), e['c'][1] + e['r'] * math.sin(a)))
    turn = lambda p: math.atan2(p[1] - c[1], p[0] - c[0])
    a0, quarter = turn(at(e['a0'])), turn(at(e['a0'] + math.pi / 2))
    way = 1.0 if math.sin(quarter - a0) > 0 else -1.0
    return {'kind': 'arc', 'c': c, 'r': e['r'], 'a0': a0, 'a1': a0 + way * (e['a1'] - e['a0'])}


def with_pockets(st):
    """The state with the blind holes and pockets of the bent model on its blank (handbuilt-cad DRAWING-RULES 81b, ADR-396), each in the face
    it is cut from. 'blank' gets those of the face the sheet shows, with how deep they are ('deep'); 'other' is a second state, the blank
    turned over left to right, with only those of the other face, or None; 'through' stays the blank as it is cut out. 'unsized': the spots
    where one face is cut back and no size says how; None for one whose place on Fusion's flat pattern nobody can tell."""
    from . import cutouts
    from .features import _seen_from, one_sheet
    from .sheetmetal import _circle_of, _slot_of, flat_placer, loop_points
    own, blank = st['unfolded'], st['blank']
    st = dict(st, through=blank, other=None, unsized=[], texts=[])
    rows = own.get('pockets') or []
    if not blank or not st['holes'] or not rows and not own.get('odd'):
        return st
    ways = _ways(st)
    if not ways:
        st['unsized'] = [None] * (sum(q['hole'] is None for q in rows) + len(own.get('odd') or []))
        return st
    put = flat_placer(own['flat'])[0]
    over, move = next((w for w in ways if w[0] == (st['face'] == -1)), ways[0])       # more than one fits only a blank that is the same either way
    st['unsized'] = [move(put(p)) for p in own.get('odd') or []]
    told, recs, faces, words = [], st['holes']['recs'], ([], []), ([], [])
    for q in rows:
        edges = [moved_edge(e, lambda p: tuple(round(v, 5) for v in move(put(p)))) for e in q['loop']]
        c, rec = _circle_of(edges), None
        if q.get('letter') is not None:         # its text is called out, its outline gets no sizes (rule 50d)
            on = lambda p: tuple(round(v, 5) for v in move(put(p)))
            faces[q['near'] == over].extend((lp, None, None, None) for lp in [edges] + [[moved_edge(e, on) for e in lp] for lp in q['letter']])
            continue
        if c:
            rec = {'dia': c['d'], 'depth': q['depth'], 'through': False}
            if q['hole'] is not None:
                rec = one_sheet(_seen_from(recs[q['hole']], recs[q['hole']]['dir']), c['d'])
                told.append([rec['center'], rec['dir']])
        faces[q['near'] == over].append((edges, c, rec, q['depth']))

    for t in own.get('texts') or []:
        on = lambda p: tuple(round(v, 5) for v in move(put(p)))
        words[t['near'] == over].append(dict(t, line=t['line'] and [on(p) for p in t['line']],
                                             polys=[loop_points([moved_edge(e, on) for e in rows[i]['loop']]) for i in t['letters']]))

    def carry(blank, calls, rows, turn=None):
        """(the blank with these pockets, the calls of its holes with theirs)."""
        out = dict(blank, **{k: list(blank[k]) for k in ('cutouts', 'holes', 'slots', 'openings', 'cuts')})
        for edges, c, rec, deep in rows:
            edges = [moved_edge(e, turn) for e in edges] if turn else edges
            out['cutouts'].append(edges)
            if deep is None:
                out['cutouts'][-1] = [dict(e, letter=True) for e in edges]        # no center mark on an O
                continue
            if c:
                out['holes'].append(dict(_circle_of(edges), deep=deep))
                calls = calls + [{'rec': rec, 'see': False}]
                continue
            slot = _slot_of(edges)
            out['slots' if slot else 'openings'].append(slot or edges)
            out['cuts'].append(dict(cutouts.read(edges), deep=deep))
        return out, calls
    near, calls = carry(blank, st['holes']['calls'], faces[0])
    st.update(blank=near, texts=words[0], holes=dict(st['holes'], calls=calls, told=st['holes']['told'] + told))
    if faces[1]:
        flip = lambda p: (round(blank['w'] - p[0], 5), round(p[1], 5))
        outer = [moved_edge(e, flip) for e in blank['outer']]
        bare = dict(blank, outer=outer, poly=loop_points(outer), cutouts=[[moved_edge(e, flip) for e in lp] for lp in blank['cutouts']],
                    holes=[], slots=[], openings=[], cuts=[])
        far, calls = carry(bare, [], faces[1], flip)
        bends = [dict(b, p0=p, p1=q, dir={'UP': 'DOWN', 'DOWN': 'UP'}.get(b['dir'])) for b in st['bends'] for p, q in [sorted((flip(b['p0']), flip(b['p1'])))]]
        said = [dict(t, line=t['line'] and [flip(p) for p in t['line']], polys=[[flip(p) for p in lp] for lp in t['polys']]) for t in words[1]]
        st['other'] = dict(st, texts=said, blank=far, through=bare, bends=bends, holes={'calls': calls, 'told': []}, front=st, other=None)
    return st


def hole_calls(st, taps):
    """What the flat pattern sheet says of the model's holes (handbuilt-cad DRAWING-RULES 81), for a drawing that keeps them:
    {'calls': [None | {'rec': the hole as the side shown reads it, 'see': nobody can tell which hole it is and that changes the words}] in
    the order of st['blank']['holes'], 'told': [[middle, way]] of the holes whose size and place the sheet gives}. A hole is found by its place on the blank from the model, else by its size alone.
    taps: Fusion's tapped holes (`tapped`)."""
    from .features import _seen_from, hole_note, one_sheet, rims
    from .sheetmetal import flat_placer
    from .tapped import KEY, with_threads
    own = st['unfolded']
    recs = with_threads({'holes': [h['rec'] for h in own['holes']], 'bores': own['bores']}, {KEY: taps})['holes']
    read = lambda i, over: _seen_from(recs[i], [-v if over else v for v in own['holes'][i]['n']])
    ways, put = _ways(st), flat_placer(own['flat'])[0] if own.get('flat') else None
    through = [i for i, h in enumerate(own['holes']) if h['rec'].get('through')]
    spots = [(put(own['holes'][i]['c']), i) for i in through if put and own['holes'][i]['c']]
    sides = (False,) if st['face'] == 1 else (True,) if st['face'] == -1 else (False, True)
    calls, which, see = [], {}, set()
    for hole in st['blank']['holes']:
        found = [[(i, over) for c, i in spots if math.dist(move(c), hole['c']) < TOL] for over, move in ways]
        if not found or not all(found):
            found = [[(i, over) for i in through for over in (sides if own['holes'][i]['c'] else (False, True))
                      if any(abs(r - hole['d'] / 2) < .05 for r in rims(read(i, over)))]]
        found = sum(found, [])
        words = {tuple(hole_note(one_sheet(read(i, over), hole['d']))) for i, over in found}
        calls.append({'rec': one_sheet(read(*found[0]), hole['d']), 'see': len(words) > 1} if found else None)
        ids = frozenset(i for i, _over in found)
        if len(words) > 1:
            see |= ids
        which[ids] = which.get(ids, 0) + 1
    told = {i for ids, n in which.items() if n >= len(ids) for i in ids} - see
    return {'calls': calls, 'told': [[recs[i]['center'], recs[i]['dir']] for i in sorted(told)], 'recs': recs}


def shown(facts, own):
    """What the sheet shows now: {'flat', 'face'}. face: 1 when it is the face the blank from the
    bent model shows (the one that looks up), -1 the other, None when nobody can tell. None with no flat pattern."""
    flat, mine = facts.get('flat'), (own or {}).get('flat')
    if not flat:
        return {'flat': mine, 'face': 1} if mine else None
    same, over = compare(flat, mine) if mine else (False, False)
    return {'flat': flat, 'face': None if same == over else 1 if same else -1}
