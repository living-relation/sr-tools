"""A text engraved in a bent part is called out on its flat pattern too, and its letters get no sizes there (handbuilt-cad DRAWING-RULES 50d,
ADR-397; Dan 2027-01-01: "Anything with engraved text gets it. No color required")."""
import pytest

pytest.importorskip('OCP')

from OCP.BRepAlgoAPI import BRepAlgoAPI_Cut  # noqa: E402
from OCP.BRepPrimAPI import BRepPrimAPI_MakeCylinder  # noqa: E402
from OCP.gp import gp_Ax2, gp_Dir, gp_Pnt  # noqa: E402

import bent_parts as B  # noqa: E402
import generate_sheet  # noqa: E402
from sheet2d import flatsheet as FS  # noqa: E402
from sheet2d import partdims  # noqa: E402
from sheet2d import sheetmetal as SM  # noqa: E402
from sheet2d.commands import execute  # noqa: E402
from test_flat_pockets import HOLES, _here, _words  # noqa: E402
from test_formed_views import D, bare  # noqa: E402
from test_unfold import _facts  # noqa: E402
from vieweng.unfold import unfold  # noqa: E402

DEEP = .4


def letters(z):
    """"LO", 10 high from y = 14, L at x 24 to 30 and O at x 33 to 43, in a plate whose top is at z."""
    rod = lambda r: BRepPrimAPI_MakeCylinder(gp_Ax2(gp_Pnt(38, 19, z - DEEP), gp_Dir(0, 0, 1)), r, 3).Shape()
    return [B.join(B.box(24, 14, z - DEEP, 2, 10, 3), B.box(24, 14, z - DEEP, 6, 2, 3)), BRepAlgoAPI_Cut(rod(5), rod(3)).Shape()]


def said(z, **more):
    return dict({'text': 'LO', 'box': [24, 14, z - DEEP, 43, 24, z], 'toward': [0, 0, 1], 'depth': DEEP, 'raised': False, 'font': 'ARIAL', 'size': 14.0,
                 'line': [[24, 14, z], [43, 14, z]]}, **more)


BOXES = [[24, 14, B.T - DEEP, 30, 24, B.T], [33, 14, B.T - DEEP, 43, 24, B.T]]
PART = lambda: B.cut(B.strip([80, 90, 40]), *letters(B.T), *HOLES)


def drawn(tmp_path, text, boxes=BOXES, part=None):
    doc, step = bare(tmp_path, part or PART())
    doc['properties'].update(letters=boxes, texts=[text])
    doc = generate_sheet.place_sheet_metal(doc, _facts(None), step)
    doc = generate_sheet.place_part_dimensions(doc, step)
    return execute(doc, 'sheet_metal', {'key': 'cut', 'value': 'laser'})['document']


def test_the_letters_lie_on_the_blank_with_the_middle_of_an_o():
    got, plain = unfold(PART(), B.K, texts=[said(B.T)], letters=BOXES), unfold(B.cut(B.strip([80, 90, 40]), *HOLES), B.K)
    assert got['warnings'] == [] and got['odd'] == [] and len(got['loops']) == len(plain['loops'])
    assert sorted(len(q['letter']) for q in got['pockets']) == [0, 1] and all(q['near'] and q['depth'] == pytest.approx(DEEP) for q in got['pockets'])
    (text,) = got['texts']
    assert text['near'] and text['line'] == [[pytest.approx(24), pytest.approx(14)], [pytest.approx(43), pytest.approx(14)]]


def test_the_flat_pattern_calls_the_text_out_over_its_line_and_sizes_no_letter(tmp_path):
    doc = drawn(tmp_path, said(B.T))
    words, st = _here(_words(doc), 'flat'), SM.state(doc['properties'])
    assert 'TEXT "LO" 0.4 DEEP' in words and 'FONT: ARIAL, SIZE 14' in words and '⌀10' not in words and '↧' not in words and '⌀6' not in words
    assert st['other'] is None and len(st['blank']['holes']) == 4 and not st['blank']['cuts'] and len(st['blank']['cutouts']) == 4 + 3
    across, up = FS.ordinate_rows(st, 1.0)
    at = lambda rows: {round(r['v'], 1) for r in rows}
    assert 24.0 in at(across) and 14.0 in at(up) and not {26.0, 30.0, 33.0, 43.0} & at(across) and not {16.0, 24.0} & at(up)
    d = D(doc)
    assert not [u for u in partdims.unsaid_texts(d, partdims._all_parts(d))]


def test_font_and_size_are_left_out_where_fusion_gives_none(tmp_path):
    bare_text = {k: v for k, v in said(B.T).items() if k not in ('font', 'size')}
    words = _here(_words(drawn(tmp_path, bare_text)), 'flat')
    assert 'TEXT "LO" 0.4 DEEP' in words and 'FONT' not in words and 'SIZE 1' not in words


def test_a_text_in_the_other_face_is_on_the_view_of_that_face(tmp_path):
    from test_hole_steps import turned
    part, low = turned(PART(), (1, 0, 0), 180), -B.T
    flip = lambda b: [b[0], -b[4], -b[5], b[3], -b[1], -b[2]]
    text = said(B.T, toward=[0, 0, -1], box=flip(said(B.T)['box']), line=[[24, -24, low], [43, -24, low]])
    st = SM.state(drawn(tmp_path, text, [flip(b) for b in BOXES], part)['properties'])
    assert st['texts'] == [] and len(st['other']['texts']) == 1 and not st['other']['blank']['cuts'] and not st['blank']['cuts']


def test_an_o_gets_no_center_mark(tmp_path):
    from sheet2d.viewsheet import center_marks
    st = SM.state(drawn(tmp_path, said(B.T))['properties'])
    assert len(center_marks(FS._lines(st), 1.0)) == 4
