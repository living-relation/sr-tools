"""The finish note: the engineer picks a finish on the Sheet tab, fills in its details, and gets the words a shop and a military
buyer both know (ADR-389). It prints as a numbered note, `FINISH: ...`; there is no box for it in the title block.

`FINISHES` is the one table. A finish is pieces of text joined by commas; a piece whose detail is empty is left out, and a detail
that must be given prints as `[COLOR]` until it is, which `put` refuses. Every detail can also be typed freely. Every standard named
here has its line in `SOURCES`: what was read, and where. A standard is named without its revision letter. Plain Python.
"""
import re

PREFIX = 'FINISH: '
_NOTE = re.compile(r'\s*FINISH(ES)?\s*:', re.I)
_FIELD = re.compile(r'\{(\w+)\}')


def _f(name, label, choices=(), must=False, example=''):
    """One detail. choices: (words that print, what they mean in plain words); the engineer may always type other words."""
    return {'name': name, 'label': label, 'must': must, 'example': example,
            'choices': [list(c) if isinstance(c, tuple) else [c, ''] for c in choices]}


_STD = ' PER AMS-STD-595'
COLOR = _f('color', 'Color', (
    'BLACK', 'WHITE', 'GRAY',
    ('BLACK NO. 17038' + _STD, 'gloss'), ('BLACK NO. 27038' + _STD, 'semigloss'), ('BLACK NO. 37038' + _STD, 'flat'),
    ('WHITE NO. 17875' + _STD, 'gloss'), ('WHITE NO. 27875' + _STD, 'semigloss'), ('WHITE NO. 37875' + _STD, 'flat'),
    ('GRAY NO. 16187' + _STD, 'gloss'), ('GRAY NO. 26231' + _STD, 'semigloss'), ('GRAY NO. 36231' + _STD, 'flat'),
    ('RED NO. 11120' + _STD, 'gloss, safety red'), ('ORANGE NO. 12300' + _STD, 'gloss, safety orange'),
    ('YELLOW NO. 13591' + _STD, 'gloss, safety yellow'), ('GREEN NO. 14120' + _STD, 'gloss, safety green'),
    ('BLUE NO. 15092' + _STD, 'gloss, safety blue'), ('OLIVE DRAB NO. 34088' + _STD, 'flat')), True, 'BLUE, RAL 5015')
DYE = _f('color', 'Dye color', ('BLACK', 'BLUE', 'RED', 'GOLD', 'GREEN'), True, 'BLACK')
GLOSS = _f('gloss', 'Gloss', ('GLOSS', 'SEMIGLOSS', ('LUSTERLESS', 'flat')))
MASK = _f('mask', 'Keep free of finish', ('THREADED HOLES', 'ALL THREADS', 'GROUND CONTACT AREAS'), example='THREADED HOLES')
MORE = _f('more', 'Other details', example='ANYTHING ELSE')
_CHEM = 'CHEMICAL CONVERSION COAT PER MIL-DTL-5541, TYPE II, CLASS 1A'
PREP = _f('prep', 'First step', ((_CHEM, 'aluminum, no hex chrome'), ('ZINC PHOSPHATE PER TT-C-490, TYPE I', 'steel'), 'ABRASIVE BLAST'),
          example='ABRASIVE BLAST')


def _thick(must=False, *choices, example='.002 IN'):
    return _f('thick', 'Thickness', choices, must, example)


def _type(*choices):
    return _f('type', 'Type', choices, True)


def _class(*choices):
    return _f('class', 'Class', choices, True)


def _grade(*choices):
    return _f('grade', 'Grade', choices, True)


PAINT, ALUMINUM, STEEL, PLATE, LOOK = 'Powder coat and paint', 'Aluminum', 'Steel and stainless', 'Plating', 'Appearance and other'
_PREP, _COLOR, _GLOSS, _THICK = '{prep}, THEN', 'COLOR {color}', '{gloss}', '{thick} THICK'
_CHEM_CLASS = _class(('CLASS 1A', 'most corrosion protection, painted or bare'), ('CLASS 3', 'thinner, conducts electricity'))
_CHEM_TYPE = _type(('TYPE II', 'no hex chrome'), ('TYPE I', 'contains hex chrome'))

# (key, group, name in the list, pieces of the note, details)
FINISHES = [
    ('powder', PAINT, 'Powder coat', ['POWDER COAT', _COLOR, _GLOSS, _THICK], [COLOR, GLOSS, _thick(False, ('.004 TO .010 IN', 'usual')), PREP]),
    ('powder_mil', PAINT, 'Powder coat, military', ['POWDER COAT PER MIL-PRF-24712', '{type}', '{class}', _COLOR, _GLOSS, _THICK], [
        _type(('TYPE III', 'TGIC polyester'), ('TYPE I', 'epoxy'), ('TYPE II', 'epoxy, zinc-rich'), ('TYPE IV', 'epoxy-polyester hybrid')),
        _class(('CLASS 3', 'outdoors, one coat'), ('CLASS 4', 'indoors, one coat'), ('CLASS 1', 'outdoors, first of two coats'),
               ('CLASS 2', 'outdoors, top of two coats')),
        COLOR, GLOSS, _thick(False, ('.004 TO .010 IN', 'the standard\'s range')), PREP]),
    ('paint', PAINT, 'Wet paint', ['PRIME WITH {primer}', '{paint}', _COLOR, _GLOSS, _THICK], [
        _f('paint', 'Paint', ('PAINT', 'EPOXY PAINT', 'POLYURETHANE PAINT', 'ENAMEL PAINT'), True, 'PAINT'), COLOR, GLOSS,
        _f('primer', 'Primer', ('EPOXY PRIMER', 'ZINC-RICH PRIMER'), example='EPOXY PRIMER'), _thick(), PREP]),
    ('paint_mil', PAINT, 'Wet paint, military epoxy and polyurethane', [
        'EPOXY PRIMER PER MIL-PRF-23377', '{ptype}', '{pclass}', 'THEN POLYURETHANE TOPCOAT PER MIL-PRF-85285', '{type}', '{class}', _COLOR, _GLOSS], [
        _f('ptype', 'Primer type', (('TYPE I', 'standard'), ('TYPE II', 'low infrared reflectance')), True),
        _f('pclass', 'Primer class', (('CLASS N', 'no chromate'), ('CLASS C1', 'barium chromate'), ('CLASS C2', 'strontium chromate')), True),
        _type(('TYPE I', 'aircraft'), ('TYPE II', 'ground support equipment'), ('TYPE III', 'aircraft and equipment, low solvent'),
              ('TYPE IV', 'long outdoor life')),
        _class(('CLASS H', 'high solids'), ('CLASS W', 'water-borne')), COLOR, GLOSS, PREP]),
    ('carc', PAINT, 'Chemical agent resistant paint (CARC)', ['CHEMICAL AGENT RESISTANT COATING SYSTEM PER MIL-DTL-53072', _COLOR], [COLOR, PREP]),

    ('anodize', ALUMINUM, 'Anodize, clear', ['ANODIZE PER MIL-PRF-8625, TYPE II, CLASS 1', _THICK], [_thick(example='.0004 IN')]),
    ('anodize_color', ALUMINUM, 'Anodize, colored', ['ANODIZE PER MIL-PRF-8625, TYPE II, CLASS 2', _COLOR, _THICK], [DYE, _thick(example='.0004 IN')]),
    ('hard', ALUMINUM, 'Hard anodize, not dyed', ['HARD ANODIZE PER MIL-PRF-8625, TYPE III, CLASS 1', _THICK],
     [_thick(False, ('.002 \u00b1.0004 IN', 'the standard\'s own'))]),
    ('hard_color', ALUMINUM, 'Hard anodize, colored', ['HARD ANODIZE PER MIL-PRF-8625, TYPE III, CLASS 2', _COLOR, _THICK],
     [DYE, _thick(False, ('.002 \u00b1.0004 IN', 'the standard\'s own'))]),
    ('anodize_thin', ALUMINUM, 'Anodize, thin', ['ANODIZE PER MIL-PRF-8625', '{type}', 'CLASS 1'], [
        _type(('TYPE IIB', 'thin sulfuric acid'), ('TYPE IC', 'no chromic acid'), ('TYPE I', 'chromic acid'), ('TYPE IB', 'chromic acid, low voltage'))]),
    ('chem_clear', ALUMINUM, 'Clear Alodine (chem film)', ['CHEMICAL CONVERSION COAT PER MIL-DTL-5541', '{type}', '{class}', 'COLORLESS'],
     [_CHEM_TYPE, _CHEM_CLASS]),
    ('chem', ALUMINUM, 'Alodine (chem film), any color', ['CHEMICAL CONVERSION COAT PER MIL-DTL-5541', '{type}', '{class}'], [_CHEM_TYPE, _CHEM_CLASS]),

    ('black_oxide', STEEL, 'Black oxide', ['BLACK OXIDE PER MIL-DTL-13924', '{class}', 'WITH {oil}'], [
        _class(('CLASS 1', 'carbon and low-alloy steel, iron'), ('CLASS 4', '300-series stainless'),
               ('CLASS 2', 'some stainless, tempered below 900 \u00b0F'), ('CLASS 3', 'stainless tempered at 900 \u00b0F or more')),
        _f('oil', 'Oil or wax', (('SUPPLEMENTARY PRESERVATIVE PER MIL-PRF-16173, GRADE 3', 'thin rust preventive'), 'OIL'))]),
    ('phosphate', STEEL, 'Phosphate', ['PHOSPHATE COAT PER MIL-DTL-16232', '{type}', '{class}'], [
        _type(('TYPE Z', 'zinc'), ('TYPE M', 'manganese')),
        _class(('CLASS 2', 'with oil'), ('CLASS 3', 'no oil or other treatment'), ('CLASS 1', 'other treatment, give it below'),
               ('CLASS 4', 'dyed or converted, then treated'))]),
    ('zinc', STEEL, 'Zinc plate', ['ZINC ELECTROPLATE PER ASTM B633', '{type}', '{class}'], [
        _type(('TYPE III', 'colorless chromate'), ('TYPE II', 'colored chromate'), ('TYPE V', 'colorless, no chromate'), ('TYPE VI', 'colored, no chromate'),
              ('TYPE I', 'as plated'), ('TYPE IV', 'phosphate')),
        _f('class', 'Service class', (('FE/ZN 5 (SC 1)', '5 \u00b5m, mild'), ('FE/ZN 8 (SC 2)', '8 \u00b5m, moderate'), ('FE/ZN 12 (SC 3)', '12 \u00b5m, severe'),
                                      ('FE/ZN 25 (SC 4)', '25 \u00b5m, very severe')), True)]),
    ('zinc_nickel', STEEL, 'Zinc-nickel plate', ['ZINC-NICKEL PLATE PER AMS 2417', _THICK, 'WITH {after}'], [
        _thick(True, '.0004 TO .0007 IN', example='.0005 IN'), _f('after', 'Treatment after', ('CHROMATE TREATMENT', 'PHOSPHATE TREATMENT'))]),
    ('cadmium', STEEL, 'Cadmium plate', ['CADMIUM PLATE PER AMS-QQ-P-416', '{type}', '{class}'], [
        _type(('TYPE II', 'chromate'), ('TYPE I', 'as plated'), ('TYPE III', 'phosphate')),
        _class(('CLASS 1', '.0005 in'), ('CLASS 2', '.0003 in'), ('CLASS 3', '.0002 in'))]),
    ('galvanize', STEEL, 'Hot-dip galvanize', ['HOT-DIP GALVANIZE PER {spec}'],
     [_f('spec', 'Standard', (('ASTM A123', 'parts and weldments'), ('ASTM A153', 'hardware')), True)]),
    ('passivate', STEEL, 'Passivate stainless', ['PASSIVATE PER ASTM A967', '{method}'],
     [_f('method', 'Bath', ['NITRIC %d' % n for n in range(1, 6)] + ['CITRIC %d' % n for n in range(1, 6)], example='LEFT TO THE SHOP')]),
    ('passivate_ams', STEEL, 'Passivate stainless, aerospace', ['PASSIVATE PER AMS 2700', '{method}', '{class}'], [
        _f('method', 'Method', (('METHOD 1', 'nitric acid'),), True), _f('class', 'Class', ('CLASS 4',))]),
    ('electropolish', STEEL, 'Electropolish stainless', ['ELECTROPOLISH PER ASTM B912'], []),

    ('en', PLATE, 'Electroless nickel', ['ELECTROLESS NICKEL PLATE PER ASTM B733', '{sc}', '{class}'], [
        _f('sc', 'Service condition', (('SC 1', '.0002 in'), ('SC 2', '.0005 in'), ('SC 3', '.001 in'), ('SC 4', '.003 in'), ('SC 0', '0.1 \u00b5m')), True),
        _class(('CLASS 1', 'as plated'), ('CLASS 2', 'heat treated, hardest'), ('CLASS 3', 'steel, baked'), ('CLASS 4', 'heat-treatable aluminum'),
               ('CLASS 5', 'other aluminum'), ('CLASS 6', 'titanium'))]),
    ('nickel', PLATE, 'Nickel, corrosion protection', ['NICKEL PLATE PER AMS-QQ-N-290, CLASS 1', '{grade}'], [
        _grade(('GRADE C', '.0010 in'), ('GRADE A', '.0016 in'), ('GRADE B', '.0012 in'), ('GRADE D', '.0008 in'), ('GRADE E', '.0006 in'),
               ('GRADE F', '.0004 in'), ('GRADE G', '.0002 in'))]),
    ('nickel_eng', PLATE, 'Nickel, build-up or wear', ['NICKEL PLATE PER AMS-QQ-N-290, CLASS 2', _THICK], [_thick(True)]),
    ('chrome', PLATE, 'Chrome, decorative', ['CHROME PLATE PER AMS 2460, CLASS 1', '{type}'], [_type(('TYPE I', 'bright'), ('TYPE II', 'satin'))]),
    ('hard_chrome', PLATE, 'Hard chrome', ['HARD CHROME PLATE PER AMS 2460, CLASS 2', _THICK], [_thick(True)]),
    ('copper', PLATE, 'Copper', ['COPPER PLATE PER AMS 2418', '{class}'],
     [_class(('CLASS 1', '.0010 in'), ('CLASS 2', '.0005 in'), ('CLASS 3', '.0002 in'), ('CLASS 4', '.0001 in'))]),
    ('tin', PLATE, 'Tin', ['TIN PLATE PER ASTM B545', _THICK], [_thick(True, example='.0003 IN')]),
    ('silver', PLATE, 'Silver', ['SILVER PLATE PER ASTM B700', '{type}', '{grade}', '{class}', _THICK], [
        _type(('TYPE 1', '99.9 % silver'), ('TYPE 2', '99.0 %'), ('TYPE 3', '98.0 %')),
        _grade(('GRADE A', 'matte'), ('GRADE B', 'bright'), ('GRADE C', 'polished'), ('GRADE D', 'semibright')),
        _class(('CLASS S', 'chromate against tarnish'), ('CLASS N', 'no treatment')), _thick(True, example='.0002 IN')]),
    ('gold', PLATE, 'Gold', ['GOLD PLATE PER MIL-DTL-45204', '{type}', '{grade}', '{class}'], [
        _type(('TYPE II', '99.0 % gold, hard'), ('TYPE I', '99.7 %'), ('TYPE III', '99.9 %, soft: grade A only')),
        _grade(('GRADE C', '130 to 200 Knoop'), ('GRADE A', '90 Knoop or less'), ('GRADE B', '91 to 129 Knoop'), ('GRADE D', '201 Knoop or more')),
        _class(('CLASS 1', '.00005 in'), ('CLASS 00', '.00002 in'), ('CLASS 0', '.00003 in'), ('CLASS 2', '.0001 in'), ('CLASS 3', '.0002 in'),
               ('CLASS 4', '.0003 in'), ('CLASS 5', '.0005 in'), ('CLASS 6', '.0015 in'))]),

    ('blast', LOOK, 'Bead blast', ['BEAD BLAST TO A UNIFORM NON-DIRECTIONAL FINISH', '{media}'], [_f('media', 'Beads or roughness', example='100 MICROINCH RA')]),
    ('brushed', LOOK, 'Brushed stainless', ['NO. 4 FINISH PER ASTM A480', 'GRAIN {grain}'],
     [_f('grain', 'Grain runs', ('PARALLEL TO THE LONG EDGE', 'PARALLEL TO THE SHORT EDGE'), example='PARALLEL TO THE LONG EDGE')]),
    ('dry_film', LOOK, 'Dry film lubricant', ['HEAT-CURED SOLID FILM LUBRICANT PER MIL-PRF-46010', _COLOR], [_f('color', 'Color', example='BLACK')]),
    ('other', LOOK, 'Other finish', ['{words}'], [_f('words', 'Finish', must=True, example='WHAT IS DONE, AND PER WHICH STANDARD')]),
]
for _row in FINISHES:                       # every finish can keep areas free and take more words
    _row[3].extend(['KEEP {mask} FREE OF FINISH', '{more}'])
    _row[4].extend([MASK, MORE])
    if PREP in _row[4]:
        _row[3].insert(0, _PREP)
BY_KEY = {row[0]: row for row in FINISHES}

# What was read for each standard (2026-12-30), by its number as the notes name it.
SOURCES = {
    'MIL-PRF-24712': 'MIL-PRF-24712B (2014), 1.2 and 3: types, classes, film 4 to 10 mils (everyspec.com)',
    'MIL-PRF-23377': 'MIL-PRF-23377K, 1.2: types and classes (chemsol.com)',
    'MIL-PRF-85285': 'MIL-PRF-85285E, 1.2: types and classes, color by number (chemsol.com)',
    'MIL-DTL-53072': 'MIL-STD-171F, organic finishes: how to apply the chemical agent resistant system',
    'MIL-PRF-8625': 'MIL-A-8625F with Amendment 1, 1.2, 3.7.2.1, 6.2; NASA PRC-5006 for the words on a drawing; MIL-PRF-8625 took its place in 2020 (globalspec.com)',
    'MIL-DTL-5541': 'MIL-DTL-5541F, 1.2, 6.2, 6.5; NASA PRC-5005 for the words on a drawing',
    'TT-C-490': 'MIL-STD-171F, 5.1.1: Type I, zinc phosphate before paint',
    'AMS-STD-595': 'SAE AMS-STD-595, which took the place of FED-STD-595 in 2017; the numbers from MIL-C-24712A and MIL-STD-171F',
    'MIL-DTL-13924': 'MIL-DTL-13924D, 1.2: classes by metal',
    'MIL-PRF-16173': 'MIL-DTL-16232, 1.2: the oil after a phosphate or black oxide coat, Grade 3',
    'MIL-DTL-16232': 'MIL-DTL-16232, 1.2: types and classes',
    'ASTM B633': 'ASTM B633-23, scope and tables: types and service classes',
    'AMS 2417': 'MIL-STD-171F, 1.9.6: thickness and treatment after',
    'AMS-QQ-P-416': 'AMS-QQ-P-416, 1.2: types and classes (MIL-STD-171F names it)',
    'ASTM A123': 'ASTM A123 scope: products', 'ASTM A153': 'ASTM A153 scope: hardware',
    'ASTM A967': 'ASTM A967, scope and tables: nitric and citric baths; the shop chooses unless the buyer does',
    'AMS 2700': 'MIL-STD-171F, 5.4.1; NASA: Method 1 nitric acid, Class 4',
    'ASTM B912': 'ASTM B912 scope: passivation of stainless steels by electropolishing',
    'ASTM B733': 'ASTM B733, classes and service conditions',
    'AMS-QQ-N-290': 'NASA PRC-5004: classes and grades',
    'AMS 2460': 'AMS 2460 took the place of the cancelled AMS-QQ-C-320; classes and types the same (armoloy.com)',
    'AMS 2418': 'AMS 2418: classes', 'ASTM B545': 'MIL-STD-171F names it; its own classes were not read, so the thickness is given',
    'ASTM B700': 'ASTM B700, scope: types, grades, classes', 'MIL-DTL-45204': 'MIL-DTL-45204D, 1.2 and 3: types, grades, classes',
    'ASTM A480': 'ASTM A480 No. 4: general purpose polished finish (assda.asn.au)',
    'MIL-PRF-46010': 'MIL-PRF-46010: heat-cured solid film lubricant',
}


def _clean(text):
    return ' '.join(str(text or '').split())


def _unsaid(field):
    return '[%s]' % field['label'].upper()


def words(key, values=None):
    """{'text': the note as it would print, 'missing': [details still to be given]}."""
    if key not in BY_KEY:
        raise ValueError('no finish %r' % (key,))
    _key, _group, _label, pieces, fields = BY_KEY[key]
    given = {f['name']: _clean((values or {}).get(f['name'])).upper() for f in fields}
    missing = [f for f in fields if f['must'] and not given[f['name']]]
    given.update({f['name']: _unsaid(f) for f in missing})
    said = [_FIELD.sub(lambda m: given[m.group(1)], p) for p in pieces if all(given[n] for n in _FIELD.findall(p))]
    return {'text': PREFIX + ', '.join(said).replace('THEN, ', 'THEN '), 'missing': [f['label'] for f in missing]}


def find(doc):
    """The numbered note that gives the finish, or None."""
    return next((n for n in doc.notes if _NOTE.match(n.get('text') or '')), None)


def text_of(doc):
    """(words, own): the finish note's text, else a text note the engineer typed on a sheet that starts with FINISH: (own is then
    True: it is changed where it stands), else ''."""
    note = find(doc)
    if note:
        return note['text'], False
    from .richtext import plain_text
    texts = (plain_text(el.get('paras') or []) for s in doc.sheets for el in s.get('elements') or [] if el.get('type') == 'text_note')
    return next(((t, True) for t in texts if _NOTE.match(t)), ('', False))


def put(doc, args):
    """The finish note, only ever the engineer's pick. text: its words, as picked or typed over; key and values: the pick they came
    from, kept so one detail can be changed later. Empty text takes the note off."""
    from .commands import _cmd_add_note, _cmd_delete_note, _cmd_edit_note
    from .model import home_sheet
    key, values = args.get('key') or '', {k: _clean(v) for k, v in (args.get('values') or {}).items() if _clean(v)}
    text = _clean(args.get('text') if args.get('text') is not None or not key else words(key, values)['text'])
    text = _clean(_NOTE.sub('', text, count=1))
    note = find(doc)
    if not text:
        return _cmd_delete_note(doc, {'key': note['key']}) if note else {'removed': False, 'key': None}
    if not note and text_of(doc)[1]:
        raise ValueError('The finish is a text note on the sheet already. Change it there.')
    open_ones = sorted({f['label'] for row in FINISHES for f in row[4] if _unsaid(f) in text.upper()})
    if open_ones:
        raise ValueError('The finish note still needs: %s.' % ', '.join(open_ones))
    if note:
        out = _cmd_edit_note(doc, {'key': note['key'], 'text': PREFIX + text})
    else:
        out = _cmd_add_note(doc, {'text': PREFIX + text, 'sheet': home_sheet(doc)})
        note = find(doc)
    note.pop('finish', None)
    if key in BY_KEY:
        note['finish'] = {'key': key, 'values': values}
    return out


def summary(doc):
    """What the Sheet tab shows: the list, the words on the drawing, and the pick they still say."""
    text, own = text_of(doc)
    pick = (find(doc) or {}).get('finish') or {}
    if pick.get('key') not in BY_KEY or words(pick['key'], pick.get('values'))['text'] != text:
        pick = {}                   # typed over since: the words stand, not the pick
    return {'text': text, 'own': own, 'key': pick.get('key', ''), 'values': pick.get('values') or {},
            'choices': [{'key': k, 'group': g, 'label': label, 'fields': fields} for k, g, label, _p, fields in FINISHES]}
