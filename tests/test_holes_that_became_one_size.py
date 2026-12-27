"""Two holes that become the same size share one callout after Rebuild (work Fusion, 2026-12-27): each kept its own, both saying
"2X ⌀8 THRU", which reads as four holes, and Checks said nothing."""
import pytest

from sheet2d.annotate import hole_callout_lines
from sheet2d.commands import execute


def _plate(path, *radii):
    """A 60 x 40 x 6 plate seen flat from the front, holes along its middle."""
    pytest.importorskip('OCP')
    pytest.importorskip('vtk')
    from OCP.BRepAlgoAPI import BRepAlgoAPI_Cut
    from OCP.BRepPrimAPI import BRepPrimAPI_MakeBox, BRepPrimAPI_MakeCylinder
    from OCP.STEPControl import STEPControl_AsIs, STEPControl_Writer
    from OCP.gp import gp_Ax2, gp_Dir, gp_Pnt
    shape = BRepPrimAPI_MakeBox(gp_Pnt(0, 0, 0), gp_Pnt(60, 6, 40)).Shape()
    for i, r in enumerate(radii):
        shape = BRepAlgoAPI_Cut(shape, BRepPrimAPI_MakeCylinder(gp_Ax2(gp_Pnt(12 + 18 * i, -1, 20), gp_Dir(0, 1, 0)), r, 8.0).Shape()).Shape()
    writer = STEPControl_Writer()
    writer.Transfer(shape, STEPControl_AsIs)
    assert writer.Write(str(path)) == 1
    return str(path)


def _holes(doc):
    return [e for s in doc['sheets'] for e in s['elements'] if e['type'] == 'hole']


def _notes(doc):
    return sorted(line for e in _holes(doc) for line in hole_callout_lines(e, doc['properties']))


@pytest.fixture
def drawn(tmp_path, monkeypatch):
    """drawn(*radii): a drawing of the plate with a callout for each size; after(doc, *radii): the model changed, views updated."""
    from sheet2d.viewsheet import build_step_sheet
    monkeypatch.setenv('SRDP_CACHE', str(tmp_path / 'cache'))

    def make(*radii):
        doc = build_step_sheet(_plate(tmp_path / 'a.step', *radii), 'PLATE')[0]
        doc = doc if isinstance(doc, dict) else doc.to_dict()
        sheet = doc['sheets'][0]
        front = next(e for e in sheet['elements'] if e['type'] == 'view' and str(e.get('geom')).endswith('front'))
        across = front['w'] / 60.0
        for i, r in enumerate(radii):
            x = front['x'] + (12 + 18 * i) * across
            y = front['y'] + front['h'] / 2.0
            doc = execute(doc, 'smart_dimension', {'sheet': sheet['id'], 'picks': [{'x': x + r * across, 'y': y}],
                                                   'at': {'x': x + 5, 'y': front['y'] + front['h'] + 12 + 6 * i},
                                                   'step': str(tmp_path / 'a.step')})['document']
        return doc
    return make, lambda doc, *radii: execute(doc, 'update_views', {'step': _plate(tmp_path / 'b.step', *radii)})['document']


def test_two_holes_that_became_one_size_share_one_callout(drawn):
    make, after = drawn
    doc = make(3.0, 4.0)
    assert _notes(doc) == ['⌀6 THRU', '⌀8 THRU']
    stays = next(e['id'] for e in _holes(doc) if e['dia'] == 8.0)
    doc = after(doc, 4.0, 4.0)
    assert _notes(doc) == ['2X ⌀8 THRU'] and [e['id'] for e in _holes(doc)] == [stays]


def test_two_holes_that_both_changed_share_one_callout(drawn):
    make, after = drawn
    assert _notes(after(make(3.0, 4.0), 5.0, 5.0)) == ['2X ⌀10 THRU']


def test_a_callout_with_a_tolerance_the_engineer_typed_stays(drawn):
    make, after = drawn
    doc = make(3.0, 4.0)
    next(e for e in _holes(doc) if e['dia'] == 6.0)['below'] = 'REAM'
    doc = after(doc, 4.0, 4.0)
    assert any('REAM' in line for line in _notes(doc))


def test_other_sizes_keep_their_own(drawn):
    make, after = drawn
    assert _notes(after(make(3.0, 4.0), 3.5, 4.0)) == ['⌀7 THRU', '⌀8 THRU']
