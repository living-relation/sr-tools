"""No balloon's leader runs across the exploded view: each balloon is on its own part's side (ADR-358). Full run in Fusion, 2026-12-27: on five
of five assemblies two balloons had traded places over the whole view to get a bend, and a new sheet scale left some on the border."""
import json
import math
import os
import shutil
import subprocess

import pytest

pytest.importorskip('OCP')

from OCP.BRepPrimAPI import BRepPrimAPI_MakeCylinder  # noqa: E402
from OCP.gp import gp_Ax2, gp_Dir, gp_Pnt  # noqa: E402

from test_exploded_views import _box  # noqa: E402
from thread_parts import write_tree  # noqa: E402

pytestmark = pytest.mark.skipif(not shutil.which('node'), reason='needs Node')


def _rod(x, y, z, r, h):
    return BRepPrimAPI_MakeCylinder(gp_Ax2(gp_Pnt(x, y, z), gp_Dir(0, 0, 1)), r, h).Shape()


STACK = [('Base', _box(0, 0, 0, 200, 120, 10)), ('Block A', _box(10, 10, 10, 60, 60, 50)), ('Block B', _box(80, 10, 10, 130, 60, 40)),
         ('Block C', _box(140, 70, 10, 190, 110, 60)), ('Lid', _box(0, 0, 60, 200, 120, 66)), ('Knob', _rod(100, 60, 66, 12, 20)),
         ('Pin 1', _rod(30, 30, 50, 4, 14)), ('Pin 2', _rod(165, 90, 50, 4, 20))]
TOWER = [('Foot', _box(-40, -40, 0, 40, 40, 10)), ('Tube', _box(-20, -20, 10, 20, 20, 300)), ('Head', _box(-30, -30, 300, 30, 30, 320)),
         ('Arm', _box(30, -10, 300, 200, 10, 320)), ('Hook', _box(180, -8, 260, 196, 8, 300)), ('Cap', _rod(0, 0, 320, 15, 10)),
         ('Gusset', _box(20, -5, 10, 40, 5, 60))]


def _exploded(tmp_path, tree):
    from drawing_editor.explode_panel import planner_path
    from drawing_editor.first_explode import WANTED
    from drawing_editor.session import Session
    from sheet2d.commands import execute
    from sheet2d.viewsheet import build_step_sheet, parts_list_room
    step = str(tmp_path / 'm.step')
    write_tree(step, tree)
    rows = [{'component_name': n, 'description': n.upper(), 'part_number': 'PRT-%04d' % (i + 1), 'qty': 1} for i, (n, _s) in enumerate(tree)]
    doc, _report = build_step_sheet(step, 'T', units='mm', keep=parts_list_room(rows))
    doc = execute(doc, 'bom_from_components', {'sheet': 's1', 'components': rows, 'anchor': 'above_title'})['document']
    doc['properties'].update({WANTED: True, 'tol_block': 'mill_metal'})      # picked: the parts do not say how they are made (ADR-395)
    ses = Session(doc, step=step)
    ses.explode.start(wait=True)
    none, ones, plan = (tmp_path / n for n in ('none.json', 'ones.json', 'plan.json'))
    none.write_text('[]')
    ones.write_text(json.dumps(ses.explode.pieces()))
    runner = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), 'dev', 'explode_plan.cjs')
    subprocess.run(['node', runner, planner_path(), ses.explode.copy['glb'], str(plan), str(none), str(ones)], check=True, capture_output=True)
    ses.command('explode_plan', {'plan': json.loads(plan.read_text())})
    return ses


def _far(ses):
    """How many mm each leader runs inside the view's outline over the least its part needs."""
    from sheet2d.callouts import inside, path_of
    from sheet2d.commands import _view_outline
    from sheet2d.model import DrawingDocument
    from sheet2d.partpick import balloon_tip
    doc = DrawingDocument.from_dict(ses.doc)
    sheet = doc.sheets[1]
    outline = _view_outline(doc, sheet, next(e for e in sheet['elements'] if e['type'] == 'view'))
    out = {}
    for b in sheet['elements']:
        if b['type'] == 'balloon':
            ax, ay = balloon_tip(doc, b)
            ways = [(ax + 300 * math.cos(a * math.pi / 36), ay + 300 * math.sin(a * math.pi / 36), ax, ay) for a in range(72)]
            out[b['bom_key']] = inside(path_of((b['x'], b['y'], ax, ay)), outline) - min(inside(path_of(w), outline) for w in ways)
    return out


@pytest.mark.parametrize('tree', [STACK, TOWER], ids=['stack', 'tower'])
def test_no_leader_crosses_the_exploded_view_also_after_a_new_sheet_scale(tmp_path, monkeypatch, tree):
    from sheet2d.callouts import FAR_SIDE
    monkeypatch.setenv('SRDP_CACHE', str(tmp_path / 'c'))
    ses = _exploded(tmp_path, tree)
    first = _far(ses)
    assert len(first) >= 5 and max(first.values()) < FAR_SIDE and ses.scene()['sheet_checks'] == []
    scale = next(e for e in ses.doc['sheets'][1]['elements'] if e['type'] == 'view').get('scale') or '1:2'
    for text in ('1:10', scale):            # small, then as large as the sheet holds
        ses.command('set_sheet_scale', {'sheet': ses.doc['sheets'][1]['id'], 'scale': text})
        assert max(_far(ses).values()) < FAR_SIDE
        assert [c['text'] for c in ses.scene()['sheet_checks'] if 'alloon' in c['text']] == []
