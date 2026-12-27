"""Real solids that answer the Fusion calls fastener_shape.measure makes, for tests without Fusion: built with OCP, in cm. `Maker`
stands in for Fusion's TemporaryBRepManager, so SR Fastener's own body builder can make every part in its catalog here."""
import importlib
import math
import sys
import types

from OCP.BRep import BRep_Tool
from OCP.BRepAdaptor import BRepAdaptor_Surface
from OCP.BRepAlgoAPI import BRepAlgoAPI_Common, BRepAlgoAPI_Cut, BRepAlgoAPI_Fuse
from OCP.BRepBndLib import BRepBndLib
from OCP.BRepBuilderAPI import BRepBuilderAPI_Transform
from OCP.BRepClass3d import BRepClass3d_SolidClassifier
from OCP.BRepGProp import BRepGProp
from OCP.BRepMesh import BRepMesh_IncrementalMesh
from OCP.BRepPrimAPI import BRepPrimAPI_MakeBox, BRepPrimAPI_MakeCone, BRepPrimAPI_MakeCylinder, BRepPrimAPI_MakeSphere
from OCP.Bnd import Bnd_Box
from OCP.GeomAbs import GeomAbs_Cone, GeomAbs_Cylinder, GeomAbs_Plane
from OCP.GProp import GProp_GProps
from OCP.ShapeUpgrade import ShapeUpgrade_UnifySameDomain
from OCP.TopAbs import TopAbs_FACE, TopAbs_IN
from OCP.TopExp import TopExp_Explorer
from OCP.TopLoc import TopLoc_Location
from OCP.TopoDS import TopoDS
from OCP.gp import gp_Ax1, gp_Ax2, gp_Dir, gp_Pnt, gp_Trsf, gp_Vec


class P:
    def __init__(self, x, y, z):
        self.x, self.y, self.z = x, y, z


def _p(q):
    return P(q.X(), q.Y(), q.Z())


class Items:
    def __init__(self, items):
        self._items, self.count = list(items), len(items)

    def item(self, i):
        return self._items[i]


def _face(shape):
    a = BRepAdaptor_Surface(shape, True)
    kind, size = a.GetType(), GProp_GProps()
    BRepGProp.SurfaceProperties_s(shape, size)
    g = types.SimpleNamespace(objectType='adsk::core::NurbsSurface')
    if kind == GeomAbs_Plane:
        axis = a.Plane().Axis()
        g = types.SimpleNamespace(objectType='adsk::core::Plane', origin=_p(axis.Location()), normal=_p(axis.Direction()))
    elif kind in (GeomAbs_Cylinder, GeomAbs_Cone):
        s = a.Cylinder() if kind == GeomAbs_Cylinder else a.Cone()
        g = types.SimpleNamespace(objectType='adsk::core::' + ('Cylinder' if kind == GeomAbs_Cylinder else 'Cone'), origin=_p(s.Axis().Location()),
                                  axis=_p(s.Axis().Direction()), halfAngle=0.0 if kind == GeomAbs_Cylinder else s.SemiAngle())
    return types.SimpleNamespace(geometry=g, area=abs(size.Mass()))


class Solid:
    """One Fusion solid. isSolid, name and material are what lifecycle_fusion asks besides."""
    isSolid = True

    def __init__(self, shape, name='Body1'):
        self.shape, self.name = shape, name
        found, box, walk = [], Bnd_Box(), TopExp_Explorer(shape, TopAbs_FACE)
        while walk.More():
            found.append(TopoDS.Face(walk.Current()))
            walk.Next()
        self._shapes, self.faces = found, Items([_face(f) for f in found])
        BRepBndLib.AddOptimal_s(shape, box, False, False)
        self.boundingBox = types.SimpleNamespace(minPoint=_p(box.CornerMin()), maxPoint=_p(box.CornerMax()))
        self.meshManager = types.SimpleNamespace(createMeshCalculator=lambda: types.SimpleNamespace(setQuality=lambda q: True, calculate=self._mesh))

    def _mesh(self):
        BRepMesh_IncrementalMesh(self.shape, 0.002, False, 0.3, False)
        out = []
        for f in self._shapes:
            where = TopLoc_Location()
            mesh = BRep_Tool.Triangulation_s(f, where)
            for i in range(1, mesh.NbNodes() + 1) if mesh else ():
                q = mesh.Node(i).Transformed(where.Transformation())
                out += [q.X(), q.Y(), q.Z()]
        return types.SimpleNamespace(nodeCoordinatesAsDouble=out)

    def pointContainment(self, p):
        return 0 if BRepClass3d_SolidClassifier(self.shape, gp_Pnt(p.x, p.y, p.z), 1e-7).State() == TopAbs_IN else 2


def rod(dia, z0, z1, dia1=None):
    """A cylinder in mm from z0 up to z1, or a cone when the diameter at z1 differs."""
    return _cone(dia / 20, z0 / 10, (dia if dia1 is None else dia1) / 20, z1 / 10)


def _cone(r0, z0, r1, z1):
    if z1 < z0:
        r0, z0, r1, z1 = r1, z1, r0, z0
    ax = gp_Ax2(gp_Pnt(0, 0, z0), gp_Dir(0, 0, 1))
    if abs(r0 - r1) < 1e-9:
        return BRepPrimAPI_MakeCylinder(ax, r0, z1 - z0).Shape()
    return BRepPrimAPI_MakeCone(ax, r0, r1, z1 - z0).Shape()


def box(x, y, z0, z1, turn=0.0, at=0.0):
    """A block x by y mm round the z axis, turned about it, its middle moved `at` mm along its own x."""
    shape = BRepPrimAPI_MakeBox(gp_Pnt((at - x / 2) / 10, -y / 20, z0 / 10), gp_Pnt((at + x / 2) / 10, y / 20, z1 / 10)).Shape()
    trsf = gp_Trsf()
    trsf.SetRotation(gp_Ax1(gp_Pnt(0, 0, 0), gp_Dir(0, 0, 1)), math.radians(turn))
    return BRepBuilderAPI_Transform(shape, trsf, True).Shape()


def common(a, *more):
    for b in more:
        a = BRepAlgoAPI_Common(a, b).Shape()
    return a


def join(a, *more):
    for b in more:
        a = BRepAlgoAPI_Fuse(a, b).Shape()
    return a


def cut(a, *more):
    for b in more:
        a = BRepAlgoAPI_Cut(a, b).Shape()
    return a


def hexagon(across, z0, z1):
    return common(*[box(across * 3, across, z0, z1, turn) for turn in (0, 60, 120)])


def tilted(shape, degrees=37.0, move=(3.0, -2.0, 5.0)):
    turn, shift = gp_Trsf(), gp_Trsf()
    turn.SetRotation(gp_Ax1(gp_Pnt(0, 0, 0), gp_Dir(1, 2, 0.5)), math.radians(degrees))
    shift.SetTranslation(gp_Vec(*move))
    return BRepBuilderAPI_Transform(shape, shift.Multiplied(turn), True).Shape()


def solid(shape, name='Body1'):
    tidy = ShapeUpgrade_UnifySameDomain(shape, True, True, False)
    tidy.Build()
    return Solid(tidy.Shape(), name)


class _Shape:
    def __init__(self, shape):
        self.shape = shape


class Maker:
    """The TemporaryBRepManager calls of SRFastener/fastener_geom.py."""

    def createCylinderOrCone(self, a, r0, b, r1):
        return _Shape(_cone(max(r0, 0.0), a.z, max(r1, 0.0), b.z))

    def createSphere(self, at, radius):
        # A hair smaller, its seam turned: OCP loses a dome that only just touches the flats of a cap nut.
        turned = gp_Ax2(gp_Pnt(at.x, at.y, at.z), gp_Dir(0, 0, 1), gp_Dir(math.cos(0.3), math.sin(0.3), 0))
        return _Shape(BRepPrimAPI_MakeSphere(turned, radius * 0.9995).Shape())

    def createBox(self, b):
        c, x, _y, lx, ly, lz = b
        turn = math.degrees(math.atan2(x.y, x.x))
        moved = gp_Trsf()
        moved.SetTranslation(gp_Vec(c.x, c.y, 0.0))
        return _Shape(BRepBuilderAPI_Transform(box(lx * 10, ly * 10, (c.z - lz / 2) * 10, (c.z + lz / 2) * 10, turn), moved, True).Shape())

    def booleanOperation(self, body, tool, kind):
        body.shape = {'join': join, 'cut': cut, 'common': common}[kind](body.shape, tool.shape)


def sr_geometry(monkeypatch):
    """SRFastener/fastener_geom.py working on `Maker`."""
    core = types.SimpleNamespace(Point3D=types.SimpleNamespace(create=P), Vector3D=types.SimpleNamespace(create=P),
                                 OrientedBoundingBox3D=types.SimpleNamespace(create=lambda *a: a))
    fusion = types.SimpleNamespace(TemporaryBRepManager=types.SimpleNamespace(get=Maker), BooleanTypes=types.SimpleNamespace(
        UnionBooleanType='join', DifferenceBooleanType='cut', IntersectionBooleanType='common'))
    adsk = types.ModuleType('adsk')
    adsk.core, adsk.fusion = core, fusion
    for name, module in (('adsk', adsk), ('adsk.core', core), ('adsk.fusion', fusion)):
        monkeypatch.setitem(sys.modules, name, module)
    monkeypatch.delitem(sys.modules, 'SRFastener.fastener_geom', raising=False)
    package = types.ModuleType('SRFastener')
    import os
    package.__path__ = [os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), 'SRFastener')]
    monkeypatch.setitem(sys.modules, 'SRFastener', package)
    geometry = importlib.import_module('SRFastener.fastener_geom')
    monkeypatch.setitem(sys.modules, 'SRFastener.fastener_geom', geometry)
    return geometry
