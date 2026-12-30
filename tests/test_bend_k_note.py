"""ADR-371: Checks says when the bends between two edges could use up the tolerance block if the K factor is a little off.

The K factor lives in Fusion's sheet metal rule and nowhere else; the flat pattern and the shop file are made with it. The line reads
the tolerance from the block in force, so a block with other values needs no change here. It is a line in Checks and never stops a save."""
import math
import os
import sys

import pytest

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

import sheet_metal_sample as S  # noqa: E402
from sheet2d import bendplaces as BP  # noqa: E402
from sheet2d import gauges as G  # noqa: E402
from sheet2d import sheetmetal as SM  # noqa: E402
from sheet2d.commands import execute  # noqa: E402
from sheet2d.model import DrawingDocument, document_warnings  # noqa: E402

IN = 25.4


def strip(bends, t_in, units='in', angle=90.0):
    """A drawing of a strip with `bends` bends across it, one after the other, in sheet t_in thick."""
    long, wide = (bends + 1) * 2 * IN, 2 * IN
    facts = S.facts()
    facts.update(thickness=t_in * IN, radius=t_in * IN, radii=[t_in * IN], k=0.44)
    facts['flat'] = {'loops': [{'outer': True, 'edges': S.lines([(0, 0), (long, 0), (long, wide), (0, wide)])}],
                     'bends': [{'p0': [(i + 1) * 2 * IN, 0], 'p1': [(i + 1) * 2 * IN, wide], 'up': i % 2 == 0, 'angle': angle}
                               for i in range(bends)]}
    return execute(S.drawing(units=units), 'sheet_metal', {'facts': facts})['document']


def line(doc):
    return next((w for w in document_warnings(DrawingDocument.from_dict(doc)) if 'K factor off by' in w), None)


def test_two_bends_stay_quiet_and_three_speak_up():
    """1/8 in sheet, 90 degree bends, .XX at +-.02 (ADR-390): one bend takes a K off by .10, three are used up at .04."""
    assert line(strip(1, .125)) is None and line(strip(2, .125)) is None
    said = line(strip(3, .125))
    assert said.startswith('sheet metal: 3 bends lie between two edges of the part. A K factor off by .04 moves those edges apart by more '
                           'than the \u00b1.02 of the tolerance block.')
    assert 'Sheet Metal tab, Modify, Sheet Metal Rules Library' in said             # where the engineer changes K
    assert line(strip(2, .25)) and line(strip(1, .5)).startswith('sheet metal: 1 bend lies ')
    assert line(S.drawing()) is None                                                # the 16 GA sample: two bends between its edges


def test_it_is_a_line_in_checks_and_never_stops_a_save():
    from drawing_editor.session import Session
    doc = strip(6, .125)
    assert line(doc) and not any('K factor' in p for p in SM.release_problems(doc['properties']))
    said, = [t for t in Session(doc).part_checks() if 'K factor' in t]
    assert said.startswith('Sheet metal; 6 bends lie between two edges') and ':' not in said     # a colon reads as a part's name there
    assert not any('K factor' in t for t in Session(strip(1, .125)).part_checks())


def test_the_tolerance_is_read_from_the_block_in_force():
    """The drawing's own rows count the moment they are set; no value of a block is written into the check."""
    doc = strip(4, .125)
    wide = execute(doc, 'set_tolerance_tiers', {'tiers': [{'decimals': 1, 'value': .2}, {'decimals': 2, 'value': .1}, {'decimals': 3, 'value': .02}]})['document']
    assert line(wide) is None
    tight = execute(strip(2, .125), 'set_tolerance_tiers', {'tiers': [{'decimals': 2, 'value': .01}]})['document']
    assert '2 bends lie' in line(tight) and 'off by .03 ' in line(tight) and '\u00b1.01 of' in line(tight)
    assert '\u00b10.5 of' in line(strip(4, .125, units='mm'))                         # a millimetre drawing reads its own row


def test_the_limit_is_our_pick_in_one_place(monkeypatch):
    assert G.K_SPREAD == 0.05
    monkeypatch.setattr(G, 'K_SPREAD', 0.03)
    assert line(strip(3, .125)) is None and line(strip(6, .125))


def test_a_flatter_bend_counts_for_less():
    st = [SM.state(strip(4, .125, angle=a)['properties']) for a in (90.0, 45.0)]
    (n, full), (_n, half) = (BP.k_reach(s) for s in st)
    assert n == 4 and full == pytest.approx(4 * math.pi / 2 * .125 * IN) and half == pytest.approx(full / 2)


def test_flanges_on_two_sides_count_only_the_bends_between():
    """The sample bracket: two side flanges and a back tab. No two edges have more than two bends between them."""
    n, reach = BP.k_reach(SM.state(S.drawing()['properties']))
    assert n == 2 and reach == pytest.approx(2 * math.pi / 2 * S.T)


pytest.importorskip('OCP')
pytest.importorskip('vtk')
import bent_parts as B  # noqa: E402


@pytest.mark.parametrize('shape', ['hat', 'tray'])
def test_against_the_same_part_unfolded_with_another_k_factor(tmp_path, shape):
    """What the check says a K off by .05 does is what the unfolded blank does: a strip with four bends, and a plate with three flanges."""
    from test_unfold import _step
    from vieweng.unfold import unfold_step
    step = _step(tmp_path, B.strip([30, 90, 30, -90, 30, -90, 30, 90, 30]) if shape == 'hat' else B.tray())
    (bends, one), (_b, other) = (SM.placed_flat(unfold_step(step, k)['flat']) for k in (0.40, 0.45))
    n, reach = BP.k_reach({'blank': one, 'bends': bends, 't_mm': B.T, 'k': 0.40, 'radius': B.R})
    pairs = list(zip(one['poly'], other['poly']))
    moved = max(math.dist((b[0] - d[0], b[1] - d[1]), (a[0] - c[0], a[1] - c[1])) for a, b in pairs for c, d in pairs)
    assert moved == pytest.approx(reach * 0.05, abs=2e-3) and n == (4 if shape == 'hat' else 2)


def test_from_a_bent_model_to_the_checks_tab(tmp_path):
    """3 mm sheet, no flat pattern in Fusion: the blank is worked out from the bent model, and Checks reads the bends from it."""
    from drawing_editor.session import Session
    from test_unfold import _facts, _step

    def checks(segs, name):
        doc = execute(None, 'add_sheet', {'id': 's1'})['document']
        doc = execute(doc, 'set_drawing_units', {'units': 'mm', 'source': 'fusion'})['document']
        facts = _facts(thickness=3.0, radius=3.0, radii=[3.0])
        doc = execute(doc, 'sheet_metal', {'facts': facts, 'step': _step(tmp_path, B.strip(segs, t=3.0, r=3.0), name)})['document']
        doc = execute(doc, 'sheet_metal', {'key': 'cut', 'value': 'laser'})['document']
        return [t for t in Session(doc).part_checks() if 'K factor' in t]
    assert checks([40, 90, 40], 'one.step') == []
    said, = checks([40, 90, 40, -90, 40, -90, 40, 90, 40], 'four.step')
    assert said.startswith('Sheet metal; 4 bends lie between two edges of the part. A K factor off by .03 moves those edges apart by more than the \u00b10.5 of')
