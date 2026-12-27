"""A scan or a mesh is never the part on a drawing (ADR-362, handbuilt-cad DRAWING-RULES 16d; Daniel 2026-12-26: "There will never be a
scanned body that is put on a drawing ... If you ever get into the situation it should be flagged").

A part drawing of one is not made, and the message says to rebuild it as a real model first. A real model with curves, splines or many
small flat faces is drawn as always. A bought part inside an assembly that only comes as a mesh keeps its outline and its line in Checks."""
import math

FACES = 12              # a body of fewer faces is a design of flat faces
TRIANGLES = 0.6         # of its faces
SOFT_DEG, SOFT = 31.0, 0.5      # so many of its edges join two flats that turn less than this: a curve or a flat cut into triangles
SAMPLE = 4000

TELL = ('No drawing is made of %s: it is a scan or a mesh (%d flat triangles), not a model, so nothing on it can be given a size. '
        'Rebuild it as a real model in Fusion first, then click SR Drawing.')
MESH_ONLY = ('No drawing is made: this design is a scan or a mesh, not a model, so nothing on it can be given a size. '
             'Rebuild it as a real model first, then click SR Drawing.')


class ScanPart(ValueError):
    """The part to be drawn is a scan or a mesh."""


def triangles_of(solid):
    """How many flat faces a scan or a mesh has, or 0 for a model."""
    from OCP.TopAbs import TopAbs_EDGE, TopAbs_FACE
    from OCP.TopExp import TopExp, TopExp_Explorer
    from OCP.TopoDS import TopoDS
    from OCP.collections import IndexedDataMap_TopoDS_Shape_List_TopoDS_Shape_TopTools_ShapeMapHasher as Map
    from .xq import _cached_normal, _cast, _edge_faces, _plane_normal
    normal_of, faces, threes = {}, 0, 0
    explorer = TopExp_Explorer(solid, TopAbs_FACE)
    while explorer.More():
        face = _cast(TopoDS, 'Face')(explorer.Current())
        normal = _plane_normal(face)
        if normal is None:
            return 0
        faces += 1
        normal_of.setdefault(hash(face), []).append((face, normal))
        sides = TopExp_Explorer(face, TopAbs_EDGE)
        n = 0
        while sides.More():
            n += 1
            sides.Next()
        threes += n == 3
        explorer.Next()
    if faces < FACES or threes < TRIANGLES * faces:
        return 0
    mapped = Map()
    TopExp.MapShapesAndAncestors_s(solid, TopAbs_EDGE, TopAbs_FACE, mapped)
    soft = pairs = 0
    for index in range(1, mapped.Extent() + 1, max(1, mapped.Extent() // SAMPLE)):
        pair = _edge_faces(mapped, index)
        if len(pair) == 2 and not pair[0].IsSame(pair[1]):
            a, b = (_cached_normal(normal_of, face) for face in pair)
            pairs += 1
            soft += float(a @ b) > math.cos(math.radians(SOFT_DEG))
    return faces if not pairs or soft >= SOFT * pairs else 0       # no pairs: loose triangles, never stitched


def refuse(step, name=''):
    """Stop when the part in this STEP is a scan or a mesh."""
    from .xq import _solid_list, load_shape
    shape = load_shape(step)[0]
    for solid in _solid_list(shape) or [shape]:
        n = triangles_of(solid)
        if n:
            raise ScanPart(TELL % (name or 'this part', n))
