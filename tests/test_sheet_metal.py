"""Sheet metal drawings (ADR-158): stock and bend math, the model as it is, the questions, the FLAT PATTERN sheet, the
Fusion read and the editor. The numbers are handbuilt-cad's SM-101 sample."""
import json
import math
import os
from types import SimpleNamespace as NS

import pytest

from sheet2d import flatsheet as FS
from sheet2d import gauges as G
from sheet2d import sheetmetal as SM
from sheet2d.annotate import block_text, block_tiers
from sheet2d.commands import execute
from sheet2d.model import DrawingDocument
from sheet_metal_sample import BA, D, IN, LF, R, T, XT, YT, drawing, facts

STATIC = os.path.join(os.path.dirname(__file__), '..', 'SRDrawing', 'drawing_editor', 'static')


def _state(units='in', answers=None, **kw):
    return SM.state(drawing(units, answers, **kw)['properties'])


def _texts(doc, sheet_id='flat'):
    """Every text the sheet draws."""
    from sheet2d.canvas import Sheet
    d = DrawingDocument.from_dict(doc)
    sheet = next(s for s in d.sheets if s['id'] == sheet_id)
    out = []

    class Spy(Sheet):
        def txt(self, x, y, text, **kw):
            out.append(str(text))
            return super().txt(x, y, text, **kw)
    sh = Spy()
    for el in sheet['elements']:
        if el['type'] == 'flat_item':
            FS.draw_item(sh, d, sheet, el)
    return out


# ---------------------------------------------------------------- stock and math
def test_bend_allowance_and_deduction():
    ba = G.bend_allowance(90, R, T, .4)
    assert ba == pytest.approx(BA)
    assert G.bend_deduction(90, R, T, .4) == pytest.approx(2 * (R + T) - ba)
    assert G.bend_deduction(180, R, T, .4) is None          # a hem has no mold line


def _metal(material, rule=''):
    return (G.material_from_model(material, rule) or {}).get('key')


def test_thickness_finds_the_gauge_and_never_guesses_between_two():
    assert [r['name'] for r in G.match_gauge('A1011', .0598 * IN)] == ['16 GA']
    assert G.match_gauge('A1011', 1.70) == []
    assert G.match_gauge('aluminum', 1.5) == []             # .063 +-.0035 is 1.51 to 1.69: it would not hold the model (ADR-269)
    assert [r['name'] for r in G.match_gauge('aluminum', 1.6)] == ['.063']
    assert not G.match_gauge('A1011', 2.5) and not G.match_gauge('A1011', 3.2)      # as handbuilt-cad (template 623401b2a381)
    assert not G.match_gauge('A1008', .8) and not G.match_gauge('A653', .8)
    assert [G.match_gauge('aluminum', t)[0]['name'] for t in (1.0, 2.0)] == ['.040', '.080']
    for m in ('Steel', 'A1011', 'A1008', 'A653', 'SS 304', 'AL 5052-H32', 'AL 6061-T6', 'Copper'):
        for r in G.gauges(m):
            assert abs(r['t_mm'] / IN - r['t']) < 1e-9
            for t in (r['t_mm'] - r['tol'] * IN, r['t_mm'] + r['tol'] * IN):
                assert r['name'] in [x['name'] for x in G.match_gauge(m, t)]
    assert _metal('Steel, Galvanized', '') == 'galv'
    assert _metal('Mystery metal', '') is None
    # Fusion's default rule is named for steel whatever the part is (seen in work Fusion, 2026-12-23; ADR-243)
    assert _metal('Copper', 'Steel (mm) (Convert)') == 'copper'
    assert _metal('Aluminum 5052-H32', 'Steel (in)') == 'aluminum'
    assert _metal('Steel', 'Aluminum (mm)') is None


# ---------------------------------------------------------------- the model as it is
def test_the_blank_is_the_models():
    st = _state()
    assert st['open'] is None
    assert (st['blank']['w'], st['blank']['h']) == (pytest.approx(XT, abs=1e-3), pytest.approx(YT, abs=1e-3))
    assert [(b['id'], b['dir'], b['angle']) for b in st['bends']] == [('B1', 'UP', 90), ('B2', 'UP', 90), ('B3', 'UP', 90)]
    assert SM.release_problems(drawing()['properties']) == []


def test_a_blank_drawn_upright_in_the_model_is_turned_long_side_across():
    f = facts()
    base = _state()

    def turn(p):
        return [-p[1], p[0]]
    for lp in f['flat']['loops']:
        for e in lp['edges']:
            for k in ('a', 'b', 'c'):
                if k in e:
                    e[k] = turn(e[k])
    for b in f['flat']['bends']:
        b['p0'], b['p1'] = turn(b['p0']), turn(b['p1'])
    bends, blank = SM.placed_flat(f['flat'])
    # which long side is the bottom is free; the size, the holes and the bends are the same part
    assert (blank['w'], blank['h']) == (pytest.approx(base['blank']['w'], abs=1e-3),
                                        pytest.approx(base['blank']['h'], abs=1e-3))
    assert len(blank['holes']) == len(base['blank']['holes']) == 9
    assert sorted(b['length'] for b in bends) == pytest.approx(sorted(b['length'] for b in base['bends']))


JUDGED = ('RELIEF', 'TOO CLOSE', 'UNDER THE', 'MINIMUM', 'PROBLEM', 'DRAFT', 'ACCEPTED', 'OVERRIDE', 'AS MODELED', 'NONSTANDARD', 'CRACKS', 'FITS NO', 'NOT A STANDARD')


def test_no_shape_is_judged_and_every_model_gets_its_drawing():
    """Daniel in handbuilt-cad, 2027-01-01: "Models drive the drawing, not the other way around. The drawing only must accurately show the
    model." and "No warnings." (its rule 86, ADR-397): no relief, holes at the edge and the bend, a hole smaller than the metal is thick,
    6061, an odd thickness, a blank no sheet holds."""
    near = facts(reliefs=False)
    near['flat']['loops'] += [{'outer': False, 'edges': [{'kind': 'circle', 'c': c, 'r': r}]} for c, r in (
        ([LF - 1.0, D / 2], 1.5), ([1.0, D / 2], .5))]
    big = bar_facts(length=4000.0, width=2000.0)['flat']
    for kw in (dict(reliefs=False, flat=near['flat']), dict(material='AL 6061-T6', rule='', thickness=1.7), dict(flat=big)):
        doc = drawing(**kw)
        props = doc['properties']
        assert SM.release_problems(props) == [] and SM.state(props)['open'] is None
        said = ' '.join(_texts(doc) + SM.part_notes(props) + SM.warnings(props) + [SM.material_text(props), block_text(props)]).upper()
        assert not [w for w in JUDGED if w in said], said
        assert '\u00b1' in block_text(props)
    old = drawing(reliefs=False)            # what an older drawing kept about it counts for nothing
    old['properties']['sheet_metal'].update(accepted=[{'check': 'X', 'where': [0, 0], 'by': 'DG', 'date': '2026-12-23', 'reason': 'x'}])
    old['properties']['sheet_metal']['answers'].update(mode='override', gauge='16 GA', flat_side='opposite')
    assert _texts(old) == _texts(drawing(reliefs=False)) and SM.release_problems(old['properties']) == []
    for key in ('mode', 'gauge', 'flat_side'):
        with pytest.raises(ValueError, match='answer one of'):
            execute(old, 'sheet_metal', {'key': key, 'value': 'draft'})


def test_the_models_own_radius_is_drawn():
    assert FS.bend_rows(_state(radius=T, radii=[T]))[0][3] == 'R.0598'        # Fusion's own rules bend at one thickness


def test_two_radii_never_print_a_guess():
    doc = drawing(radii=[R, 2 * R])
    st = SM.state(doc['properties'])
    assert {tuple(r[3:]) for r in FS.bend_rows(st)} == {('SEE MODEL', '-', '-')}
    assert 'R.071, R.142 PER MODEL' in SM.part_notes(doc['properties'])[0]
    assert any('more than one inside radius' in w for w in SM.warnings(doc['properties']))


# ---------------------------------------------------------------- typing over the notes (rule 100)
def _note(doc, where, key, text):
    return execute(doc, 'sheet_metal', {'notes': where, 'note': key, 'text': text})['document']


def test_generated_notes_take_the_engineers_typing():
    doc = drawing()
    before = SM.part_notes(doc['properties'])
    doc = _note(doc, 'part', None, 'REF: CUSTOMER PRINT 4411.')
    doc = _note(doc, 'part', 'k', '')
    doc = _note(doc, 'flat', 'cutting', 'CUT FROM THIS SHEET.')
    assert SM.part_notes(doc['properties']) == [before[0], 'REF: CUSTOMER PRINT 4411.']
    assert 'CUT FROM THIS SHEET.' in ' '.join(_texts(doc))
    doc = execute(doc, 'sheet_metal', {'key': 'cut', 'value': 'plasma'})['document']      # an answer keeps the typing
    assert 'REF: CUSTOMER PRINT 4411.' in SM.part_notes(doc['properties'])
    doc = _note(_note(doc, 'part', 'k', None), 'part', 'added1', '')
    assert SM.part_notes(doc['properties']) == before
    for where, key, text in (('part', 'nope', 'X'), ('back', 'k', 'X'), ('part', None, ' ')):
        with pytest.raises(ValueError):
            _note(doc, where, key, text)


def test_a_reworded_note_gives_no_other_number_than_the_model():
    """ADR-319: the words are the engineer's, the numbers in them the model's."""
    with pytest.raises(ValueError, match='come from the model'):
        _note(drawing(), 'part', 'bends', 'BEND ALL TO R9.99.')
    doc = _note(drawing(), 'part', 'bends', 'BEND ALL TO R.071.')
    assert SM.part_notes(doc['properties'])[0] == 'BEND ALL TO R.071.'
    doc = execute(doc, 'sheet_metal', {'facts': facts(radius=T, radii=[T])})['document']
    assert not any('.071' in n for n in SM.part_notes(doc['properties']))
    assert any('instead of "BEND ALL TO R.071."' in w for w in SM.warnings(doc['properties']))
    doc = _note(drawing(), 'part', 'bends', 'SEE BEND TABLE.')
    doc = execute(doc, 'sheet_metal', {'facts': facts(radius=T, radii=[T])})['document']
    assert 'SEE BEND TABLE.' in SM.part_notes(doc['properties']) and any('reworded' in w for w in SM.warnings(doc['properties']))


# ---------------------------------------------------------------- questions
def test_only_the_cut_is_asked_when_the_model_says_the_rest():
    doc = drawing(answers={'cut': None})
    s = SM.summary(doc['properties'])
    assert s['open'] == 'cut' and [q['key'] for q in s['questions']] == ['cut']
    assert 'answer the sheet metal questions' in s['release'][0]
    doc = execute(doc, 'sheet_metal', {'key': 'cut', 'value': 'laser'})['document']
    assert SM.summary(doc['properties'])['open'] is None


def test_an_unknown_material_is_set_in_fusion():
    doc = drawing(material='Mystery', rule='')
    s = SM.summary(doc['properties'])
    assert s['questions'][0]['key'] == 'material' and s['open'] == 'material' and not s['questions'][0]['choices']
    assert 'in Fusion' in s['release'][0] and 'Mystery' in s['release'][0]
    with pytest.raises(ValueError, match='comes from the model'):
        execute(doc, 'sheet_metal', {'key': 'material', 'value': 'aluminum'})
    typed = drawing()
    typed['properties']['sheet_metal']['answers']['material'] = 'aluminum'             # an older drawing file
    assert SM.state(typed['properties'])['material'] == SM.state(drawing()['properties'])['material'] != 'aluminum'


def test_bad_answers_are_refused():
    doc = drawing()
    for key, value in (('cut', 'scissors'), ('stock', 'pipe'), ('colour', 'red')):
        with pytest.raises(ValueError):
            execute(doc, 'sheet_metal', {'key': key, 'value': value})


def test_a_changed_model_keeps_the_answers():
    changed = facts(reliefs=False)
    changed['flat']['loops'].pop()
    doc = execute(drawing(), 'sheet_metal', {'facts': changed})['document']
    assert doc['properties']['sheet_metal']['answers'] == {'cut': 'laser'} and SM.state(doc['properties'])['open'] is None


# ---------------------------------------------------------------- what prints
@pytest.mark.parametrize('units', ['in', 'mm'])
def test_flat_sheet_text(units):
    from sheet2d.features import num
    from sheet2d.units import shown_units, worked
    doc = drawing(units)
    texts, u = _texts(doc), shown_units(doc['properties'])
    u = worked(u)                                       # both sizes cross a bend: the normal decimals (ADR-326)
    assert num(XT, u) in texts and num(YT, u) in texts             # the last place each way is the blank's size
    assert 'BEND TABLE' in texts and 'FLAT PATTERN' in texts
    assert [t for t in texts if t in ('B1', 'B2', 'B3')] == ['B1', 'B2', 'B3'] * 2          # tags and table
    assert any('4X' in t for t in texts) and 'GRAIN (ROLLING DIRECTION)' not in texts
    for way in 'xy':                        # only a direction the engineer set (handbuilt-cad rule 85)
        set_ = execute(doc, 'sheet_metal', {'key': 'grain', 'value': way})['document']
        assert 'GRAIN (ROLLING DIRECTION)' in _texts(set_) and SM.summary(set_['properties'])['grain'] == way
    assert 'GRAIN (ROLLING DIRECTION)' not in _texts(execute(set_, 'sheet_metal', {'key': 'grain', 'value': None})['document'])
    st = SM.state(doc['properties'])
    assert {r[2] for r in FS.bend_rows(st)} == {'90°'}


def test_more_than_twelve_holes_go_to_a_hole_table():
    f = facts()
    f['flat']['loops'] += [{'outer': False, 'edges': [{'kind': 'circle', 'c': [70 + 5 * i, 20], 'r': 1.0}]}
                           for i in range(5)]
    doc = drawing()
    doc = execute(doc, 'sheet_metal', {'facts': f})['document']
    st = SM.state(doc['properties'])
    assert FS.uses_hole_table(st)
    texts = _texts(doc)
    assert any(t.startswith('HOLE TABLE') for t in texts) and 'A1' in texts
    assert 'SIZE' in texts and not any(t.startswith('A1 - ') for t in texts)   # sizes are in the table (ADR-229)
    f['flat']['loops'] += [{'outer': False, 'edges': [{'kind': 'circle', 'c': [20 + 2 * i, 40], 'r': 0.5}]}
                           for i in range(40)]
    long = _texts(execute(drawing(), 'sheet_metal', {'facts': f})['document'])
    assert 'HOLE TABLE (CONTINUED)' in long and 'SIZE' not in long               # too long for one piece: two halves,
    assert any(t.startswith('A1 - ') for t in long)                              # sizes listed under them
    assert len(FS.ordinate_values(st, with_holes=False)[0]) < len(FS.ordinate_values(st)[0])


def test_a_slot_is_called_out_by_its_width_and_between_its_radius_centers():
    f = facts()
    r, x0, x1, y = 2.0, 80.0, 90.0, 30.0
    f['flat']['loops'].append({'outer': False, 'edges': [
        {'kind': 'line', 'a': [x0, y - r], 'b': [x1, y - r]},
        {'kind': 'arc', 'c': [x1, y], 'r': r, 'a0': -math.pi / 2, 'a1': math.pi / 2},
        {'kind': 'line', 'a': [x1, y + r], 'b': [x0, y + r]},
        {'kind': 'arc', 'c': [x0, y], 'r': r, 'a0': math.pi / 2, 'a1': 3 * math.pi / 2}]})
    st = SM.state({'units': 'mm', 'sheet_metal': {'facts': f, 'answers': {}}})
    assert [(round(s['w'], 3), round(s['l'], 3)) for s in st['blank']['slots']] == [(4.0, 14.0)]
    assert any(note == '4.0 X 10.0 CENTER TO CENTER THRU' for _l, note, _c in FS.hole_groups(st))


def test_crowded_ordinates_keep_their_order_and_a_step_apart():
    got = FS.spread([0, 1, 2, 50], 3.5)
    assert all(b - a >= 3.5 - 1e-9 for a, b in zip(got, got[1:]))
    assert got[-1] == 50 and sum(got[:3]) / 3 == pytest.approx(1.0)


def test_saved_and_reopened_drawing_draws_the_same_without_the_model():
    from sheet2d.viewsheet import clear_view_geometry
    doc = json.loads(json.dumps(drawing()))
    before = _texts(doc)
    clear_view_geometry()
    assert _texts(doc) == before


def test_a_hole_note_near_the_end_leaves_through_that_end_and_not_through_the_sizes():
    """On a narrow bent bar the leader ran down through the row of sizes under the blank (work Fusion, 2026-12-23)."""
    def line(a, b):
        return {'kind': 'line', 'a': a, 'b': b}
    corners = [[0, 0], [104.8, 0], [104.8, 15], [0, 15]]
    st = {'blank': {'w': 104.8, 'h': 15.0, 'outer': [line(a, b) for a, b in zip(corners, corners[1:] + corners[:1])],
                    'openings': [], 'cutouts': [[{'kind': 'circle', 'c': c, 'r': 3.25}] for c in ([10, 7.5], [94.8, 7.5])], 'slots': [],
                    'holes': [{'c': (10, 7.5), 'd': 6.5}, {'c': (94.8, 7.5), 'd': 6.5}]}, 'bends': [], 'units': 'mm'}
    place = {'s': 1.5, 'cx': 140.0, 'cy': 155.5, 'uc': 52.4, 'vc': 7.5}
    x0, x1, y0, y1 = 61.4, 218.6, 144.25, 166.75
    rows = [(x0, y0 - 25.0, x1, y0), (x0, y1, x1, y1 + 30.0)]       # the sizes below, the title and the bend's size above
    (_text, path, at, _rec), = FS._callouts(st, place, rows + FS._line_boxes(st, place), (12.0, 64.0, 290.0, 266.0))
    (ax, ay), (bx, by) = next(leg for leg in zip(path, path[1:]) if leg[0][0] < x1 <= leg[1][0])
    out = ay + (by - ay) * (x1 - ax) / (bx - ax)            # where it passes the blank's end
    assert at[0] > x1 and y0 < out < y1


def test_with_no_flat_pattern_the_formed_part_is_drawn_alone():
    doc = drawing(flat=None)
    assert [s['id'] for s in doc['sheets']] == ['s1'] and SM.release_problems(doc['properties']) == []
    assert any('no FLAT PATTERN sheet: the model has no flat pattern' in w for w in SM.warnings(doc['properties']))


# ---------------------------------------------------------------- the Fusion read, on stand-ins for the API
def _p(x, y, z):
    return NS(x=x, y=y, z=z)


class _Edge:
    def __init__(self, kind, at, **geometry):
        self.geometry = NS(objectType='adsk::core::' + kind, **geometry)
        t0, t1 = -0.98, 3.99       # t0 + (t1 - t0) is a hair more than t1

        def point(t):
            if not t0 <= t <= t1:       # Fusion refuses a parameter even one rounding step outside
                raise RuntimeError("3 : invalid argument parameter")
            return True, at((t - t0) / (t1 - t0))
        self.evaluator = NS(getParameterExtents=lambda: (True, t0, t1), getPointAtParameter=point)


def _line(a, b):
    return _Edge('Line3D', lambda q: _p(*[a[i] + (b[i] - a[i]) * q for i in range(3)]))


def _arc(c, r, a0, a1, kind='Arc3D'):
    return _Edge(kind, lambda q: _p(c[0] + r * math.cos(a0 + (a1 - a0) * q), c[1] + r * math.sin(a0 + (a1 - a0) * q),
                                    c[2]), center=_p(*c), radius=r)


def _coll(items):
    return NS(count=len(items), item=lambda i: items[i])


def _flat(outer, cutouts, bends, area=1.0, body=None):
    face = NS(area=area, evaluator=NS(getNormalAtPoint=lambda _p0: (True, _p(0, 0, 1))), pointOnFace=None,
              geometry=NS(uDirection=_p(1, 0, 0), origin=_p(0, 0, 0)),
              loops=_coll([NS(isOuter=i == 0, edges=_coll(es)) for i, es in enumerate([outer] + cutouts)]))
    return NS(topFace=face, flatBody=body or NS(volume=.15 * area), bendLinesBody=NS(edges=_coll(bends)),
              getBendInfo=lambda _e: (True, True, math.pi / 2))


def _cyl(r, x=0.0):
    return NS(geometry=NS(objectType='adsk::core::Cylinder', radius=r, axis=_p(0, 0, 1), origin=_p(x, 0, 0)))


def test_flat_pattern_read_is_millimetres_in_the_sheets_plane():
    import fusion_read as F
    square = [_line((0, 0, 0), (10, 0, 0)), _line((10, 0, 0), (10, 5, 0)), _line((10, 5, 0), (0, 5, 0)),
              _line((0, 5, 0), (0, 0, 0))]
    flat = F._flat_facts(_flat(square, [[_arc((3, 2, 0), .5, 0, 2 * math.pi, 'Circle3D')]], [
        _line((5, 0, 0), (5, 5, 0)), _line((5, 5, -.15), (5, 0, -.15))]), .15)      # Fusion has the line on both faces
    assert flat['loops'][0]['outer'] and flat['loops'][0]['edges'][0] == {'kind': 'line', 'a': [0, 0], 'b': [100, 0]}
    assert flat['loops'][1]['edges'] == [{'kind': 'circle', 'c': [30, 20], 'r': 5.0}]
    assert flat['bends'] == [{'p0': [50, 0], 'p1': [50, 50], 'up': True, 'angle': 90.0}]


class _Solid:
    """A flat body cut by a sheet-parallel plane: at(depth cm) gives the outlines there, one list of edges each."""
    def __init__(self, at, levels, volume):
        self.at, self.volume = at, volume
        self.edges = _coll([_line((0, 0, -d), (1, 0, -d)) for d in levels])


def _box(x0, y0, x1, y1):
    p = [(x0, y0, 0), (x1, y0, 0), (x1, y1, 0), (x0, y1, 0)]
    return [_line(a, b) for a, b in zip(p, p[1:] + p[:1])]


def _ring(x, y, r):
    return [_arc((x, y, 0), r, 0, 2 * math.pi, 'Circle3D')]


def _read_flat(monkeypatch, at, levels, t=.2):
    """_flat_facts on a body whose top face is what at(0) gives."""
    import sys
    import fusion_read as F
    core = NS(Point3D=NS(create=_p), Vector3D=NS(create=_p), Plane=NS(create=lambda o, n: o))
    solid = _Solid(at, levels, 0.123)
    manager = NS(planeIntersection=lambda body, o: NS(edges=_coll([e for lp in reversed(body.at(-o.z)) for e in lp])))
    fusion = NS(TemporaryBRepManager=NS(get=lambda: manager))
    for name, mod in (('adsk', NS(core=core, fusion=fusion)), ('adsk.core', core), ('adsk.fusion', fusion)):
        monkeypatch.setitem(sys.modules, name, mod)
    top = at(0.0)
    return F._flat_facts(_flat(top[0], top[1:], [], body=solid), t)


def test_a_chamfered_edge_does_not_make_the_blank_smaller(monkeypatch):
    """The blank printed 106.02 for 106.52: the top face lies inside a chamfer on both faces (work Fusion, 2026-12-24; ADR-278)."""
    def at(d):
        cut = max(0.0, .05 - d, d - .15)
        return [_box(cut, 0, 10.652, 5), _ring(3, 2, .25)]
    flat = _read_flat(monkeypatch, at, (.05, .15))
    _bends, blank = SM.placed_flat(flat)
    assert (blank['w'], blank['h']) == (pytest.approx(106.52), pytest.approx(50.0)) and [h['d'] for h in blank['holes']] == [5.0]


def test_a_countersink_is_cut_at_its_small_end_and_a_pocket_is_no_cutout(monkeypatch):
    def at(d):
        return ([_box(0, 0, 10, 5), _ring(3, 2, .25 + max(0.0, .1 - d)), _ring(7, 2, .25 + max(0.0, d - .1))]
                + ([_box(4, 3, 6, 4)] if d < .1 else []))
    blank = SM.placed_flat(_read_flat(monkeypatch, at, (.1,)))[1]
    assert [h['d'] for h in blank['holes']] == [5.0, 5.0] and not blank['openings'] and not blank['slots']


def test_edges_cut_back_past_each_other_are_not_guessed(monkeypatch):
    with pytest.raises(ValueError, match='cannot be read'):
        _read_flat(monkeypatch, lambda d: [_box(.05 if d < .1 else 0, 0, 10 if d < .1 else 9.95, 5)], (.1,))


@pytest.mark.parametrize('a0, a1', [(0.2, 1.5), (3.0, 4.0), (1.5, 0.2), (-2.0, 1.0)])
def test_an_arc_keeps_its_way_round(a0, a1):
    import fusion_read as F
    e = F._edge_2d(_arc((1, 1, 0), 2, a0, a1), lambda p: [p.x * 10, p.y * 10])
    assert e['kind'] == 'arc' and e['a1'] - e['a0'] == pytest.approx(a1 - a0, abs=1e-6)
    for q in (0, .5, 1):
        want, got = a0 + (a1 - a0) * q, e['a0'] + (e['a1'] - e['a0']) * q
        assert (math.cos(got), math.sin(got)) == (pytest.approx(math.cos(want), abs=1e-6),
                                                  pytest.approx(math.sin(want), abs=1e-6))


def test_a_deleted_flat_pattern_reads_as_none():
    """Fusion raises instead of answering None after a delete (seen in work Fusion, 2026-12-24)."""
    import fusion_read as F

    class Root:
        @property
        def flatPattern(self):
            raise RuntimeError('2 : InternalValidationError : res')
    assert F._flat_pattern(Root()) is None and F._flat_pattern(NS(flatPattern='x')) == 'x'


def test_a_failed_sheet_metal_read_is_said_and_stops_the_save(tmp_path):
    ses = _beside(tmp_path, drawing(), facts())
    assert ses.metal_unread is None
    path = os.path.join(ses.model_read, 'occurrences.json')
    with open(path, encoding='utf-8') as handle:
        read = json.load(handle)
    for error, says in (('RuntimeError: x', 'could not be read (RuntimeError: x)'), (None, 'no longer one sheet metal body')):
        with open(path, 'w', encoding='utf-8') as handle:
            json.dump(dict(read, sheet_metal=None, sheet_metal_error=error), handle)
        again = _session(ses.doc, path=ses.path, work=ses.work)
        assert any(says in c for c in again.scene()['model_checks'])
        with pytest.raises(ValueError, match='flat pattern sheet and its checks may be old'):
            again.command('save_to_vault', {'wanted': ['drawing_pdf']})


def test_bend_radius_comes_from_the_folded_body_not_holes():
    import fusion_read as F
    # two bends of R 0.1 at 0.15 thick, one hole on another axis
    body = NS(faces=_coll([_cyl(.1), _cyl(.25), _cyl(.1, 5), _cyl(.25, 5), _cyl(.3, 9)]))
    assert F._bend_radii(body, .15) == [1.0]


# ---------------------------------------------------------------- the editor
def _session(doc, **kw):
    from drawing_editor.session import Session
    return Session(doc, **kw)


def test_editor_shows_the_open_question_and_takes_the_answer():
    ses = _session(drawing(answers={'cut': None}))
    assert ses.scene()['sheet_metal']['open'] == 'cut'
    ses.command('sheet_metal', {'key': 'cut', 'value': 'waterjet'})
    assert ses.scene()['sheet_metal']['open'] is None
    ses.command('undo')
    assert ses.scene()['sheet_metal']['open'] == 'cut'


def _beside(tmp_path, doc, read_facts):
    """The drawing opened beside its own Fusion read."""
    from srdp_lifecycle import flow
    folder = str(tmp_path / 'read')
    os.makedirs(folder)
    with open(os.path.join(folder, 'occurrences.json'), 'w', encoding='utf-8') as handle:
        json.dump({'document': 'SM-101 BRACKET', 'bodies': [], 'placements': [], 'sheet_metal': read_facts}, handle)
    flow.write_work(folder, {'records': [{'is_root': True, 'has_children': False}]})
    return _session(doc, path=os.path.join(folder, 'SM-101.json'), work=flow.load_work(folder))


def test_editor_redraws_the_flat_sheet_when_the_model_changed(tmp_path):
    ses = _beside(tmp_path, drawing(), facts(reliefs=False))
    assert ses.dirty and ses.scene()['sheet_metal']['open'] is None
    (tmp_path / 'same').mkdir()
    followed = _beside(tmp_path / 'same', drawing(), facts()).doc       # the title block follows the file name (ADR-173)
    (tmp_path / 'again').mkdir()
    assert not _beside(tmp_path / 'again', followed, facts()).dirty


def test_a_thickness_that_is_no_gauge_prints_alone_and_asks_nothing():
    """handbuilt-cad rule 74, ADR-397: 1.5 mm is not .063 \u00b1.0035, so no gauge and no tolerance stands beside it."""
    st = _state('mm', material='Aluminum 5052-H32', thickness=1.5)
    assert st['open'] is None and G.material_line(st['row'], 'mm') == '(1.50) ALUMINUM 5052-H32\nASTM B209'
    assert SM.material_text(drawing(thickness=2.286)['properties']) == '(.090) STEEL'


def test_checks_shows_what_the_sheet_metal_checks_say(tmp_path):
    said = [c for c in _beside(tmp_path, drawing(), facts()).part_checks() if c.startswith('Sheet metal')]
    assert len(said) == 1 and 'says only STEEL' in said[0]          # no stock tolerance without a grade (ADR-313)


def test_a_bends_radius_is_not_asked_for_again():
    from sheet2d.partdims import undrawn_radii
    doc = drawing()
    doc['properties']['tilted_radii'] = [[R, True, 1], [R + T, False, 1], [9.0, False, 2]]
    assert undrawn_radii(DrawingDocument.from_dict(doc)) == [(9.0, False, 2)]       # a corner that is no bend stays
    doc['properties'].pop(SM.KEY)
    assert len(undrawn_radii(DrawingDocument.from_dict(doc))) == 3


def test_editor_leaves_other_drawings_alone():
    from sheet2d.sample import build_sample
    assert _session(build_sample()).scene()['sheet_metal'] is None


def test_page_has_the_panel_and_the_question_box():
    with open(os.path.join(STATIC, 'index.html'), encoding='utf-8') as handle:
        html = handle.read()
    for ident in ('sheet-metal', 'sm-answers', 'sm-no-flat', 'sm-ask', 'sm-notes', 'sm-dialog', 'sm-choices', 'sm-ok'):
        assert 'id="%s"' % ident in html


def test_the_tolerance_block_is_the_simple_one_with_the_cut_and_the_press_brake():
    # handbuilt-cad DRAWING-RULES 77 (ADR-218): each row the looser of the cut and the brake; no rows by feature.
    rows = block_text(drawing()['properties']).split('\n')
    assert rows == ['DIMENSIONS ARE IN INCHES', 'TOLERANCES:', '  .X    \u00b1.1', '  .XX   \u00b1.02', '  .XXX  \u00b1.010',
                    '  ANGLES \u00b11\u00b0', 'INTERPRET PER ASME Y14.5-2018']
    assert '  .XXX  \u00b1.030' in block_text(drawing(answers={'cut': 'plasma'})['properties'])
    assert block_text(drawing('mm')['properties']).split('\n')[2:5] == ['  X     \u00b11', '  X.X   \u00b10.5', '  X.XX  \u00b10.25']
    assert 'ANGLES \u00b12\u00b0' in block_text(drawing()['properties'] | {'tol_angle': 2})


# ---------------------------------------------------------------- flat bar and copper (ADR-239, HB rules 75-78, 81, 85)
def bar_facts(material='Copper C110', thickness=3.0, length=120.0, width=15.0, **over):
    """A drilled bus bar bent once across its width, with a full round far end."""
    r = width / 2
    outer = [{'kind': 'line', 'a': [0, 0], 'b': [length - r, 0]},
             {'kind': 'arc', 'c': [length - r, r], 'r': r, 'a0': -math.pi / 2, 'a1': math.pi / 2 - 0.013},
             {'kind': 'line', 'a': [length - r, width], 'b': [0, width]},
             {'kind': 'line', 'a': [0, width], 'b': [0, 0]}]
    holes = [{'outer': False, 'edges': [{'kind': 'circle', 'c': [x, r], 'r': 3.25}]} for x in (10.0, length - 10.0)]
    out = {'component': 'BUS BAR', 'material': material, 'rule': '', 'k': .44, 'radius': 3.0, 'radii': [3.0],
           'thickness': thickness,
           'flat': {'loops': [{'outer': True, 'edges': outer}] + holes,
                    'bends': [{'p0': [50.0, 0.0], 'p1': [50.0, width], 'up': True, 'angle': 90.0}]}}
    out.update(over)
    return out


def bar_drawing(units='mm', answers=None, **kw):
    doc = execute(drawing(units, answers={'cut': None}), 'sheet_metal', {'facts': bar_facts(**kw)})['document']
    for key, value in (answers or {}).items():
        doc = execute(doc, 'sheet_metal', {'key': key, 'value': value})['document']
    return doc


def _asked(doc):
    s = SM.summary(doc['properties'])
    return s['open'], {q['key']: q['answer'] for q in s['questions']}


def test_copper_is_known_by_name_and_only_c110_brings_a_standard():
    for name in ('Copper', 'COPPER C110', 'Copper, C11000', 'CU'):
        assert _metal(name) == 'copper', name
    assert G.read_material('Copper C110')['bar_spec'] == 'UNS C11000, ASTM B187'
    for name in ('Copper', 'Copper C145', 'Copper, Alloy'):
        assert G.read_material(name) == {'key': 'copper', 'words': name.upper(), 'spec': '', 'bar_spec': '', 'stock_tol': True}
    assert _metal('Brass') is None


@pytest.mark.parametrize('words, t_in, inch', [
    ('Steel', .0598, '16 GA (.060) STEEL'), ('Mild Steel', .0585, '16 GA (.059) MILD STEEL'),
    ('Stainless Steel', .0625, '16 GA (.063 \u00b1.004) STAINLESS STEEL'), ('Aluminum', .063, 'ALUMINUM .063 \u00b1.0035'),
    ('Stainless Steel 316', .0625, '16 GA (.063 \u00b1.004) STAINLESS STEEL 316'),
    ('Aluminum 7075', .063, 'ALUMINUM 7075 .063'), ('Aluminum 2024-T3', .063, 'ALUMINUM 2024-T3 .063'),
    ('AL 5052-H32', .063, 'AL 5052-H32 .063 \u00b1.0035\nASTM B209'), ('crs', .0598, '16 GA (.060 \u00b1.0025) COLD ROLLED STEEL'),
    ('A1011', .0598, '16 GA (.060 \u00b1.0045)\nHOT ROLLED STEEL A1011'),
    ('SS 304', .0625, '16 GA (.063 \u00b1.004) SS 304\nASTM A240')])
def test_material_prints_the_models_own_words_and_nothing_it_does_not_say(words, t_in, inch):
    """handbuilt-cad rules 75 and 76 (2026-12-24), ADR-313."""
    hit = G.match_gauge(words, t_in * IN)[0]
    assert G.material_line(G.as_modeled(hit, t_in * IN), 'in') == inch


def test_a_radius_or_k_nobody_read_is_never_made_up():
    """handbuilt-cad rules 78 and 83, ADR-313."""
    doc = drawing()
    f = dict(facts(), radius=None, radii=[], k=None)
    doc = execute(doc, 'sheet_metal', {'facts': f})['document']
    st = SM.state(doc['properties'])
    assert st['radius'] is None and SM.bend_note(st) == 'ALL BENDS 90\u00b0. INSIDE RADIUS NOT READ FROM THE MODEL.'
    assert all(r[3:] == ['NOT READ', '-', '-'] for r in FS.bend_rows(st))
    assert any('no inside radius was read for B1, B2, B3' in w for w in SM.warnings(doc['properties']))
    copper = bar_drawing(answers={'cut': 'saw'}, k=None)            # copper has no usual K
    st = SM.state(copper['properties'])
    assert FS.bend_rows(st)[0][3:] == ['R3', '-', '-']
    assert any('no K was read' in w for w in SM.warnings(copper['properties']))


def test_k_is_nowhere_on_the_drawing():
    """Daniel in handbuilt-cad, 2027-01-01: "K value is an engineering value. Don't show in table" (its rule 83b, ADR-397)."""
    for doc in (drawing(), execute(drawing(), 'sheet_metal', {'facts': dict(facts(), k=None)})['document'], bar_drawing(answers={'cut': 'saw'}, k=None)):
        texts = _texts(doc) + SM.part_notes(doc['properties'])
        assert 'BEND ALLOW.' in texts and not [t for t in texts if t == 'K' or 'K =' in t or 'K FACTOR' in t.upper()]


def test_a_sawn_copper_blank_is_flat_bar_and_prints_its_size_and_bar_spec():
    doc = bar_drawing(answers={'cut': 'saw'})
    assert _asked(doc) == (None, {'stock': 'bar', 'cut': 'saw'})
    props = doc['properties']
    assert SM.material_text(props) == '3.00 x 15.00 COPPER C110\nFLAT BAR, UNS C11000, ASTM B187'
    st = SM.state(props)
    assert st['k'] == .44 and st['radius'] == 3.0
    from sheet2d.flatsheet import ordinate_values
    assert ordinate_values(st)[0][-1] == 120.0                      # the round end's real edge, not a point on its arc
    # sawn and bent: the sawn rows and the brake's, the looser of each (the sawn ones here, ADR-390), nothing by thickness
    assert block_text(props).split('\n')[2:5] == ['  X     \u00b11', '  X.X   \u00b10.5', '  X.XX  \u00b10.25']


def test_copper_asks_bar_or_sheet_and_sheet_takes_the_models_thickness():
    doc = bar_drawing(answers={'cut': 'laser'})
    assert _asked(doc) == ('stock', {'stock': None, 'cut': 'laser'})
    assert any('sheet or bar' in p for p in SM.release_problems(doc['properties']))
    doc = execute(doc, 'sheet_metal', {'key': 'stock', 'value': 'sheet'})['document']
    assert _asked(doc)[0] is None
    assert SM.material_text(doc['properties']) == '(3.00) COPPER C110\nUNS C11000, ASTM B152'


def test_bar_takes_no_gauge_or_sheet_size_and_its_width_runs_along_the_bends():
    doc = bar_drawing('in', answers={'cut': 'machined', 'stock': 'bar'}, length=4000.0, width=38.1, thickness=3.175)
    props = doc['properties']
    assert SM.material_text(props).startswith('.125 x 1.500 COPPER C110\n')
    short = bar_drawing(answers={'cut': 'saw'}, length=30.0, width=50.0)         # wider than it is long
    assert SM.material_text(short['properties']).startswith('3.00 x 50.00 ')


def test_a_thickness_that_is_no_gauge_can_be_a_bars_and_no_sheet_spec_is_borrowed():
    doc = bar_drawing(answers={'cut': 'laser'}, material='Steel', thickness=5.0)
    assert _asked(doc) == (None, {'stock': 'sheet', 'cut': 'laser'}) and SM.material_text(doc['properties']) == '(5.00) STEEL'
    doc = execute(doc, 'sheet_metal', {'key': 'stock', 'value': 'bar'})['document']
    assert SM.material_text(doc['properties']) == '5.00 x 15.00 STEEL\nFLAT BAR'
    assert any('no standard is on file' in w for w in SM.warnings(doc['properties']))
    doc = execute(doc, 'sheet_metal', {'key': 'stock', 'value': 'sheet'})['document']       # and back
    assert SM.material_text(doc['properties']) == '(5.00) STEEL'


def test_steel_cut_from_sheet_is_not_asked_about_bar():
    assert _asked(drawing()) == (None, {'cut': 'laser'})


def test_a_slanted_bend_line_is_placed_by_both_ends():
    f = facts()
    f['flat']['bends'].append({'p0': [70.0, 10.0], 'p1': [100.0, 30.0], 'up': True, 'angle': 30.0})
    doc = execute(drawing('mm'), 'sheet_metal', {'facts': f})['document']
    texts = _texts(doc)
    assert {'70.0', '100.0', '10.0', '30.0', 'B4'} <= set(texts) and not any(t.endswith(('LEFT', 'RIGHT')) for t in texts)
    assert not any('by hand' in w for w in SM.warnings(doc['properties']))
    for mark in ('bend_names', 'bend_ends'):
        if mark == 'bend_ends':
            assert {'70.0', '100.0', '10.0', '30.0'} <= set(_texts(doc))         # issued between ADR-266 and ADR-273
        del doc['properties']['sheet_metal'][mark]           # saved by an older version: it looks as it was issued
    assert not {'70.0', '100.0'} & set(_texts(doc)) and any('by hand' in w for w in SM.warnings(doc['properties']))
