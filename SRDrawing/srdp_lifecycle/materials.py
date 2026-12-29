"""A made part's material counts once an engineer confirmed it in SR Tools (ADR-368, ADR-201): which parts still wait, the
words for each, and the short list to pick from.

Fusion cannot tell a chosen material from the one it gave by itself: every new body and every imported STEP gets the default
of that PC on that day, and nothing in the file says who set it. So SR Tools keeps its own record on the part (the material
confirmed in its window or in the Save to vault window) and asks whenever the part has no record or another material than
the recorded one. The drawing keeps printing what the model has (ADR-367: the model by default); it is Save to vault that
waits for the confirmation. A material chosen in a window goes into the Fusion model, so the title block, the BOM and the
vault all read it from there (ADR-134, ADR-319). A material changed on sparkCAD's Data Card is set the same way, on one approval (ADR-224).
SR Tools never sets or guesses a material by itself. Plain Python.
"""
import re

from . import part_numbers

# Fusion's own library names of what shops use most, offered first. Names a PC does not have are left out.
COMMON = (
    'Aluminum 6061', 'Aluminum 5052 H32', 'Aluminum 7075', 'Stainless Steel AISI 304', 'Stainless Steel 316L',
    'Steel, Mild', 'Steel AISI 1018 106 HR', 'Steel, Alloy', 'HP 3D HR CB PA 12 (with HP Jet Fusion 580 Color 3D Printer)',
    'Nylon 12 (with Formlabs Fuse 1 3D Printer)', 'Nylon 6', 'Nylon 6/6', 'ABS Plastic', 'PC/ABS Plastic', 'PET Plastic',
    'Polycarbonate, Clear', 'Polyethylene, High Density', 'Acetal Resin, Black', 'Acetal Resin, White', 'Acrylic, Clear',
    'PEEK', 'Polytetrafluoroethylene', 'Rubber, Silicone', 'Rubber, Nitrile', 'Brass', 'Bronze', 'Copper', 'FR4')
NEEDED_BY = ('PRT',)


def several(rec):
    """True when the solids of one part have more than one material."""
    return (rec.get('material_count') or 0) > 1


def confirmed(rec):
    """True when an engineer confirmed the very material the part has now. A read that does not say (an older one) counts
    as before ADR-368: every material but Fusion's default."""
    return rec.get('material_confirmed') is not False


def needs(rec):
    """True for a part that carries a material of its own: a made part (ADR-201). Hardware, assemblies and circuit boards (ADR-386) do not."""
    if rec.get('board'):
        return False
    c = part_numbers.classify(rec)
    return c['source'] == 'made' and c['kind'] in NEEDED_BY


def missing(records):
    """The made parts whose material does not count yet, in tree order: none or Fusion's default (ADR-201), several in one
    part, or one that no engineer confirmed (ADR-368)."""
    return [rec for rec in records if needs(rec) and (
        not (rec.get('material') or '').strip() or rec.get('material_soft') or several(rec) or not confirmed(rec))]


def has(rec):
    """The one material the part's file has that may be offered for a yes: '' for none, Fusion's default or several."""
    return '' if rec.get('material_soft') or several(rec) else (rec.get('material') or '').strip()


def lacks(rec):
    """What is wrong with the material of one of `missing`, in a few words."""
    if several(rec):
        return 'its solids have %d materials (%s); one part has one material' % (rec['material_count'], rec.get('material') or '')
    if not has(rec):
        return 'no material'
    return 'nobody confirmed its material %s yet' % has(rec)


def line(rec):
    """The line that stops Save to vault for one of `missing`."""
    return '%s: %s%s' % (rec.get('name') or '', lacks(rec), where(rec))


def where(rec):
    """Where a linked part's material is put right: its own design, never the assembly it is linked into. '' for a part of this
    design."""
    if not rec.get('is_linked'):
        return ''
    return '; set it in its own design' if not has(rec) else '; open its own design and click SR Drawing'


# What a description may call a material, and what Fusion's material names call it. Only words that mean nothing else: a
# steel grade that is only a number (304, 1018) may be a size or a job number (the lesson of ADR-347).
_KINDS = (
    ('stainless steel', r'stainless|\bsst?\b|\b18-8\b|\b17-4\b'),
    ('steel', r'\bsteel\b|\ba36\b|\bcrs\b|\bhrs\b'),
    ('aluminum', r'alumini?um|\b6061\b|\b6063\b|\b5052\b|\b7075\b|\bmic-?6\b'),
    ('brass', r'\bbrass\b'), ('bronze', r'\bbronze\b'), ('copper', r'\bcopper\b'), ('titanium', r'\btitanium\b'),
    ('acrylic', r'\bacrylic\b|\bpmma\b|\bplexiglas'), ('polycarbonate', r'polycarbonate|\blexan\b'),
    ('nylon', r'\bnylon\b|\bpa ?-?(?:6|11|12|66)\b'), ('acetal', r'\bacetal\b|\bdelrin\b|\bpom\b'),
    ('ABS', r'\babs\b'), ('PLA', r'\bpla\b'), ('PETG', r'\bpetg?\b'),
    ('polyethylene', r'polyethylene|\bhdpe\b|\buhmw\b'), ('PTFE', r'\bptfe\b|\bteflon\b|polytetrafluoroethylene'),
    ('PEEK', r'\bpeek\b'), ('rubber', r'\brubber\b|\bsilicone\b|\bnitrile\b|\bepdm\b|\bneoprene\b'),
    ('wood', r'\bwood\b|\bplywood\b|\bmdf\b'), ('FR4', r'\bfr-?4\b|\bg-?10\b'))
_KINDS = tuple((kind, re.compile(rx, re.I)) for kind, rx in _KINDS)


def kinds(text):
    """The materials a text names, as a set. "Stainless steel" is not steel."""
    text = str(text or '')
    found = {kind for kind, rx in _KINDS if rx.search(text)}
    if 'stainless steel' in found and not _KINDS[1][1].search(re.sub(r'(?i)stainless[ -]?steel', ' ', text)):
        found.discard('steel')
    return found


def says_another(rec):
    """A question, never a stop (ADR-368): the description of a made part names one material and the model has another.
    "SPACER, STEEL FRAME" may rightly be aluminum, so only the engineer can say. '' when nothing differs."""
    material = has(rec)
    named = differs(rec.get('description'), material) if material and needs(rec) else ''
    return 'the description says %s, the material in Fusion is %s: check which is right' % (named, material) if named else ''


def differs(description, material):
    """What the description calls the part's material when that is another kind than `material`, or ''."""
    made_of, named = kinds(material), kinds(description)
    return ' and '.join(sorted(named)) if named and made_of and not named & made_of else ''


def ask_rows(records, renames):
    """The approval window's rows: the names to change (naming.proposals) plus every part whose material can be set
    here, in tree order. stops: Save to vault waits for it; the rest are changes from sparkCAD's Data Card the engineer may
    leave out (ADR-260). A linked part is left out: its material is set in its own design."""
    here = {r.get('id'): r for r in missing(records) if not r.get('is_linked')}
    by_id = {r['id']: r for r in renames}
    rows = []
    for rec in records:
        row = by_id.get(rec.get('id'))
        # What the file calls itself now: the new description leaves material words out (ADR-169), so the question about
        # a name that says another material is asked from this (work Fusion, 2026-12-26).
        said = '%s %s' % (rec.get('name') or '', rec.get('description') or '')
        told = '' if rec.get('is_linked') else rec.get('vault_material') or ''     # sparkCAD's, set on approval (ADR-224)
        extra = {'vault_material': told, 'material_now': '' if rec.get('material_soft') else rec.get('material') or ''} \
            if told else {}
        needs = rec.get('id') in here and not told      # sparkCAD names it: nothing to pick
        if row:
            rows.append(dict(row, rename=True, needs_material=needs, material_has=has(rec) if needs else '', said=said,
                             stops=row['stops'] or rec.get('id') in here, **extra))
        elif needs or told:
            number = (rec.get('part_number') or '').strip()
            blank = part_numbers.is_blank(number, rec.get('fusion_name') or rec.get('name'))    # never Fusion's time stamp
            rows.append(dict({'id': rec.get('id'), 'old': part_numbers.VERSION_RE.sub('', (rec.get('name') or '').strip()),
                              'number': '' if blank else number, 'description': rec.get('description') or '',
                              'is_root': bool(rec.get('is_root')), 'rename': False, 'needs_material': needs,
                              'material_has': has(rec) if needs else '', 'said': said, 'stops': rec.get('id') in here}, **extra))
    return rows


def choices(used, favorites, library):
    """The names to pick from: the design's own first, then the engineer's favorites, then the common ones."""
    have = set(library)
    return list(dict.fromkeys([n for n in list(used) + list(favorites) if n] + [n for n in COMMON if n in have]))
