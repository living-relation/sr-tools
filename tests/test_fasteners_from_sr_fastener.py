"""ADR-347: a fastener SR Fastener has must come from SR Fastener. Real solids (tests/fastener_solids.py), the real catalog."""
import types

import pytest

pytest.importorskip('OCP')

import fastener_read  # noqa: E402
import fastener_shape  # noqa: E402
import fastener_solids as fs  # noqa: E402
import drawing_job  # noqa: E402
from fastener_solids import box, common, cut, hexagon, join, rod, solid, tilted  # noqa: E402
from srdp_lifecycle import bom_list, flow, part_numbers, preflight, sr_fasteners  # noqa: E402

BLOCK, OTHER, LOOK = sr_fasteners.BLOCK, sr_fasteners.OTHER, sr_fasteners.LOOK


def _judge(shape, name='', **rec):
    return sr_fasteners.judge(dict({'name': name}, **rec), fastener_shape.measure(solid(tilted(shape)), fs.P))


def _level(shape, name='', **rec):
    got = _judge(shape, name, **rec)
    return got and got['level']


# ---------- shapes as a vendor's CAD file has them, in mm ----------

def _socket(across, deep, top):
    """A hex socket with the cone of its drill below it."""
    return join(hexagon(across, top - deep, top + 1), rod(0.02, top - deep - 0.25 * across, top - deep, across * 0.98))


def _threads(d, minor, pitch, low, high):
    """Rings cut into a shank, as a modeled thread leaves it."""
    out, z = [], low
    while z + pitch < high:
        ring = cut(rod(d + 1, z, z + 0.6 * pitch), rod(minor, z - 1, z + pitch))
        out.append(ring)
        z += pitch
    return out


def cap_screw(d=6.0, long=16.0, head=10.0, high=6.0, key=5.0, threads=False, socket=True):
    body = join(rod(head, 0, high - 0.5), rod(head, high - 0.5, high, head - 1.0), rod(d, -long + 0.7, 0), rod(d - 1.4, -long, -long + 0.7, d),
                rod(d, -0.25, 0, d + 0.5))
    if threads:
        body = cut(body, *_threads(d, 0.82 * d, 1.0, -long + 1, -2))
    return cut(body, _socket(key, 0.5 * high, high)) if socket else body


def hex_bolt(across=10.0, high=4.0, d=6.0, long=20.0):
    head = common(hexagon(across, 0, high), join(rod(across * 1.1547, 0, high - 0.6), rod(across * 1.1547, high - 0.6, high, across * 0.95)))
    return join(head, rod(d, -long + 0.8, 0), rod(d - 1.5, -long, -long + 0.8, d))


def hex_nut(across=10.0, high=5.2, bore=5.0, d=6.0):
    corner = across * 1.1547
    body = common(hexagon(across, 0, high), join(rod(across * 0.95, 0, 0.5, corner), rod(corner, 0.5, high - 0.5), rod(corner, high - 0.5, high, across * 0.95)))
    return cut(body, rod(bore, -1, high + 1), rod(d + 0.3, -0.01, 0.6, bore), rod(bore, high - 0.6, high + 0.01, d + 0.3))


def ring(inside, outside, high):
    return cut(rod(outside, 0, high), rod(inside, -1, high + 1))


@pytest.mark.parametrize('shape, name, use', [
    (cap_screw(), 'Body1', 'Socket Head Screw, M6 x 1, 16 mm long'),
    (cap_screw(threads=True), '91290A320_ALLOY STEEL SHCS', 'Socket Head Screw, M6 x 1, 16 mm long'),
    (cap_screw(socket=False), 'Socket Head Cap Screw M6x16', 'Socket Head Screw, M6 x 1, 16 mm long'),
    (cap_screw(5, 10, 8.5, 5, 4), 'SSH-M5-0.8 x 10', 'Socket Head Screw, M5 x 0.8, 10 mm long'),
    (hex_bolt(), 'bolt', 'Hex Head Bolt, Fully Threaded, M6 x 1, 20 mm long'),
    (hex_nut(), 'Component4', 'Regular Hex Nut, M6 x 1'),
    (ring(6.4, 12, 1.6), 'M6 Washer', 'General Purpose Washer, M6, outside 12 mm'),
], ids=['no name', 'modeled threads', 'no socket drawn', 'old SR style name', 'hex bolt', 'nut', 'washer'])
def test_a_vendors_file_of_a_fastener_we_have_is_stopped_and_named(shape, name, use):
    got = _judge(shape, name)
    assert got['level'] == BLOCK and use in got['use'], got


@pytest.mark.parametrize('shape, name', [
    (rod(6, 0, 16), 'DOWEL PIN, 6 X 16'),
    (join(rod(10, 0, 3), rod(6, -20, 0)), 'CLEVIS PIN'),
    (cut(hexagon(5.5, 0, 15), rod(2.5, -1, 16)), 'STANDOFF, M3 X 15'),
    (cut(join(hexagon(5.5, 0, 15), rod(3, -6, 0)), rod(2.5, 7, 16)), 'STANDOFF, MALE-FEMALE, M3'),
    (join(rod(16, 0, 300), rod(10, -30, 0)), 'SFU1610-C7-742 Ballscrew 16mm Lead 10 L742'),
    (join(rod(12, 0, 60), rod(8, -20, 0), rod(8, 60, 80)), 'SHAFT, IDLER, M8 THREADED ENDS'),
    (cut(join(rod(28, 0, 42), rod(48, 0, 10)), rod(16, -1, 50), *[common(rod(200, 0, 10), box(5.5, 5.5, -1, 11, turn, 19)) for turn in range(0, 360, 60)]),
     'SFU1610-4 Ball Nut Flanged'),
    (cut(ring(16, 22, 8), box(5, 5, -1, 9, 0, 8.5)), 'Pinion Spacer - d16-d22 x 8 keyed - NP015S'),
    (cut(box(100, 100, 0, 10), rod(6.6, -1, 11)), 'BRACKET WITH M6 SCREW HOLE'),
    (cut(box(6.2, 47.7, 0, 46.9), rod(3, 20, 50)), 'TERMINAL BLOCK, UT 4, SCREW'),
    (cut(join(rod(10, 0, 6), rod(8, -20, 0), rod(6, -30, -20)), _socket(5, 3, 6)), 'SHOULDER SCREW, 8 X 20, M6'),
], ids=['dowel', 'clevis pin', 'standoff', 'male standoff', 'ball screw', 'shaft', 'ball nut', 'keyed spacer', 'bracket', 'terminal', 'shoulder screw'])
def test_what_only_looks_or_sounds_like_a_fastener_is_left_alone(shape, name):
    assert _judge(shape, name) is None


@pytest.mark.parametrize('shape, name', [
    (ring(6.4, 12, 1.6), 'SPACER, NYLATRON, 12 X 1.6'),
    (ring(6.4, 12, 1.6), 'PRT-0040 RING'),
    (cut(hexagon(10, 0, 18), rod(5, -1, 19)), 'STANDOFF, HEX, M6 X 18'),
], ids=['spacer', 'ring', 'standoff as long as a coupling nut'])
def test_a_spacer_with_a_washers_size_is_only_pointed_out(shape, name):
    assert _level(shape, name) == LOOK


@pytest.mark.parametrize('name, material', [
    ('Socket Head Screw, M6 x 16, 316 Stainless Steel', ''), ('Torx SHCS M6 x 16', ''), ('SCREW, SHCS, M6X0.75 X 16', ''),
    ('Socket Head Cap Screw M6 x 16 A4-80', ''), ('M6 x 16 SHCS', 'Brass'), ('M6 x 16 SHCS', 'Titanium'), ('CAPTIVE SCREW, M6 X 16', ''),
])
def test_a_kind_sr_fastener_does_not_have_is_allowed_and_said(name, material):
    got = _judge(cap_screw(), name, material=material)
    assert got['level'] == OTHER and got['why']


@pytest.mark.parametrize('name, material', [
    ('Socket Head Cap Screw, ISO 4762, M6x1 x 16 mm, 18-8 SS', 'Aluminum 6061'), ('SHCS M6 x 16', 'Aluminum 6061'), ('SHCS M6 x 16', 'ABS Plastic'),
    ('SHCS M6 x 16, 304 Stainless Steel', 'Steel'), ('SHCS M6 x 16 Class 12.9 Alloy Steel', 'Brass'),
])
def test_the_material_an_outside_file_happens_to_have_does_not_let_it_through(name, material):
    assert _level(cap_screw(), name, material=material) == BLOCK


def test_sr_fasteners_own_solids_are_recognised_as_themselves(monkeypatch):
    geometry = fs.sr_geometry(monkeypatch)
    module, cat = sr_fasteners.core()
    for fam in cat['families'] + cat['parts']:
        row = fam['sizes'][len(fam['sizes']) // 2]
        long = row['lengths'][len(row['lengths']) // 2] if row.get('lengths') else None
        shape = geometry.build_part_body(fam, row)[0].shape if long is None else geometry.build_body(fam, row, long).shape
        found = sr_fasteners.catalog_matches(fastener_shape.measure(solid(tilted(shape)), fs.P))
        near = [m for m in found if m[0] <= found[0][0] + sr_fasteners.NEAR]
        assert any(m[1] is fam and m[2] is row and m[3] == long for m in near), (fam['code'], row['size'], long)


# ---------- the design round them ----------

class Comp:
    def __init__(self, cid, name, *solids):
        self.id, self.name, self.solids = cid, name, list(solids)


def _occ(comp, above=None, linked=False):
    return types.SimpleNamespace(component=comp, assemblyContext=above, isReferencedComponent=linked)


def _rec(comp, **more):
    return dict(dict(id=comp.id, name=comp.name, part_number='', description=comp.name, material='Steel', material_soft=False, is_root=False,
                     has_children=False, is_linked=True, in_file=False, kind_override='', fastener_pn=''), **more)


def _read(records, comps, occs):
    design = types.SimpleNamespace(rootComponent=types.SimpleNamespace(allOccurrences=fs.Items(occs)))
    why = fastener_read.mark(design, records, {c.id: c for c in comps}, lambda c: c.solids, lambda c: c.id, lambda c: c.name + ' file', fs.P)
    return why, records


def _design():
    """A frame with a linked arm in it. Outside screws in both, one SR Fastener screw."""
    top = Comp('r', 'ASY-0001 FRAME')
    arm, screw, ours = Comp('a', 'SUB-0004 ARM'), Comp('s', 'SHCS M6X16', solid(cap_screw())), Comp('o', 'SSH-M6-1 x 16 18-8 SS', solid(cap_screw()))
    plate = Comp('p', 'PRT-0002 PLATE', solid(box(50, 50, 0, 6)))
    held = _occ(arm, linked=True)
    records = [_rec(top, is_root=True, has_children=True, is_linked=False, in_file=True, part_number='ASY-0001', design_type=1),
               _rec(arm, has_children=True, part_number='SUB-0004'), _rec(screw, is_linked=True),
               _rec(ours, fastener_pn='SSH-M6-1 x 16 18-8 SS', part_number='SSH-M6-1 x 16 18-8 SS', in_file=True, is_linked=False), _rec(plate, part_number='PRT-0002')]
    return _read(records, [top, arm, screw, ours, plate], [held, _occ(screw, held, True), _occ(screw, held, True), _occ(screw, None, True), _occ(ours), _occ(plate, None, True)])[1]


def test_save_to_vault_names_the_fastener_where_it_sits_and_what_to_place():
    line, way_out = flow.vault_blockers({'records': _design()})
    assert line == ('SHCS M6X16 (2x in the file SUB-0004 ARM file, 1x in this design): this fastener is not from SR Fastener, which has it. Delete it and place '
                    'Socket Head Screw, M6 x 1, 16 mm long with SR Fastener. Do that in SUB-0004 ARM file, save it, then update it here')
    assert 'write that in its Description' in way_out


def test_checks_and_sr_bom_say_it_before_anything_is_saved():
    records = _design()
    assert any('SHCS M6X16' in t and 'SR Fastener' in t for t in flow.flags({'records': records, 'checks': preflight.check(records)}))
    assert not [p for p in preflight.check(records) if p['component'] == 'SHCS M6X16']      # one line, not five
    assert any(t.startswith('SHCS M6X16') for t in bom_list.checks(records))


def test_a_stopped_fastener_gets_no_vault_number_and_no_file_of_its_own():
    comp = Comp('s', 'Component3', solid(cap_screw()))
    records = [_rec(Comp('r', 'ASY-0001 FRAME'), is_root=True)] + _read([_rec(comp, in_file=True, is_linked=False)], [comp], [_occ(comp)])[1]
    assert not part_numbers.classify(records[1])['needs_number']
    assert drawing_job.split_parts(records) == []


def test_an_allowed_kind_is_one_warning_and_stops_nothing():
    comp = Comp('s', '92290A328 SCREW, SHCS, M6X16, 316 SS', solid(cap_screw()))
    records = _read([_rec(comp, part_number='92290A328')], [comp], [_occ(comp)])[1]
    assert sr_fasteners.lines(records) == []
    note, = sr_fasteners.notes(records)
    assert note.startswith('warning: 1 fastener counts as not in SR Fastener') and '(316)' in note and 'standard components folder' in note


def test_the_screws_inside_a_bought_unit_stay():
    comp = Comp('g', 'SDR-120-24 Power Supply', solid(cap_screw()))
    assert 'sr_has' not in _read([_rec(comp, holds=['SHCS'])], [comp], [_occ(comp)])[1][0]
    many = Comp('m', 'BK12 SUPPORT UNIT', solid(cap_screw()), solid(box(60, 40, 0, 25)))
    assert 'sr_has' not in _read([_rec(many, part_number='BK12')], [many], [_occ(many)])[1][0]


def test_a_screw_drawn_into_a_made_part_is_found_by_its_solid():
    comp = Comp('m', 'PRT-0007 BRACKET', solid(box(60, 40, 0, 25)), solid(cap_screw(), 'Body2'))
    line, _way = sr_fasteners.lines(_read([_rec(comp, part_number='PRT-0007')], [comp], [_occ(comp)])[1])
    assert line.startswith('The solid "Body2" in PRT-0007 BRACKET (1x in this design)')


def test_a_partly_threaded_hex_bolt_is_another_kind_and_a_partly_threaded_cap_screw_is_not():
    assert _level(hex_bolt(), 'HEX BOLT, M6 X 20, PARTIALLY THREADED') == OTHER
    assert _level(cap_screw(), 'SHCS, M6 X 16, PARTIALLY THREADED') == BLOCK


def test_the_file_of_a_screw_opened_by_itself_needs_no_vault_item():
    comp = Comp('r', 'SHCS M6X16', solid(cap_screw()))
    line, _way = flow.vault_blockers({'records': _read([_rec(comp, is_root=True)], [comp], [])[1]})
    assert line.startswith('This design is a fastener SR Fastener has')


def test_a_damaged_sr_fastener_folder_is_said_and_stops_nothing(monkeypatch):
    monkeypatch.setattr(sr_fasteners, 'core', lambda: (_ for _ in ()).throw(OSError('no catalog.json')))
    comp = Comp('s', 'SHCS M6X16', solid(cap_screw()))
    why, records = _read([_rec(comp)], [comp], [_occ(comp)])
    assert 'not checked' in why and 'no catalog.json' in why and sr_fasteners.lines(records) == []
    assert sr_fasteners.notes([dict(records[0], fasteners_unread=why)]) == [why]
