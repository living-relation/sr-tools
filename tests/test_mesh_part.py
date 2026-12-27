"""A scan or a mesh gets no part drawing; a real model always does (ADR-362, handbuilt-cad DRAWING-RULES 16d)."""
import json
import math
import types

import numpy as np
import pytest

pytest.importorskip('OCP')

import bent_parts as B  # noqa: E402
import thread_parts as tp  # noqa: E402
from vieweng import scanbody  # noqa: E402


def solid(points, faces):
    """A body of flat faces, each given by the numbers of its corners."""
    from OCP.BRepBuilderAPI import BRepBuilderAPI_MakeFace, BRepBuilderAPI_MakePolygon, BRepBuilderAPI_MakeSolid, BRepBuilderAPI_Sewing
    from OCP.TopoDS import TopoDS
    from OCP.gp import gp_Pnt
    sew = BRepBuilderAPI_Sewing(1e-6)
    for face in faces:
        wire = BRepBuilderAPI_MakePolygon()
        for i in face:
            wire.Add(gp_Pnt(*map(float, points[i])))
        wire.Close()
        sew.Add(BRepBuilderAPI_MakeFace(wire.Wire()).Face())
    sew.Perform()
    shell = getattr(TopoDS, 'Shell_s', None) or TopoDS.Shell
    return BRepBuilderAPI_MakeSolid(shell(sew.SewedShape())).Solid()


def scan(rings=8, sides=16, r=20.0):
    """A ball as a scan gives it: triangles only."""
    pts = [(0, 0, r)] + [(r * math.sin(math.pi * i / rings) * math.cos(2 * math.pi * k / sides), r * math.sin(math.pi * i / rings) * math.sin(2 * math.pi * k / sides),
                          r * math.cos(math.pi * i / rings)) for i in range(1, rings) for k in range(sides)] + [(0, 0, -r)]
    at = lambda i, k: 1 + (i - 1) * sides + k % sides
    out = [(0, at(1, k), at(1, k + 1)) for k in range(sides)] + [(len(pts) - 1, at(rings - 1, k + 1), at(rings - 1, k)) for k in range(sides)]
    for i in range(1, rings - 1):
        for k in range(sides):
            out += [(at(i, k), at(i + 1, k), at(i + 1, k + 1)), (at(i, k), at(i + 1, k + 1), at(i, k + 1))]
    return solid(pts, out)


def die():
    """20 sides, all triangles, each edge sharp: a design, not a scan."""
    from itertools import combinations
    g = (1 + 5 ** .5) / 2
    p = np.array([v for a in (-1, 1) for b in (-g, g) for v in ((0, a, b), (a, b, 0), (b, 0, a))], float)
    near = lambda i, j: abs(np.linalg.norm(p[i] - p[j]) - 2) < 1e-6
    return solid(p * 10, [t for t in combinations(range(12), 3) if near(t[0], t[1]) and near(t[1], t[2]) and near(t[0], t[2])])


def test_a_scan_is_told_from_a_design():
    ball = scan()
    assert scanbody.triangles_of(ball) == 16 * 2 + 6 * 32
    assert scanbody.triangles_of(die()) == 0
    assert scanbody.triangles_of(B.box(0, 0, 0, 10, 20, 30)) == 0
    from OCP.BRepPrimAPI import BRepPrimAPI_MakeSphere
    assert scanbody.triangles_of(BRepPrimAPI_MakeSphere(20.0).Shape()) == 0


def test_no_drawing_is_made_of_a_scan_and_the_message_says_what_to_do(tmp_path, monkeypatch):
    import generate_sheet
    step = str(tmp_path / 'scan.step')
    tp.write_step(step, [(scan(), 'HANDLE')])
    with pytest.raises(scanbody.ScanPart) as stop:
        scanbody.refuse(step, 'HANDLE')
    assert 'HANDLE' in str(stop.value) and 'Rebuild it as a real model in Fusion first' in str(stop.value)
    folder = tmp_path / 'read'
    folder.mkdir()
    (folder / 'occurrences.json').write_text(json.dumps({'document': 'HANDLE', 'length_units': 'mm'}), encoding='utf-8')
    monkeypatch.setattr(generate_sheet, 'view_step', lambda _d: step)
    monkeypatch.setattr(generate_sheet, 'model_bom_rows', lambda *_a: [])
    with pytest.raises(scanbody.ScanPart):
        generate_sheet.build_drawing(str(folder))
    said = []
    monkeypatch.setattr(generate_sheet.waitpage, 'WaitPage', lambda: types.SimpleNamespace(fail=said.append))
    monkeypatch.setattr(generate_sheet, 'generate', lambda *_a, **_k: scanbody.refuse(step, 'HANDLE'))
    with pytest.raises(scanbody.ScanPart):
        generate_sheet.main(['x', str(folder)])
    assert said == [str(stop.value)]        # and not "click SR Drawing again"


def test_a_design_that_holds_only_a_mesh_is_known():
    import lifecycle_fusion as lf
    def design(bodies, meshes):
        n = lambda k: types.SimpleNamespace(count=k)
        root = types.SimpleNamespace(id='r', bRepBodies=n(bodies), meshBodies=n(meshes), allOccurrences=types.SimpleNamespace(count=0))
        return types.SimpleNamespace(rootComponent=root)
    assert lf.only_mesh(design(0, 1)) and not lf.only_mesh(design(1, 1)) and not lf.only_mesh(design(0, 0))
