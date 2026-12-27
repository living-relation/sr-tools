"""A circuit board in an assembly drawing is a plain board with its few main parts, never every component (ADR-383, handbuilt-cad
DRAWING-RULES 16f and `drawing/boards.py`).

Only the drawing changes: the STEP, the parts list and the board's own drawing stay as they are. The engine draws every view from one
list of solids (xq.load_shape). Here that list gets the plain board in place of the modeled one, and every part that is left out becomes
a speck inside the board, so solid i is still solid i for the balloons, the exploded views and the engineer's own steps.

The board: a rectangle of its own size and thickness with its screw holes. One that fills less than FILL of its rectangle (round,
L-shaped) keeps its own outline, because a rectangle would show board where there is none.
A main part is a connector (by its name, or because it stands at the board's edge), a part that touches another part of the assembly,
the tallest on each side and any as tall, or one that sets the overall size of the assembly. A part under SMALL of the board's longest
side is not picked for the first three reasons.
"""
import hashlib
import json
import math
import os
import re

import numpy as np

RULE = '1'          # of these rules: a drawing's saved solids are made again when it changes
WORDS = re.compile(r'(?<![A-Z0-9])(?:PCB|PCBA|PWB|PWA|(?:PRINTED )?(?:CIRCUIT|WIRING)[ -]BOARD)S?(?![A-Z0-9])', re.I)
CONNECTOR = re.compile(r'CONN|HEADER|SOCKET|RECEPTACLE|TERMINAL|USB|RJ-?\d\d|JST|MOLEX|PHOENIX|D-?SUB|(?<![A-Z0-9])[JPX]\d+(?![A-Z0-9])', re.I)
THICK = 5.0         # mm: no circuit board is thicker
LAYER = 0.15        # mm: copper, solder mask and print that are bodies of their own: part of the board, not parts on it
SMALL = 0.05        # of the board's longest side
FILL = 0.90         # of its rectangle
EDGE = 2.0          # mm from the board's edge that still counts as at the edge
TOUCH = 0.05        # mm between two parts that touch
PAD = 4             # what touches more parts of one board than this is a pad or a cover over it, not a mate of each
HOLE = 2.0          # mm: a smaller open hole is a via or a pin's hole, not one for a screw
SPECK = 0.002       # mm: the side of what stands for a part that is left out
FOLDER = 5          # a component of this many components, over half as large as the whole, holds parts ("Components")
ALL, NONE = 'all', 'none'
_TAGS = {}


# ---- what the drawing says about its boards ----
def names_of(row):
    from sheet2d.partpick import clean_name
    return [n for n in (clean_name(n).lower() for n in list(row.get('names') or []) or [row.get('component_name') or row.get('name')]) if n]


def wishes(rows, asked=None):
    """{'names': components whose parts-list row says it is a circuit board, 'show': {component: what the engineer typed}}."""
    said = [n for row in rows or [] if any(WORDS.search(str(row.get(k) or '')) for k in ('pn', 'part_number', 'desc', 'description'))
            for n in names_of(row)[:1]]
    return {'names': sorted(set(said)), 'show': {k: v for k, v in sorted((asked or {}).items()) if v}}


def _told_path(step, sha):
    from .xq import cache_dir
    where = hashlib.sha256(os.path.normcase(os.path.abspath(step)).encode('utf-8')).hexdigest()[:12]
    return os.path.join(cache_dir(), '%s.%s.boards.json' % (sha, where))


def told(step, sha):
    try:
        with open(_told_path(step, sha), encoding='utf-8') as handle:
            return json.load(handle)
    except (OSError, ValueError):
        return {'names': [], 'show': {}}


def tell(step, rows, asked=None):
    """The drawing's parts list and the engineer's choices, for every process that draws from this STEP. True when they changed."""
    from .xq import _hash, put, scratch
    sha, want = _hash(step), wishes(rows, asked)
    if told(step, sha) == want:
        return False
    path = _told_path(step, sha)
    tmp = scratch(path)
    with open(tmp, 'w', encoding='utf-8') as handle:
        json.dump(want, handle)
    if not put(tmp, path):
        raise OSError('the choices for circuit boards could not be saved')
    return True


def stamp(doc, step):
    """Note in a drawing (a dict) how its views show the circuit boards; nothing for a model without one."""
    from .xq import _hash
    props, now = doc.setdefault('properties', {}), tag(step, _hash(step))
    if now:
        props['boards_drawn'] = now
    else:
        props.pop('boards_drawn', None)


def late(doc, step):
    """True when the parts list or the engineer asks for other circuit boards than the views show."""
    from .xq import _hash
    return (doc.get('properties') or {}).get('boards_drawn', '') != tag(step, _hash(step))


def of_row(row, step):
    """`report` of the board that is this row of the parts list, or None."""
    mine = set(names_of(row)[:1])
    return next((r for r in report(step) if r['name'].lower() in mine), None)


def wish_key(step, sha):
    """'' for a drawing that says nothing about boards, else a short text that changes with what it says."""
    want = told(step, sha)
    return '.' + hashlib.sha256(json.dumps(want, sort_keys=True).encode('utf-8')).hexdigest()[:10] if want['names'] or want['show'] else ''


def _base(step, sha):
    from .xq import cache_dir
    return os.path.join(cache_dir(), '%s%s.pcb%s.json' % (sha, wish_key(step, sha), RULE))


def _look(step, sha):
    """{'tag', 'rows'}: '' when nothing is simplified. The first look at a STEP saves its simple solids."""
    from .xq import cache_dir, put, scratch
    path = _base(step, sha)
    if path in _TAGS:
        return _TAGS[path]
    try:
        with open(path, encoding='utf-8') as handle:
            got = json.load(handle)
        if got['tag'] and not os.path.isfile(shape_path(sha + got['tag'])):
            got = None
    except (OSError, ValueError, KeyError):
        got = None
    if got is None:
        rows = _simplify(step, sha, '-pcb%s%s' % (RULE, wish_key(step, sha)))
        got = {'tag': '-pcb%s%s' % (RULE, wish_key(step, sha)) if any(r['drawn'] != 'as modeled' for r in rows) else '', 'rows': rows}
        os.makedirs(cache_dir(), exist_ok=True)
        tmp = scratch(path)
        with open(tmp, 'w', encoding='utf-8') as handle:
            json.dump(got, handle)
        put(tmp, path)
    if len(_TAGS) > 64:
        _TAGS.clear()
    _TAGS[path] = got
    return got


def tag(step, sha):
    """What the fingerprint of the drawn solids has behind the STEP's own: '' for a STEP drawn as it is modeled."""
    return _look(step, sha)['tag']


def report(step):
    """[{'name', 'drawn': 'rectangle' | 'own outline' | 'as modeled', 'holes', 'main': [[part, why]], 'parts': [names], 'left_out',
    'unknown': [typed names no part has]}], one for each kind of circuit board."""
    from .xq import _hash
    return _look(step, _hash(step))['rows']


def shape_path(sha):
    from .xq import cache_dir
    return os.path.join(cache_dir(), sha + '.r3.brep')


# ---- geometry ----
def _box(shape):
    from OCP.Bnd import Bnd_Box
    from OCP.BRepBndLib import BRepBndLib
    b = Bnd_Box()
    BRepBndLib.AddOptimal_s(shape, b, False, False)
    if b.IsVoid():
        return np.zeros(3), np.zeros(3)
    a, c = b.CornerMin(), b.CornerMax()
    return np.array([a.X(), a.Y(), a.Z()]), np.array([c.X(), c.Y(), c.Z()])


def _over(shape, kind):
    from OCP.TopAbs import TopAbs_EDGE, TopAbs_FACE, TopAbs_WIRE
    from OCP.TopExp import TopExp_Explorer
    from OCP.TopoDS import TopoDS
    from .xq import _cast
    exp = TopExp_Explorer(shape, {'Face': TopAbs_FACE, 'Edge': TopAbs_EDGE, 'Wire': TopAbs_WIRE}[kind])
    while exp.More():
        yield _cast(TopoDS, kind)(exp.Current())
        exp.Next()


def _area(face):
    from OCP.BRepGProp import BRepGProp
    from OCP.GProp import GProp_GProps
    p = GProp_GProps()
    BRepGProp.SurfaceProperties_s(face, p)
    return p.Mass()


def _volume(solid):
    from OCP.BRepGProp import BRepGProp
    from OCP.GProp import GProp_GProps
    p = GProp_GProps()
    BRepGProp.VolumeProperties_s(solid, p)
    return abs(p.Mass())


def _slab(solid):
    """(face, area, thickness) when a solid is a flat plate a board could be, else None."""
    from OCP.BRepAdaptor import BRepAdaptor_Surface
    from OCP.GeomAbs import GeomAbs_Plane
    area, face = max(((_area(f), k, f) for k, f in enumerate(_over(solid, 'Face'))), default=(0, 0, None))[::2]
    if not area or BRepAdaptor_Surface(face).GetType() != GeomAbs_Plane:
        return None
    t = _volume(solid) / area
    return (face, area, t) if 0 < t <= THICK and t * 8 < math.sqrt(area) else None


class Part(object):
    """One component on a board: its solids (numbers), its box in the board's frame, its name when the model gives one."""
    def __init__(self, solids, lo, hi, name=''):
        self.solids, self.lo, self.hi, self.name, self.why = list(solids), lo, hi, name, ''

    @property
    def size(self):
        return float(max(self.hi - self.lo))


class Board(object):
    """One placed circuit board: `solid` the board itself, `rest` the numbers of everything else that belongs to it."""
    def __init__(self, solids, i, slab):
        from OCP.BRep import BRep_Tool
        from OCP.BRepAdaptor import BRepAdaptor_Curve, BRepAdaptor_Surface
        from OCP.BRepTools import BRepTools
        from OCP.GeomAbs import GeomAbs_Line
        from OCP.TopAbs import TopAbs_REVERSED
        from OCP.gp import gp_Ax3, gp_Dir, gp_Pnt, gp_Trsf
        self.all, self.solid, (self.face, _a, self.t) = solids, i, slab
        self.rest, self.parts = [], []
        plane = BRepAdaptor_Surface(self.face).Plane()
        n = plane.Axis().Direction()
        if (self.face.Orientation() == TopAbs_REVERSED) == plane.Direct():
            n = n.Reversed()
        self.wire = BRepTools.OuterWire_s(self.face)
        lines = []
        for e in _over(self.wire, 'Edge'):
            c = BRepAdaptor_Curve(e)
            if c.GetType() == GeomAbs_Line:
                d = c.Line().Direction()
                lines.append((round(abs(c.LastParameter() - c.FirstParameter()), 4), (d.X(), d.Y(), d.Z())))
        o = plane.Location()
        self.ax = gp_Ax3(gp_Pnt(o.X(), o.Y(), o.Z()), n, gp_Dir(*max(lines)[1])) if lines else gp_Ax3(o, n)
        self.there = gp_Trsf()
        self.there.SetTransformation(self.ax)          # world -> board
        self.lo, self.hi = self.box(solids[i])
        self.long = float(max(self.hi - self.lo))

    def box(self, solid):
        from OCP.TopLoc import TopLoc_Location
        return _box(solid.Moved(TopLoc_Location(self.there)))

    def point(self, p):
        """A world point (x, y, z) in the board's frame."""
        from OCP.gp import gp_Pnt
        q = gp_Pnt(*map(float, p)).Transformed(self.there)
        return np.array([q.X(), q.Y(), q.Z()])

    def far(self, p):
        q = self.point(p)
        return float(np.linalg.norm(np.maximum(np.maximum(self.lo - q, q - self.hi), 0)))

    # ---- its parts ----
    def group(self, solids, named):
        """The parts among `solids`: by the model's own components (named: {solid: (key, name)}), else a small solid joins the bigger
        one it mostly stands in."""
        by, loose = {}, []
        for i in solids:
            if i in named:
                by.setdefault(named[i][0], (named[i][1], []))[1].append(i)
            else:
                loose.append(i)
        self.parts = [Part(ids, *self._around(ids), name=name) for name, ids in by.values()]
        boxes = sorted(((i,) + self.box(self.all[i]) for i in loose), key=lambda b: -float(np.prod(np.maximum(b[2] - b[1], 1e-3))))
        heads = []
        for i, lo, hi in boxes:
            area = float(np.prod(np.maximum(hi - lo, 1e-3)[:2]))
            for h in heads:
                o = np.minimum(hi, h.hi + 0.05) - np.maximum(lo, h.lo - 0.05)
                if min(o) > 0 and o[0] * o[1] > 0.25 * area:
                    h.solids.append(i)
                    break
            else:
                heads.append(Part([i], lo, hi))
        for h in heads:         # sizes only now: a pin that sticks out must not make its part catch its neighbours
            h.lo, h.hi = self._around(h.solids)
        self.parts += heads

    def _around(self, ids):
        bb = [self.box(self.all[i]) for i in ids]
        return np.min([b[0] for b in bb], 0), np.max([b[1] for b in bb], 0)

    def mark(self, others, boxes):
        """Say why each part is a main one. others: the numbers of the solids of the rest of the assembly, boxes: every solid's box."""
        big = [p for p in self.parts if p.size >= SMALL * self.long]
        for p in big:
            if CONNECTOR.search(p.name):
                p.why = 'connector'
            elif any(p.lo[k] < self.lo[k] + EDGE or p.hi[k] > self.hi[k] - EDGE for k in (0, 1)):
                p.why = "at the board's edge"
        for up in (True, False):
            side = [p for p in big if ((p.lo + p.hi)[2] > (self.lo + self.hi)[2]) == up]
            high = [p.hi[2] if up else -p.lo[2] for p in side]
            for p, h in zip(side, high):    # parts of the same height come together: one relay of three would look like a mistake
                if h > max(high) - 0.1:
                    p.why = p.why or 'sets the height'
        self._mates(big, others, boxes)

    def _mates(self, big, others, boxes):
        from OCP.BRepExtrema import BRepExtrema_DistShapeShape
        for o in others:
            lo, hi = boxes[o]
            hit = []
            for p in big:
                for i in p.solids:
                    a, c = boxes[i]
                    if np.any(a > hi + TOUCH) or np.any(c < lo - TOUCH):
                        continue
                    d = BRepExtrema_DistShapeShape(self.all[i], self.all[o])
                    if d.IsDone() and d.Value() <= TOUCH:
                        hit.append(p)
                        break
                if len(hit) > PAD:
                    break
            if len(hit) <= PAD:
                for p in hit:
                    p.why = 'touches another part'

    def asked(self, words):
        """Mark exactly the parts the engineer typed. Returns the words no part answers to."""
        missed = []
        for p in self.parts:
            p.why = ''
        for w in words:
            hit = [p for p in self.parts if p.name and (p.name.upper() == w.upper() or w.upper() in re.split(r'[^A-Z0-9.-]+', p.name.upper()))]
            for p in hit:
                p.why = 'asked for'
            if not hit:
                missed.append(w)
        return missed

    # ---- the plain board ----
    def bare(self):
        """(the plain board as one solid, 'rectangle' or 'own outline', how many screw holes)."""
        from OCP.BRepAdaptor import BRepAdaptor_Curve
        from OCP.BRepAlgoAPI import BRepAlgoAPI_Cut
        from OCP.BRepBuilderAPI import BRepBuilderAPI_MakeFace
        from OCP.BRepPrimAPI import BRepPrimAPI_MakeBox, BRepPrimAPI_MakeCylinder, BRepPrimAPI_MakePrism
        from OCP.GeomAbs import GeomAbs_Circle
        from OCP.gp import gp_Ax2, gp_Dir, gp_Pnt, gp_Vec
        from .xq import _compound, _solid_list
        back = self.there.Inverted()
        size, z = self.hi - self.lo, self.ax.Direction()
        plate = BRepBuilderAPI_MakeFace(self.wire, True).Face()
        if _area(plate) >= FILL * size[0] * size[1]:
            kind = 'rectangle'
            x = self.ax.XDirection()
            shape = BRepPrimAPI_MakeBox(gp_Ax2(gp_Pnt(*map(float, self.lo)).Transformed(back), gp_Dir(z.X(), z.Y(), z.Z()), x), *map(float, size)).Shape()
        else:
            kind = 'own outline'
            shape = BRepPrimAPI_MakePrism(plate, gp_Vec(z).Multiplied(-self.t)).Shape()
        tools = []
        for wire in _over(self.face, 'Wire'):
            curves = [BRepAdaptor_Curve(e) for e in _over(wire, 'Edge')]
            if wire.IsSame(self.wire) or not curves or any(c.GetType() != GeomAbs_Circle for c in curves):
                continue
            c, r = curves[0].Circle().Location(), curves[0].Circle().Radius()
            q = self.point((c.X(), c.Y(), c.Z()))
            if 2 * r < HOLE - 1e-6 or any(p.lo[0] < q[0] < p.hi[0] and p.lo[1] < q[1] < p.hi[1] for p in self.parts):
                continue
            at = gp_Pnt(float(q[0]), float(q[1]), float(self.lo[2]) - self.t).Transformed(back)
            tools.append(BRepPrimAPI_MakeCylinder(gp_Ax2(at, z), r, 3 * self.t).Shape())
        if tools:
            shape = BRepAlgoAPI_Cut(shape, _compound(tools)).Shape()
        return _solid_list(shape)[0], kind, len(tools)

    def speck(self, plain):
        """A tiny block well inside the plain board: what a part that is left out is drawn as, so nobody sees it."""
        from OCP.BRepClass3d import BRepClass3d_SolidClassifier
        from OCP.BRepPrimAPI import BRepPrimAPI_MakeBox
        from OCP.TopAbs import TopAbs_IN
        from OCP.gp import gp_Pnt
        back, z = self.there.Inverted(), float(self.lo[2] + 0.4 * (self.hi[2] - self.lo[2]))
        inside = BRepClass3d_SolidClassifier(plain)
        for n in range(1, 40):          # the middle first, then an ever finer grid
            for k in range(n * n):
                u, v = (k % n + 0.5) / n, (k // n + 0.5) / n
                p = gp_Pnt(float(self.lo[0] + u * (self.hi[0] - self.lo[0])), float(self.lo[1] + v * (self.hi[1] - self.lo[1])), z).Transformed(back)
                inside.Perform(p, 10 * SPECK)
                if inside.State() == TopAbs_IN:
                    return BRepPrimAPI_MakeBox(p, SPECK, SPECK, SPECK).Solid()
        raise ValueError('no room in the board')


def _boards(solids, ids, named, boxes):
    """[Board] among the solids `ids` of one placed component: usually one, more for a panel of boards. [] without a flat board with parts on it."""
    if len(ids) < 2:
        return []
    diag = {i: float(np.linalg.norm(boxes[i][1] - boxes[i][0])) for i in ids}
    slabs = {i: _slab(solids[i]) for i in ids if diag[i] > 0.5 * max(diag.values())}
    real = {i: s for i, s in slabs.items() if s and s[2] > LAYER}
    if not real:
        return []
    most = max(s[1] for s in real.values())
    out = [Board(solids, i, s) for i, s in real.items() if s[1] > 0.8 * most]
    core, rest = {b.solid for b in out}, {id(b): [] for b in out}
    for i in ids:
        if i in core:
            continue
        lo, hi = boxes[i]
        b = min(out, key=lambda b: b.far((lo + hi) / 2))
        b.rest.append(i)
        s = _slab(solids[i]) if min(hi - lo) < 3 * LAYER else None
        if not (s and s[2] <= LAYER):
            rest[id(b)].append(i)
    for b in out:
        b.group(rest[id(b)], named)
    return [b for b in out if b.parts]


def _components(tree, ids, depth, boxes):
    """{solid: (key, name)}: which component on the board each solid of it belongs to, by the model's tree below `depth`."""
    from sheet2d.partpick import clean_name
    out = {}

    def size(some):
        return float(max(np.max([boxes[i][1] for i in some], 0) - np.min([boxes[i][0] for i in some], 0)))
    whole = size(ids)

    def walk(some, at):
        kids = {}
        for i in some:
            if len(tree[i]) > at:
                kids.setdefault(tree[i][at][0], []).append(i)
        for key, mine in kids.items():
            inner = {tree[i][at + 1][0] for i in mine if len(tree[i]) > at + 1}
            if len(inner) >= FOLDER and size(mine) > whole / 2 or len(kids) == 1 and inner:
                walk(mine, at + 1)
            else:
                out.update({i: (key, clean_name(tree[i][at][1])) for i in mine})
    walk(ids, depth + 1)
    return out


def _alike(boards):
    """Copies of one board show the same parts: one that is a main part on any copy is one on all."""
    def sign(b, p):
        return (p.name, len(p.solids)) + tuple(np.round(np.concatenate([p.hi - p.lo, (p.lo + p.hi - b.lo - b.hi) / 2]), 1) + 0.0)
    why = {}
    for b in boards:
        for p in b.parts:
            if p.why:
                why.setdefault(sign(b, p), p.why)
    for b in boards:
        for p in b.parts:
            p.why = p.why or why.get(sign(b, p), '')


def _find(solids, tree, boxes, want):
    """{component name: [Board, ...]} and [names of components that say they are a board and are none]."""
    from sheet2d.partpick import clean_name
    from sheet2d.bompieces import VERSION
    top = {path[0][0] for path in tree if path}
    first = 1 if len(top) == 1 and all(tree) else 0         # one component that holds everything is the drawing's own subject
    found, none, left = {}, [], dict.fromkeys(range(len(solids)), first)
    while left:
        groups = {}
        for i, at in left.items():
            for depth in range(at, len(tree[i])):
                name = clean_name(tree[i][depth][1])
                if WORDS.search(name) or {name.lower(), VERSION.sub('', name.lower())} & set(want['names']):
                    groups.setdefault((tree[i][depth][0], name, depth), []).append(i)
                    break
        left = {}
        for (_key, name, depth), ids in groups.items():
            asked = want['show'].get(name.lower()) or want['show'].get(VERSION.sub('', name.lower())) or ''
            if asked.lower() == ALL:
                none.append((name, ''))
                continue
            got = _boards(solids, ids, _components(tree, ids, depth, boxes), boxes)
            if got:
                found.setdefault(name, []).extend((b, asked) for b in got)
            else:
                left.update({i: depth + 1 for i in ids})        # a box named after the board in it
    return found, none


def _keep_overall(boards, boxes):
    """The assembly keeps its overall size: a part that alone reaches its outer limits stays, whatever else it is."""
    lo, hi = np.array([b[0] for b in boxes]), np.array([b[1] for b in boxes])
    here = np.ones(len(boxes), bool)
    for b in boards:
        here[[i for p in b.parts if not p.why for i in p.solids]] = False
        here[[i for i in b.rest if not any(i in p.solids for p in b.parts)]] = False
    whole = lo.min(0), hi.max(0)
    for p in (p for b in boards for p in b.parts if not p.why):
        a, c = lo[p.solids].min(0), hi[p.solids].max(0)
        if (np.any(a < whole[0] + 1e-3) or np.any(c > whole[1] - 1e-3)) and \
                (np.any(a < lo[here].min(0) - 1e-3) or np.any(c > hi[here].max(0) + 1e-3)):
            p.why = 'sets the overall size'
            here[p.solids] = True


def _simplify(step, sha, mark):
    """Save the solids the drawing is drawn from under the fingerprint sha + mark, when there is a board to simplify. Returns `report`."""
    from .explode_copy import cached_tree
    from .xq import _compound, _raw_shape, _save_shape, _solid_list, _solids
    want = told(step, sha)
    if not want['names'] and not _says_board(step):
        return []
    shape, _s, _f, names = _raw_shape(step, sha)
    solids, tree = _solid_list(_solids(shape)), cached_tree(step, sha)
    if len(tree) != len(solids) or not any(tree):
        return []
    known = {n for path in tree for _k, n in path}
    from sheet2d.partpick import clean_name
    if not any(WORDS.search(n) or clean_name(n).lower() in want['names'] for n in known) and not want['names']:
        return []
    boxes = [_box(s) for s in solids]
    found, none = _find(solids, tree, boxes, want)
    rows = [{'name': n, 'drawn': 'as modeled', 'main': [], 'parts': [], 'left_out': 0, 'holes': 0, 'unknown': []} for n, _w in dict.fromkeys(none)]
    if not found:
        return rows
    every = [b for bs in found.values() for b, _asked in bs]
    missed = {}
    for name, bs in found.items():
        mine = {i for b, _a in bs for i in [b.solid] + b.rest}
        others = [i for i in range(len(solids)) if i not in mine]
        gone = []
        for b, asked in bs:
            if asked:
                gone.append(b.asked([] if asked.lower() == NONE else [w.strip() for w in asked.split(',') if w.strip()]))
            else:
                b.mark(others, boxes)
        missed[name] = [w for w in (gone[0] if gone else []) if all(w in g for g in gone)]
        if not gone:
            _alike([b for b, _a in bs])
    _keep_overall(every, boxes)
    new = list(solids)
    for name, bs in found.items():
        for b, _asked in bs:
            plain, kind, holes = b.bare()
            speck, kept = b.speck(plain), {i for p in b.parts if p.why for i in p.solids}
            new[b.solid] = plain
            for i in b.rest:
                if i not in kept:
                    new[i] = speck
        b = bs[0][0]
        main = [p for p in b.parts if p.why]
        rows.append({'name': name, 'drawn': kind, 'holes': holes, 'main': [[p.name, p.why] for p in main],
                     'parts': [p.name for p in b.parts if p.name], 'left_out': len(b.parts) - len(main), 'unknown': missed[name]})
    _save_shape(sha + mark, _compound(new), names)
    return rows


def _says_board(step):
    """True when a name in the STEP says circuit board: every other STEP costs one look through its text."""
    import mmap
    words = re.compile(WORDS.pattern.encode('ascii'), re.I)
    with open(step, 'rb') as handle:
        if not os.fstat(handle.fileno()).st_size:
            return False
        with mmap.mmap(handle.fileno(), 0, access=mmap.ACCESS_READ) as text:
            return words.search(text) is not None
