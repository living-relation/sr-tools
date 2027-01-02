"""Sheet metal parts: what the model says, what the engineer answered, and what the drawing prints (ADR-158).

The rules are handbuilt-cad DRAWING-RULES 74-86 and 100 (read-only source, ADR-009; the owner's template).
The drawing keeps this in properties['sheet_metal']:

    facts    read from the Fusion model (fusion_read.sheet_metal_facts), model mm: material and rule names, thickness,
             K, inside radii, and the flat pattern's outline, cutouts and bend lines
    answers  the engineer's: stock ('sheet' or 'bar'), cut (laser, punch, waterjet, plasma, saw, machined ...), grain
    notes    what the engineer typed over or added to the generated notes
    bend_ends a slanted bend line has both its ends placed; absent: a drawing from before ADR-266, as it was issued
    bend_names the flat pattern sheet as handbuilt-cad 8fd1bf9a4fb3 draws it (ADR-273, ADR-274); absent: a drawing from before, as it was issued
    cut_words  slots and cut-outs are called out and placed as handbuilt-cad's rule 81a says (ADR-308); absent: a drawing from before
    bend_places a size that depends on a bend prints the normal decimals (ADR-326); absent: a drawing from before
    unfolded the blank worked out from the bent model itself (vieweng.unfold, ADR-268): {'flat', 'radii', 'warnings'} or
             {'error'}; it is drawn when Fusion has no flat pattern or one that is not this model's (rule 86a, ADR-397)

Everything printed (MATERIAL, the tolerance block, notes, the bend table) is worked out from those every time, so a changed
answer or a changed model never leaves an old line behind. The model drives the drawing: no model is questioned, flagged or
stopped for its shape (rule 86, ADR-397). Checks compares the drawing with the model.

Plain Python: no Fusion, no OCP.
"""
import hashlib
import json
import math

from . import bendplaces, cutouts, slotstyle
from . import gauges as G
from .features import num
from .modelrule import same_numbers
from .units import bent, degrees_text, shown_units, tight

KEY = 'sheet_metal'
STOCK = (('sheet', 'Sheet'), ('bar', 'Flat bar'))
GRAIN = {'x': 'Across the sheet', 'y': 'Up the sheet'}     # only the engineer knows it (rule 85, ADR-313)
LONG_BEND_MM = 24 * G.IN    # longer bends get the wider angle tolerance (rule 77)
ARC_STEP = math.radians(5)


# ---------------------------------------------------------------- state
def data_of(props):
    """{'facts', 'answers'} of a sheet metal drawing, or None."""
    d = (props or {}).get(KEY)
    return d if isinstance(d, dict) and isinstance(d.get('facts'), dict) else None


_CACHE = {}


def state(props):
    """Everything the drawing needs, or None when the part is not sheet metal. Keys: facts, answers, material, row,
    k, radius, bends, blank, not_used (why Fusion's flat pattern is not the one drawn), questions, open (the first unanswered)."""
    d = data_of(props)
    if d is None:
        return None
    units = shown_units(props)
    taps = props.get('tapped')
    key = hashlib.sha1(json.dumps([d, units, taps, props.get('typed_sizes'), slotstyle.style(props), slotstyle.marks(props)], sort_keys=True).encode('utf-8')).hexdigest()
    if key not in _CACHE:
        if len(_CACHE) > 16:
            _CACHE.clear()
        _CACHE[key] = dict(_resolve(d, units, taps), key=key, bend_ends=bool(d.get('bend_ends')), named=bool(d.get('bend_names')), cuts=bool(d.get('cut_words')),
                           bend_places=bool(d.get('bend_places')), slots=slotstyle.style(props))
        from .flatface import with_pockets
        st = _CACHE[key] = with_pockets(_CACHE[key])
        for one in (st, st['other']) if slotstyle.by_middle(props) and st['cuts'] and st['blank'] else ():
            if one:
                one['blank'] = slotstyle.of_blank(one['blank'], props)
    return _CACHE[key]


def _resolve(d, units, taps=None):
    facts, answers, own = d['facts'], d.get('answers') or {}, d.get('unfolded') or {}
    t_mm = float(facts['thickness'])
    material = G.material_from_model(facts.get('material'), facts.get('rule'))       # the model's own, never picked here (ADR-319)
    questions = [_material_question(facts)] if material is None else []
    cut = answers.get('cut') if answers.get('cut') in G.CUT_PROCESSES else None
    from . import flatface
    flat, not_used = facts.get('flat') or own.get('flat'), []
    if facts.get('flat') and own.get('flat') and facts.get('k') and not flatface.same_blank(own['flat'], facts['flat']):       # the model's own blank is drawn (rule 86a)
        flat, not_used = own['flat'], differences(facts['flat'], own['flat'], units) or ['an edge, a hole or a bend is at another place']
    bends, blank = placed_flat(flat) if flat else ([], None)
    if len(facts.get('radii') or []) > 1 and facts.get('flat') and not not_used and own.get('flat'):
        for b, r in zip(bends, flatface.bend_radii_of(facts['flat'], own['flat'])):
            b['r'] = r
    row, stock = None, _stock(answers, material, cut)
    hits = G.match_gauge(material, t_mm) if material else []
    if material and (answers.get('stock') or cut in ('saw', 'machined') or len(hits) != 1):        # copper comes as both, so that one is asked
        questions.append({'key': 'stock', 'text': 'What is the blank cut from? Flat bar prints its thickness x width.',
                          'answer': stock, 'suggest': 'bar', 'choices': [list(c) for c in STOCK]})
    if stock == 'bar':
        row = _bar_row(material, t_mm, bends, blank) if material else None
    elif stock:
        row = G.as_modeled(hits[0], t_mm) if len(hits) == 1 else G.own_row(material, t_mm)
    questions.append({
        'key': 'cut', 'text': 'How is the flat blank cut? It sets the tolerance on cut edges and holes.',
        'answer': cut, 'suggest': 'laser',
        'choices': [[k, G.CUT_LABELS[k]] for k in G.CUT_PROCESSES]})
    radii = [float(r) for r in facts.get('radii') or [] if r]
    own_radii = own.get('radii') or []
    radius = float(facts['radius']) if facts.get('radius') else radii[0] if radii else own_radii[0] if len(own_radii) == 1 else None
    usual = G.MATERIALS[material['key']]['k'] if material else None
    k = float(facts['k']) if facts.get('k') else usual or 0.4
    st = {'facts': facts, 'answers': answers, 'material': material, 'row': row, 't_mm': t_mm, 'cut': cut, 'k': k,
          'k_from': 'model' if facts.get('k') else 'usual' if usual else None, 'radius': radius, 'bends': bends, 'blank': blank,
          'questions': questions, 'units': units, 'flat': flat, 'unfolded': own, 'not_used': not_used,
          'from_model': bool(own.get('flat')) and (not facts.get('flat') or bool(not_used))}
    st['face'] = _face(st) if blank else None
    # what the sheet says of the model's holes; None for a drawing from before they were kept (ADR-304)
    st['holes'] = flatface.hole_calls(st, taps) if blank and own.get('holes') is not None else None
    st['open'] = next((q['key'] for q in questions if not q['answer']), None)
    return st


def _stock(answers, material, cut):
    """'sheet', 'bar' or None (unanswered). A sawn blank is bar and any other is sheet unless the engineer says; copper
    comes as both, so it is asked (rule 75)."""
    if answers.get('stock') in dict(STOCK):
        return answers['stock']
    if cut == 'saw':
        return 'bar'
    return 'sheet' if material and G.MATERIALS[material['key']]['table'] else None


def _bar_width(bends, blank):
    """The width of the bar the blank is cut from: bends run across a bar, so it is the blank's size along the bend lines;
    else the short side. None with no flat pattern."""
    if blank is None:
        return None
    across = {b['upright'] for b in bends if not b['skew']}
    upright = across.pop() if len(across) == 1 else blank['w'] >= blank['h']
    return blank['h'] if upright else blank['w']


def _bar_row(material, t_mm, bends, blank):
    width = _bar_width(bends, blank)
    return G.bar_row(material, t_mm, width) if width else None


def _material_question(facts):
    """Not one to answer on the drawing: only Fusion says what the part is made of (ADR-319)."""
    named = ' / '.join(x for x in (facts.get('material'), facts.get('rule')) if x)
    return {'key': 'material', 'answer': None, 'suggest': None, 'choices': [],
            'text': '%s Set the material and the sheet metal rule in Fusion to the same one of these, then click Rebuild: %s.' % (
                'The model says "%s", which is not one sheet material SR Drawing knows.' % named if named
                else 'The model has no material set.', ', '.join(m['name'] for m in G.MATERIALS.values()))}


def answer(doc, key, value):
    """Keep one answer. value None clears it."""
    d = data_of(doc.properties)
    if d is None:
        raise ValueError('this drawing is not a sheet metal part')
    if key == 'material':
        raise ValueError('the material comes from the model: set it in Fusion, then click Rebuild')
    allowed = {'grain': set(GRAIN), 'stock': set(dict(STOCK)), 'cut': set(G.CUT_PROCESSES)}
    if key not in allowed:
        raise ValueError('answer one of: stock, cut, grain')
    ok = value in (None, '') or value in allowed[key]
    if not ok:
        raise ValueError('%r is not a choice for %s' % (value, key))
    answers = dict(d.get('answers') or {})
    if value in (None, ''):
        answers.pop(key, None)
    else:
        answers[key] = value
    doc.properties[KEY] = dict(d, answers=answers)
    return state(doc.properties)


def set_facts(doc, facts):
    """Facts from a new Fusion read. The answers stay. Returns True when the model changed."""
    d = data_of(doc.properties)
    if not facts:
        return False
    if d is not None and d['facts'] == facts:
        return False
    doc.properties[KEY] = dict({k: v for k, v in (d or {}).items() if k != 'unfolded'}, facts=facts, answers=dict((d or {}).get('answers') or {}))
    return True


def set_unfolded(doc, got):
    """Keep what `vieweng.unfold.unfold_step` made of the bent model."""
    d = data_of(doc.properties)
    if d is not None and got:
        doc.properties[KEY] = dict(d, unfolded=got)


def needs_unfolding(props):
    """True for a sheet metal part whose bent model was not unfolded yet (a drawing from before ADR-268, or a new model) and
    that has no flat pattern to draw."""
    d = data_of(props)
    return d is not None and not d['facts'].get('flat') and not d.get('unfolded')


ASKED = {'material': 'material', 'stock': 'sheet or bar', 'cut': 'how it is cut'}


def release_problems(props):
    """Why this drawing is not a release drawing yet: [] when it may go to the vault."""
    st = state(props)
    if st is None:
        return []
    if st['open'] == 'material':
        return [st['questions'][0]['text'].rstrip('.')]
    if st['open']:
        return ['answer the sheet metal questions first (%s): on the Sheet tab, click Answer the open question' % ', '.join(
            ASKED[q['key']] for q in st['questions'] if not q['answer'])]
    return []


def summary(props, doc=None):
    """What the editor shows: the questions in order with their choices, and the first open one. doc: the
    drawing, for the sheet numbers in the notes."""
    st = state(props)
    if st is None:
        return None
    return {'grain': st['answers'].get('grain') or '', 'grains': [list(g) for g in GRAIN.items()] if st['blank'] else [],
            'questions': st['questions'], 'open': st['open'],
            'flat': bool(st['blank']), 'no_flat': st['unfolded'].get('error') or '',
            'release': release_problems(props), 'notes': {w: note_rows(props, w, doc) for w in ('part', 'flat')}}


def warnings(props, doc=None):
    st = state(props)
    if st is None:
        return []
    out = ['sheet metal: ' + p for p in release_problems(props)]
    row = st['row']
    if row and row.get('bar') and not row['spec']:
        out.append('sheet metal: no standard is on file for %s flat bar, so MATERIAL names none' %
                   row['words'])
    if row and row['material'] == 'steel' and not row.get('bar') and not row.get('no_gauge'):
        out.append('sheet metal: the material says only %s, so no stock tolerance prints; name the grade in the model (A1011, A1008 or A653)' % row['words'])
    unread = [b['id'] for b in st['bends'] if bend_radius(st, b) is None]
    if unread and not mixed_radii(st):
        out.append('sheet metal: no inside radius was read for %s, so the drawing says NOT READ' % ', '.join(unread))
    if st['bends'] and st['k_from'] is None:
        out.append('sheet metal: no K was read from the model, so the bend table has no allowance and no deduction')
    out += ['sheet metal: ' + t for t in [k_note(props)] if t]
    if mixed_radii(st):
        out.append('sheet metal: the bends use more than one inside radius; the bend table says SEE MODEL')
    out += ['sheet metal: the model changed under a note you reworded: "%s"' % r['text'] for w in ('part', 'flat')
            for r in note_rows(props, w, doc) if r['stale'] and r['text']]
    out += ['sheet metal: the model gives other numbers than your words, so the drawing prints its own note instead of "%s"' % r['dropped']
            for w in ('part', 'flat') for r in note_rows(props, w, doc) if r.get('dropped')]
    if any(b['skew'] for b in st['bends']) and not st['bend_ends']:
        out.append('sheet metal: a bend line is not square to the blank; dimension it by hand')
    if st['holes']:
        unclear = {num(h['d'], st['units'], kind='dia') for h, c in zip(st['blank']['holes'], st['holes']['calls']) if c and c['see']}
        out += ['sheet metal: nobody can tell which \u2300%s hole is which on the flat pattern, or which side it shows, so the formed part\'s sheet sizes '
                'them; delete the flat pattern in Fusion to use the one from the model' % d for d in sorted(unclear)]
    for q in st['blank']['cuts'] if st.get('cuts') and st['blank'] else []:
        if q['odd']:
            out.append('sheet metal: the cutout at X %s, Y %s on the flat pattern has a curved side that is no arc, so its sizes do not fully give its shape; '
                       'its note points to the 3D model' % tuple(num((min(p[k] for p in q['poly']) + max(p[k] for p in q['poly'])) / 2, st['units']) for k in (0, 1)))
    for p in st['unsized'] if not st['from_model'] else []:
        out.append('sheet metal: one face is cut back more than the other%s (a pocket with no flat floor or at an edge, or a slanted edge), and no size '
                   'says how: add it by hand' % (' at X %s, Y %s on the flat pattern' % tuple(num(v, st['units']) for v in p) if p else ''))
    no_dir = [b['id'] for b in st['bends'] if not b['dir']]
    if st['named'] and no_dir:
        out.append('sheet metal: the flat pattern gives no direction for %s, so the bend table prints none' % ', '.join(no_dir))
    if st['from_model']:
        out += ['sheet metal: ' + w for w in st['unfolded'].get('warnings') or []]
    out += ['sheet metal: the flat pattern in Fusion is not what the bent model gives: %s. The sheet shows the model\'s own; update or delete the one in '
            'Fusion, because the cut file is made from it' % w for w in st['not_used']]
    if not st['flat']:
        out.append('sheet metal: no FLAT PATTERN sheet: %s. The formed views size the holes' % (
            'the bent model cannot be laid flat (%s)' % st['unfolded']['error'] if st['unfolded'].get('error') else 'the model has no flat pattern'))
    return out


# ---------------------------------------------------------------- printed text
def material_text(props):
    st = state(props)
    if st is None or st['row'] is None:
        return None
    return G.material_line(st['row'], st['units'])


def block_facts(props):
    """What the tolerance block needs from a sheet metal part, or None when the drawing is not one: how the blank is
    cut, whether it is bent, its thickness and the angle tolerance of a long bend (handbuilt-cad DRAWING-RULES 77)."""
    st = state(props)
    if st is None:
        return None
    long_bend = any(b['length'] > LONG_BEND_MM for b in st['bends'])
    return {'cut': st['cut'] if st['cut'] in G.CUT_PROCESSES else None, 'bends': bool(st['bends']), 't_mm': st['t_mm'],
            'angle': 2.0 if long_bend else None}


def mixed_radii(st):
    """The inside radii when the bends use more than one and nobody can tell which bend has which."""
    if st['bends'] and all(b.get('r') is not None for b in st['bends']):
        return []           # from the bent model, on Fusion's flat pattern too when the two are one blank (ADR-329)
    radii = st['facts'].get('radii') or []
    return radii if len(radii) > 1 else []


def bend_radius(st, b):
    return st['radius'] if b.get('r') is None else b['r']


def bend_radii(props):
    """Every bend's inside radius and the outside one that follows from the thickness, as the FLAT PATTERN sheet gives them;
    [] with no bend on that sheet or no radius known."""
    st = state(props)
    if st is None or not st['bends']:
        return []
    inside = mixed_radii(st) or [bend_radius(st, b) for b in st['bends']]
    return [v for r in inside if r for v in (float(r), float(r) + st['t_mm'])]


def own_callouts(props):
    """The inside radii that get a callout on the formed views: none when the bend note gives every bend the one radius, else each
    of them. The outside one follows from the thickness, so it never gets one (handbuilt-cad DRAWING-RULES 78, ADR-327)."""
    inside = sorted(set(bend_radii(props)[::2]))
    u = bent(state(props)['units']) if inside else None
    return inside if len({num(r, u, kind='rad') for r in inside}) > 1 else []


def bend_note(st):
    u = bent(st['units'])     # the radius as modeled (rule 83, ADR-295)
    angs = sorted({degrees_text(b['angle']) for b in st['bends']})
    said = {bend_radius(st, b) for b in st['bends']}
    if mixed_radii(st):
        r = 'INSIDE RADII %s PER MODEL.' % ', '.join('R' + num(x, u, kind='rad') for x in mixed_radii(st))
    elif None in said:          # never a made-up radius (rule 78)
        return ('ALL BENDS %s\u00b0. ' % angs[0] if len(angs) == 1 else 'BEND ANGLES PER BEND TABLE. ') + 'INSIDE RADIUS NOT READ FROM THE MODEL.'
    elif len({num(r, u, kind='rad') for r in said}) > 1:
        return ('ALL BENDS %s\u00b0. ' % angs[0] if len(angs) == 1 else 'BEND ANGLES PER BEND TABLE. ') + 'INSIDE RADII PER BEND TABLE.'
    else:
        r = 'R%s INSIDE UNLESS NOTED.' % num(bend_radius(st, st['bends'][0]), u, kind='rad')
    if len(angs) == 1:
        return 'ALL BENDS %s\u00b0, %s' % (angs[0], r)
    return 'BEND ANGLES PER BEND TABLE. ALL BENDS %s' % r


def k_note(props):
    """The Checks line for bends in a row that a slightly wrong K factor pushes out of the tolerance block (ADR-371), or None. The size
    across them prints the drawing's normal decimals (ADR-326), so that row of the block in force is the one read.
    Fusion works the flat pattern out from the K of its sheet metal rule, the one place for K, so the line says
    where to change it."""
    from . import annotate as A
    from .units import inch_places, mm_places, units_of
    st = state(props)
    if st is None:
        return None
    count, per_k = bendplaces.k_reach(st)
    inch = units_of(st['units']) == 'in'
    places = inch_places(st['units']) if inch else 1 if mm_places(st['units']) is None else mm_places(st['units'])
    row = next((t for t in A.block_tiers(props) if t['decimals'] == places), None)
    if not count or row is None:
        return None
    off = row['value'] * (G.IN if inch else 1.0) / per_k
    if off >= G.K_SPREAD:
        return None
    return ('%s between two edges of the part. A K factor off by %s moves those edges apart by more than the \u00b1%s of the tolerance '
            'block. Check K with a test bend and set it in the rule in Fusion (Sheet Metal tab, Modify, Sheet Metal Rules Library, '
            'right-click the rule, Edit)' % ('1 bend lies' if count == 1 else '%d bends lie' % count,
                            ('%.2f' % (math.ceil(off * 100 - 1e-9) / 100)).lstrip('0'), A._row_value(row, inch)))


def _face(st):
    """1 when the flat pattern sheet shows the side the formed part's top view shows, -1 the other side, None when nobody can
    tell (rule 80). A blank that is the same from both sides counts as the top view's."""
    from . import flatface
    own = st['unfolded']
    now = flatface.shown(st['facts'], own) if own.get('top') else None
    if now is None:
        return None
    return now['face'] or (1 if flatface.compare(now['flat'], own['flat'])[0] else None)


def formed_sheets(doc):
    """The numbers of the sheets that carry the formed part's sizes (rule 83)."""
    return [i for i, sh in enumerate(doc.sheets, 1) if any(e.get('type') in ('part_dims', 'dim', 'hole') for e in sh.get('elements') or [])
            and sh.get('id') not in ('flat', 'flat_other')]


def top_sheet(doc):
    """The number of the sheet the formed part's top view is on, or None."""
    from .viewsheet import view_geometry
    return next((i for i, sh in enumerate(doc.sheets if doc else [], 1) for e in sh.get('elements') or [] if e.get('type') == 'view' and
                 e.get('kind') not in ('detail', 'section') and ((view_geometry(e.get('geom')) or {}).get('name') or e.get('name')) == 'top'), None)


def _sheets_text(nos):
    """'SHEET 1', 'SHEETS 1 AND 2', 'SHEETS 1, 2 AND 4'."""
    nos = [str(n) for n in nos or [1]]
    return 'SHEET ' + nos[0] if len(nos) == 1 else 'SHEETS %s AND %s' % (', '.join(nos[:-1]), nos[-1])


def origin_on(st):
    """True when the blank's bottom-left 0,0 is on the metal (rule 81)."""
    return min(math.hypot(*p) for p in st['blank']['poly']) <= .05


def _generated(st, where, doc=None):
    """[(key, text)]: the notes the drawing starts with, on sheet 1 ('part') or the flat pattern sheet ('flat')."""
    out = []
    holes = bool(st['holes'] and st['holes']['told'])           # an older drawing keeps its words (ADR-304, ADR-308)
    cuts = st['blank']['cuts'] if st.get('cuts') and st['blank'] else []
    said = lambda many: ' AND '.join(w + many for w, have in (('HOLE', holes), ('CUTOUT', cuts)) if have)
    if where == 'flat':
        # a drawing issued before ADR-273 or ADR-271 keeps its words
        out.append(('cutting', 'FLAT PATTERN FOR CUTTING ONLY; FORMED DIMENSIONS ON %s GOVERN.' % (
            _sheets_text(formed_sheets(doc)) if st['named'] and doc else 'THE OTHER SHEETS' if st['named'] or 'top' in st['unfolded'] or 'error' in st['unfolded'] else 'SHEET 1') + (
            ' %s ARE SIZED AND PLACED HERE%s.' % (said('S'), ', BEFORE BENDING' if st['bends'] else '') if holes or cuts else '') + (
            ' SLOTS ARE LOCATED BY THEIR CENTERS.' if st['slots'] != 'radius' and any(q['kind'] == 'slot' for q in cuts) else '') + (
            ' ROUNDED CORNERS ARE LOCATED AS IF SHARP.' if any(q['sharp'] for q in cuts) else '')))
        if st['bends']:
            out.append(('lines', 'BEND LINES ARE BEND CENTER LINES (THIN DASHED).'))
        at = next((i for i, s in enumerate(doc.sheets, 1) if s.get('id') == 'flat_other'), None) if doc and st['other'] else None
        if at:
            many = sum(len(row) for row in (st['other']['blank']['holes'], st['other']['blank']['cuts'], st['other'].get('texts') or []))
            out.append(('other', '%d FEATURE%s CUT FROM THE OTHER FACE %s SIZED ON SHEET %d.' % (many, *(('', 'IS') if many == 1 else ('S', 'ARE')), at)))
    elif st['bends']:
        out.append(('bends', bend_note(st) + ' FORMED DIMENSIONS ARE TO OUTSIDE (MOLD LINE) SURFACES AND GOVERN.'))
        out.append(('k', '%sFLAT PATTERN AND BEND TABLE ON THE FLAT PATTERN SHEET.' % (
            said('') + ' SIZES AND LOCATIONS, ' if holes or cuts else '')))
    if where == 'part' and (holes or cuts) and not st['bends']:
        out.append(('holes', said('') + ' SIZES AND LOCATIONS ON THE FLAT PATTERN SHEET.'))
    return out


def note_rows(props, where, doc=None):
    """[{'key', 'text', 'generated', 'stale'}]: generated notes with the engineer's wording, then the added ones (rule
    100). generated: the drawing's own text, None for an added note. stale: reworded, and the drawing's own text has
    changed since."""
    st = state(props)
    if st is None:
        return []
    typed = (data_of(props).get('notes') or {}).get(where) or {}
    out = []
    for key, text in _generated(st, where, doc):
        edit = typed.get(key)
        old = edit['text'] if edit and not same_numbers(edit['text'], text) else None
        edit = None if old else edit            # the model's number, whatever was typed (ADR-319)
        out.append({'key': key, 'text': edit['text'] if edit else text, 'generated': text,
                    'stale': bool(edit) and edit.get('from') != text, 'dropped': old})
    return out + [{'key': k, 'text': v['text'], 'generated': None, 'stale': False}
                  for k, v in typed.items() if k.startswith('added')]


def set_note(doc, where, key, text):
    """The engineer's typing over the generated notes: text '' drops a generated note, None brings its own text back;
    key None adds a note, and an added note with no text is removed."""
    d = data_of(doc.properties)
    if d is None:
        raise ValueError('this drawing is not a sheet metal part')
    if where not in ('part', 'flat'):
        raise ValueError('notes are on: part, flat')
    typed = {w: dict(v) for w, v in (d.get('notes') or {}).items()}
    mine = typed.setdefault(where, {})
    own = dict(_generated(state(doc.properties), where, doc))
    text = None if text is None else ' '.join(str(text).split())
    if key is None:
        if not text:
            raise ValueError('type the note first')
        used = [int(k[5:]) for k in mine if k.startswith('added')]
        mine['added%d' % (max(used or [0]) + 1)] = {'text': text}
    elif key in own:
        if text is None or text == own[key]:
            mine.pop(key, None)
        elif not same_numbers(text, own[key]):
            raise ValueError('the numbers in this note come from the model: change the words only, or change the model in Fusion')
        else:
            mine[key] = {'text': text, 'from': own[key]}
    elif key in mine and key.startswith('added'):
        if text:
            mine[key] = {'text': text}
        else:
            mine.pop(key)
    else:
        raise ValueError('no note %r' % key)
    doc.properties[KEY] = dict(d, notes=typed)


def part_notes(props):
    """The notes on sheet 1."""
    return [r['text'] for r in note_rows(props, 'part') if r['text']]


def flat_notes(props, doc=None):
    """The notes on the flat pattern sheet."""
    return [r['text'] for r in note_rows(props, 'flat', doc) if r['text']]


# ---------------------------------------------------------------- the flat pattern
def _arc_pts(e):
    a0, a1 = float(e['a0']), float(e['a1'])
    n = max(2, int(math.ceil(abs(a1 - a0) / ARC_STEP)))
    lo, hi = sorted((a0, a1))
    quarters = [q * math.pi / 2 for q in range(math.ceil(lo / (math.pi / 2)), math.floor(hi / (math.pi / 2)) + 1)
                if lo + 1e-6 < q * math.pi / 2 < hi - 1e-6]
    angles = sorted({a0 + (a1 - a0) * i / n for i in range(n + 1)} | set(quarters), reverse=a1 < a0)
    return [(e['c'][0] + e['r'] * math.cos(a), e['c'][1] + e['r'] * math.sin(a)) for a in angles]     # to the real edge


def _edge_pts(e):
    k = e['kind']
    if k == 'line':
        return [tuple(e['a']), tuple(e['b'])]
    if k == 'circle':
        return [(e['c'][0] + e['r'] * math.cos(i * math.pi / 36), e['c'][1] + e['r'] * math.sin(i * math.pi / 36))
                for i in range(73)]
    if k == 'arc':
        return _arc_pts(e)
    return [tuple(p) for p in e['pts']]


def loop_points(edges):
    """One closed point list from a loop's edges, whatever order or direction they come in."""
    left = [_edge_pts(e) for e in edges]
    out = list(left.pop(0))

    def d(p, q):
        return math.hypot(p[0] - q[0], p[1] - q[1])
    while left:
        end = out[-1]
        i = min(range(len(left)), key=lambda j: min(d(end, left[j][0]), d(end, left[j][-1])))
        pts = left.pop(i)
        out += pts[1:] if d(end, pts[0]) <= d(end, pts[-1]) else pts[-2::-1]
    return out


def _turn(e, f):
    """An edge with every point through f, for the quarter turn and the shift to 0,0 (angle shift in f.turn)."""
    k = e['kind']
    if k == 'line':
        return {'kind': 'line', 'a': f(e['a']), 'b': f(e['b'])}
    if k == 'circle':
        return {'kind': 'circle', 'c': f(e['c']), 'r': e['r']}
    if k == 'arc':
        return {'kind': 'arc', 'c': f(e['c']), 'r': e['r'], 'a0': e['a0'] + f.turn, 'a1': e['a1'] + f.turn}
    return {'kind': 'curve', 'pts': [f(p) for p in e['pts']]}


def flat_placer(flat):
    """(f, w, h, outer edges): f lays a point of the flat pattern on the sheet, its bottom-left at 0,0 and its long side across."""
    outer = next((lp['edges'] for lp in flat['loops'] if lp.get('outer')), flat['loops'][0]['edges'])
    pts = loop_points(outer)
    w = max(p[0] for p in pts) - min(p[0] for p in pts)
    h = max(p[1] for p in pts) - min(p[1] for p in pts)
    turned = h > w * 1.02

    def rot(p):
        return (-float(p[1]), float(p[0])) if turned else (float(p[0]), float(p[1]))
    rp = [rot(p) for p in pts]
    x0, y0 = min(p[0] for p in rp), min(p[1] for p in rp)

    def f(p):
        q = rot(p)
        return (round(q[0] - x0, 5), round(q[1] - y0, 5))
    f.turn = math.pi / 2 if turned else 0.0
    return (f, h, w, outer) if turned else (f, w, h, outer)


def placed_flat(flat):
    """(bends, blank): the flat pattern with its bottom-left at 0,0 and its long side across the sheet.
    blank = {'w', 'h', 'outer': [edges], 'cutouts': [[edges]], 'poly', 'holes': [{'c', 'd'}], 'slots', 'openings',
    'cuts': `cutouts.read` of each slot and opening}."""
    f, w, h, outer = flat_placer(flat)
    loops = [[_turn(e, f) for e in lp['edges']] for lp in flat['loops'] if lp['edges'] is not outer]
    outer = [_turn(e, f) for e in outer]
    holes, slots, openings, cuts = [], [], [], []
    for lp in loops:
        c = _circle_of(lp)
        s = None if c else _slot_of(lp)
        (holes if c else slots if s else openings).append(c or s or lp)
        if not c:
            cuts.append(cutouts.read(lp))
    bends = []
    raw = [dict(b, p0=f(b['p0']), p1=f(b['p1'])) for b in flat.get('bends') or []]
    for i, b in enumerate(sorted(raw, key=lambda b: (_skew(b), not _upright(b), min(b['p0'][0], b['p1'][0]),
                                                     min(b['p0'][1], b['p1'][1]))), 1):
        p, q = sorted((b['p0'], b['p1']))
        bends.append({'id': 'B%d' % i, 'p0': p, 'p1': q, 'dir': None if b.get('up') is None else 'UP' if b['up'] else 'DOWN',
                      'angle': float(b['angle']), 'length': math.hypot(q[0] - p[0], q[1] - p[1]), 'skew': _skew(b),
                      'upright': _upright(b), 'r': b.get('r')})
    return bends, {'w': w, 'h': h, 'outer': outer, 'cutouts': loops, 'poly': loop_points(outer), 'holes': holes,
                   'slots': slots, 'openings': openings, 'cuts': cuts}


def _skew(b):
    dx, dy = abs(b['p1'][0] - b['p0'][0]), abs(b['p1'][1] - b['p0'][1])
    return min(dx, dy) > 1e-3 * max(dx, dy, 1e-9)


def _upright(b):
    return abs(b['p1'][1] - b['p0'][1]) > abs(b['p1'][0] - b['p0'][0])


def _circle_of(edges):
    """{'c', 'd'} when a cutout is a round hole (one circle, or arcs round one centre), else None."""
    if any(e['kind'] not in ('circle', 'arc') for e in edges):
        return None
    c, r = edges[0]['c'], edges[0]['r']
    if any(math.hypot(e['c'][0] - c[0], e['c'][1] - c[1]) > 0.01 or abs(e['r'] - r) > 0.01 for e in edges):
        return None
    return {'c': tuple(c), 'd': 2.0 * r}


def _slot_of(edges):
    """{'c', 'w', 'l', 'ends'} when a cutout is a full-round slot: two half circles joined by two lines."""
    arcs = []
    for e in edges:                     # a half circle may come in pieces
        if e['kind'] == 'arc':
            turn = abs(e['a1'] - e['a0'])
            old = next((a for a in arcs if math.dist(a['c'], e['c']) < 0.01 and abs(a['r'] - e['r']) < 0.01), None)
            if old:
                old['turn'] += turn
            else:
                arcs.append({'c': e['c'], 'r': e['r'], 'turn': turn})
    if len(arcs) != 2 or sum(e['kind'] == 'line' for e in edges) != 2 or abs(arcs[0]['r'] - arcs[1]['r']) > 0.01 or \
            any(e['kind'] not in ('arc', 'line') for e in edges) or any(abs(a['turn'] - math.pi) > 0.02 for a in arcs):
        return None
    (x0, y0), (x1, y1) = arcs[0]['c'], arcs[1]['c']
    w = 2.0 * arcs[0]['r']
    return {'c': ((x0 + x1) / 2, (y0 + y1) / 2), 'w': w, 'l': math.hypot(x1 - x0, y1 - y0) + w,
            'ends': [tuple(arcs[0]['c']), tuple(arcs[1]['c'])]}


def _inside(poly, p):
    hit = False
    for (x0, y0), (x1, y1) in zip(poly, poly[1:] + poly[:1]):
        if (y0 > p[1]) != (y1 > p[1]) and p[0] < (x1 - x0) * (p[1] - y0) / (y1 - y0) + x0:
            hit = not hit
    return hit


# ---------------------------------------------------------------- the bent model against Fusion's flat pattern (rule 86a)
def differences(flat, own, units):
    """What Fusion's flat pattern and the one of the unfolded model do not have in common, in words."""
    u, (had, mine), (bends, blank) = tight(units), placed_flat(flat), placed_flat(own)
    out = []
    if max(abs(mine['w'] - blank['w']), abs(mine['h'] - blank['h'])) > .1:
        out.append('its blank is %s x %s, the model gives %s x %s' % tuple(num(v, u) for v in (mine['w'], mine['h'], blank['w'], blank['h'])))
    if len(mine['cutouts']) != len(blank['cutouts']):
        out.append('it has %d cutouts, the model has %d' % (len(mine['cutouts']), len(blank['cutouts'])))
    elif not out and abs(_cut_area(mine) - _cut_area(blank)) > .002 * _cut_area(blank):
        out.append('the outline or a hole size is not the same')

    def count(rows, turned=False):
        return sorted((round(b['angle'], 1), (b['dir'] == 'UP') != turned) for b in rows)
    if all(b['dir'] for b in had) and count(had) not in (count(bends), count(bends, True)):        # Fusion may look at the other face of the sheet
        out.append('its bends are %s, the model has %s' % tuple(
            ', '.join('%g\u00b0' % a for a, _up in count(rows)) or 'none' for rows in (had, bends)))
    return out


def _cut_area(blank):
    def area(p):
        return abs(sum(a[0] * b[1] - b[0] * a[1] for a, b in zip(p, p[1:] + p[:1]))) / 2
    return area(blank['poly']) - sum(area(loop_points(lp)) for lp in blank['cutouts'])
