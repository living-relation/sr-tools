"""Test assemblies with a circuit board: a 100 x 60 x 1.6 board with 4 screw holes, a via, 40 small parts, a tall part, a chip, a plug at
its edge and a connector in the middle. Needs OCP."""


def box(x, y, z, w, d, h):
    """A box standing on height z, its middle at (x, y)."""
    from OCP.BRepPrimAPI import BRepPrimAPI_MakeBox
    from OCP.gp import gp_Pnt
    return BRepPrimAPI_MakeBox(gp_Pnt(x - w / 2, y - d / 2, z), float(w), float(d), float(h)).Shape()


def cut(shape, *tools):
    from OCP.BRepAlgoAPI import BRepAlgoAPI_Cut
    for t in tools:
        shape = BRepAlgoAPI_Cut(shape, t).Shape()
    return shape


def hole(x, y, r, z=-1.0, h=5.0):
    from OCP.BRepPrimAPI import BRepPrimAPI_MakeCylinder
    from OCP.gp import gp_Ax2, gp_Dir, gp_Pnt
    return BRepPrimAPI_MakeCylinder(gp_Ax2(gp_Pnt(x, y, z), gp_Dir(0, 0, 1)), r, h).Shape()


def moved(shape, dx=0.0, dy=0.0, dz=0.0, turn=0.0):
    from OCP.TopLoc import TopLoc_Location
    from OCP.gp import gp_Ax1, gp_Dir, gp_Pnt, gp_Trsf, gp_Vec
    a, b = gp_Trsf(), gp_Trsf()
    a.SetRotation(gp_Ax1(gp_Pnt(0, 0, 0), gp_Dir(1, 0.3, 0.2)), turn)
    b.SetTranslation(gp_Vec(dx, dy, dz))
    return shape.Moved(TopLoc_Location(b.Multiplied(a)))


def parts(notch=False, extra=()):
    """[(name, shape)]"""
    board = cut(box(0, 0, 0, 100, 60, 1.6), *([hole(x, y, 1.6) for x in (-45, 45) for y in (-25, 25)] + [hole(0, 20, 0.3)]))
    if notch:
        board = cut(board, box(25, 15, -1, 50.5, 30.5, 5))
    small = [('R%d' % i, box(-38 + 4 * (i % 20), -14 - 4 * (i // 20), 1.6, 1.6, 0.8, 0.5)) for i in range(40)]
    return [('Board', board)] + small + [('K1', box(-20, 5, 1.6, 15, 15, 16)), ('U1', box(10, 0, 1.6, 10, 10, 1.4)),
                                         ('PLUG', box(48, -10, 1.6, 9, 10, 6)), ('J7', box(-20, 20, 1.6, 12, 5, 8))] + list(extra)


def write(path, *rows):
    """rows: (name, shape or [(name, shape), ...]) beside a base plate under the board."""
    from thread_parts import write_tree
    write_tree(path, [('Base', box(0, 0, -20, 130, 90, 8))] + list(rows))
    return path
