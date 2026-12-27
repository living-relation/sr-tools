"""Which parts are a fastener that SR Fastener has, but that did not come from SR Fastener (ADR-347, Daniel 2026-12-26: "any
Fasteners that are available in Sr fastener must be used in the model").

The solid decides, never a name alone: its measures (fastener_shape.measure) must be those of one catalog type, size and
length. The part's words then say what a solid can't: a washer or a spacer, 316, Torx, a fine thread. Plain Python, no adsk.
The catalog and the wording of a type, size and length are SR Fastener's own, read from the folder beside this one.
"""
import importlib.util
import os
import re

from .part_numbers import VERSION_RE

BLOCK, OTHER, LOOK = 'block', 'other', 'look'
CM = {'metric': 0.1, 'inch': 2.54}
_FOLDER = os.path.join(os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))), 'SRFastener')
_loaded = {}


def core():
    """(SR Fastener's plain-Python core, its catalog). Raises OSError when that part of the package is not there."""
    if not _loaded:
        spec = importlib.util.spec_from_file_location('srdp_fastener_core', os.path.join(_FOLDER, 'fastener_core.py'))
        module = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(module)
        _loaded.update(core=module, catalog=module.load_catalog())
    return _loaded['core'], _loaded['catalog']


# ---------- the words of a part ----------

# (words, the SR Fastener types they may mean, without -M or -I). The first that fits wins, so the narrow ones come first.
TYPES = [(re.compile(rx, re.I), codes.split()) for rx, codes in (
    (r'\bSBF\b|flanged button|button.{0,12}flange', 'SBF'),
    (r'\b(?:SHCS|SSH)\b|socket head|DIN ?912\b|ISO ?4762\b', 'SSH SLH'),
    (r'\bSLH\b|low[- ](?:profile|head)|DIN ?7984\b', 'SLH NTH NTN'),
    (r'\b(?:SFHCS|FHCS|FHSCS|SFH)\b|flat head|counter ?sunk|DIN ?7991\b|ISO ?10642\b', 'SFH'),
    (r'\b(?:BHCS|BHSCS|SBH)\b|button head|ISO ?7380\b', 'SBH SBF'),
    (r'\bSSC\b|cup[- ](?:tip|point)|ISO ?4029\b|DIN ?916\b', 'SSC'),
    (r'\bSSN\b|cone[- ](?:tip|point)|ISO ?4027\b|DIN ?914\b', 'SSN'),
    (r'\bSSE\b|(?:extended|dog)[- ](?:tip|point)|ISO ?4028\b|DIN ?915\b', 'SSE'),
    (r'\bSSO\b|oval[- ](?:tip|point)', 'SSO'),
    (r'\bSSF\b|flat[- ](?:tip|point)|ISO ?4026\b|DIN ?913\b', 'SSF'),
    (r'set ?screw|grub screw', 'SSF SSC SSN SSE SSO'),
    (r'\bSTP\b|sheet ?metal screw|tapping screw|ISO ?7049\b', 'STP'),
    (r'\bSPH\b|pan head|phillips|ISO ?7045\b|DIN ?7985\b', 'SPH STP'),
    (r'\bSCH\b|cheese head|ISO ?1207\b', 'SCH'),
    (r'\b(?:HHB|HHCS)\b|hex(?:agon)? (?:head|bolt|cap)|ISO ?401[47]\b|DIN ?93[13]\b', 'HHB'),
    (r'\b(?:NNL|NTN)\b|nylon[- ]?insert|nyloc|nylock|DIN ?985\b|ISO ?10511\b', 'NNL NTN'),
    (r'\bNTL\b|top[- ]?lock|distorted', 'NTL'),
    (r'\b(?:NSF|NFL)\b|flange nut|serrated|DIN ?6923\b', 'NSF NFL'),
    (r'\bNCP\b|coupling nut|DIN ?6334\b', 'NCP'),
    (r'\bNCA\b|cap nut|acorn|DIN ?1587\b', 'NCA'),
    (r'\bNWG\b|wing nut|DIN ?315\b', 'NWG'),
    (r'\bNSQ\b|square nut|DIN ?557\b', 'NSQ'),
    (r'\bNTH\b|(?:thin|jam).{0,16}nut|DIN ?439\b|ISO ?4035\b', 'NTH NTN'),
    (r'lock ?nut', 'NNL NTN NTL'),
    (r'\b(?:NHX|NHR)\b|hex(?:agon)? nut|DIN ?934\b|ISO ?4032\b', 'NHX NHR NTH'),
    (r'\bWSL\b|(?:split|spring).{0,10}washer|DIN ?127\b', 'WSL'),
    (r'\bWTE\b|external[- ]tooth', 'WTE'),
    (r'\bWTI\b|internal[- ]tooth', 'WTI'),
    (r'tooth.{0,10}washer|star washer', 'WTE WTI'),
    (r'lock ?washer', 'WSL WTE WTI'),
    (r'\b(?:WGP|WOV|WSA|WUS|WTK)\b|washer|DIN ?125\b|ISO ?70(?:89|93)\b|DIN ?9021\b', 'WGP WOV WSA WUS WTK'),
)]
KINDS = (('nut', re.compile(r'\b(?:lock)?nuts?\b', re.I)), ('washer', re.compile(r'\b(?:lock)?washers?\b', re.I)),
         ('screw', re.compile(r'\b(?:screws?|bolts?)\b', re.I)))

# What makes a fastener another kind than SR Fastener has, though the outline may be the same.
OTHER_KIND = re.compile(
    r'\b(?:torx|star[- ]drive|six[- ]lobe|hexalobular|(?:12|twelve)[- ]point|robertson|square[- ]drive|tri[- ]?wing|spanner|security|tamper\w*|'
    r'shoulder|captive|seal(?:ing)?|vented|drilled|modified|cut[- ]down|shortened|thumb|knurled|eye ?bolt|left[- ]hand(?:ed)?|fine[- ](?:pitch|thread)|'
    r'belleville|disc spring|wave washer|spherical|finishing|bonded|'
    r'weld|cage|anchor|barrel|t[- ]?slot|t[- ]?nut|sliding|wood|drywall|concrete|carriage|elevator|plow|keps|k[- ]lock|(?<!nylon[- ])insert|helicoil|rivet|'
    r'sems|shcs-?t|swivel|leveling|ball[- ](?:screw|nut)|lead ?screw|jack ?screw|binding post)\b|\bT\d{1,2}\b(?! ?x)', re.I)
OTHER_METAL = re.compile(
    r'\b(?:A[45](?:[- ]?\d{2,3}L?)?|17-4|brass|bronze|copper|monel|inconel|hastelloy|titanium|Ti-?6\w*|alumin(?:i?um)|'
    r'nylon(?![- ]?insert)|polyamide|PA66|PEEK|PTFE|PVDF|polypropylene|polycarbonate|acetal|delrin|plastic|fiberglass|ceramic|'
    r'gr(?:ade)?[-. ]?[2359]|class ?(?:[4568]\.\d|14\.9|5|8)|[4568]\.8|hot[- ]dip\w*|dacromet|geomet|cadmium|nickel|chrome)\b', re.I)
# A steel grade is only a number, and so is a job number in a file name ("JOB 347 SCREW"). It counts as a grade in the Description,
# in the material, or anywhere with the word for steel beside it ("316 SS", "SS316", "AISI 316", "316 stainless").
_GRADE = r'(?P<grade>3(?:16|03|04|21|47)L?|4(?:10|16|20|30|40)C?)'
STEEL_GRADE = re.compile(r'\b(?:SS|SST|SUS|AISI|stainless(?: steel)?|inox|type|alloy)[- ]?%s\b|\b%s[- ]?(?:SS|SST|stainless|steel)\b' % (
    _GRADE, _GRADE.replace('grade', 'grade2')), re.I)
BARE_GRADE = re.compile(r'(?<![\w.])%s(?![\w.])' % _GRADE, re.I)
SAME_AS_18_8 = re.compile(r'^30[34]L?$', re.I)     # 303 and 304 are 18-8 stainless
# A part with one of these words is what the word says, unless its solid is a screw down to the drive.
OTHER_THING = re.compile(
    r'\b(?:spacers?|stand[- ]?offs?|shims?|bush(?:ing)?s?|collars?|pins?|dowels?|sleeves?|bearings?|rings?|gaskets?|seals?|ferrules?|fittings?|adapters?|'
    r'plugs?|unions?|knobs?|shafts?|rods?|studs?|pillars?|posts?|rollers?|pulleys?|hubs?|discs?|disks?|plates?|caps?|covers?|handles?|feet|foot)\b', re.I)

PARTLY = re.compile(r'\bpart(?:ial|ly|ially)[- ]?thread', re.I)       # SR Fastener's hex head bolts are fully threaded
# What SR Fastener's own finishes say. Then the material set in Fusion does not count: an outside screw file keeps whatever it was made with.
OUR_METAL = re.compile(r'18-8|\bSS\b|stainless|alloy|black[- ]oxide|\bBO\b|zinc|\bZN\b|gr(?:ade)?[-. ]?8\b|\b1[02]\.9\b', re.I)
SHOP_DEFAULTS = re.compile(r'alumin|\bABS\b', re.I)      # a file nobody gave a material: no screw is judged by it

_METRIC = re.compile(r'(?<![A-Z0-9.])M(\d{1,2}(?:\.\d+)?)(?![\d.])(?:\s*[-x×*]\s*(\d+(?:\.\d+)?)(?![\d/]))?(?:\s*(?:mm)?\s*[x×*]\s*(\d+(?:\.\d+)?)(?![\d/]))?', re.I)
_INCH = re.compile(r'(?<![\w./-])#?(\d{1,2}|\d{1,2}/\d{1,2})-(\d{2})(?![\w/-]*\d)(?:\s*(?:UN[CF]|x|×|\*|,|_|\s)+\s*(\d+-\d+/\d+|\d+/\d+|\d*\.?\d+)(?![\d/]))?', re.I)
_PITCHES = (0.2, 0.25, 0.3, 0.35, 0.4, 0.45, 0.5, 0.6, 0.7, 0.75, 0.8, 1.0, 1.25, 1.5, 1.75, 2.0, 2.5)
_TPI = {'0': (80,), '1': (64, 72), '2': (56, 64), '3': (48, 56), '4': (40, 48), '5': (40, 44), '6': (32, 40), '8': (32, 36), '10': (24, 32), '12': (24, 28),
        '1/4': (20, 28, 32), '5/16': (18, 24, 32), '3/8': (16, 24, 32), '7/16': (14, 20), '1/2': (13, 20, 28), '9/16': (12, 18), '5/8': (11, 18), '3/4': (10, 16)}


def _inches(text):
    total = 0.0
    for part in text.split('-'):
        a, _slash, b = part.partition('/')
        total += float(a) / float(b or 1)
    return total


def thread_words(text):
    """{'system', 'nominal', 'pitch' or 'tpi', 'length'} as the words say it; {} when they name no size."""
    m = _METRIC.search(text)
    if m:
        d, one, two = float(m.group(1)), m.group(2), m.group(3)
        one, two = float(one) if one else None, float(two) if two else None
        pitch = one if one in _PITCHES and (two or one <= 2.0) else None
        return {'system': 'metric', 'nominal': 'M%g' % d, 'pitch': pitch, 'tpi': None, 'length': two or (one if pitch is None else None)}
    for m in _INCH.finditer(text):
        if int(m.group(2)) in _TPI.get(m.group(1), ()):
            return {'system': 'inch', 'nominal': m.group(1), 'pitch': None, 'tpi': int(m.group(2)),
                    'length': _inches(m.group(3)) if m.group(3) else None}
    return {}


def words_of(rec):
    """Everything the part says about itself, once, with _ as a space."""
    found = [rec.get(k) for k in ('name', 'fusion_name', 'file_name', 'part_number', 'description')] + list(rec.get('inside') or [])
    found = [re.sub(r'\s*\(\d+\)$', '', VERSION_RE.sub('', f.strip())).replace('_', ' ') for f in found if f]
    return ' | '.join(dict.fromkeys(f for f in found if f))


def _other_metal(text, described, material):
    """The metal the words name that SR Fastener does not have, '' for none. described: the Description alone."""
    found = OTHER_METAL.search(text + ' | ' + material)
    if found:
        return found.group(0).strip()
    grades = [m.group('grade') or m.group('grade2') for m in STEEL_GRADE.finditer(text + ' | ' + material)] + \
        [m.group('grade') for m in BARE_GRADE.finditer(described + ' | ' + material)]
    return next((g for g in grades if not SAME_AS_18_8.match(g)), '')


def read_words(text, material='', described=''):
    """{'kind', 'types', 'size', 'other' (what SR Fastener does not have), 'thing' (it says it is something else)}.
    described: the Description by itself, where a bare steel grade counts."""
    kind = next((k for k, rx in KINDS if rx.search(text)), '')
    types = next((codes for rx, codes in TYPES if rx.search(text)), [])
    if types and not kind:
        kind = {'N': 'nut', 'W': 'washer'}.get(types[-1][0], 'screw')
    if kind:                                                # "low profile" and "thin" are said of nuts and of screws
        first = {'nut': 'N', 'washer': 'W', 'screw': 'S'}[kind]
        types = [c for c in types if c[0] == first]
    if OUR_METAL.search(text) or SHOP_DEFAULTS.search(material):
        material = ''
    other = OTHER_KIND.search(text)
    other = other.group(0).strip() if other else _other_metal(text, described, material)
    thing = None if kind else OTHER_THING.search(text)
    return {'kind': kind, 'types': types, 'size': thread_words(text), 'other': other,
            'thing': thing.group(0) if thing else ''}


# ---------- the solid against the catalog ----------

def _off(got, want, low, high):
    """How far off a measure is, as a share of the wanted one; None when it is outside want * low ... want * high."""
    return abs(got / want - 1.0) if want and want * low <= got <= want * high else None


def _sum(*parts):
    return None if any(p is None for p in parts) else sum(parts) / len(parts)


def _length_off(got, want):
    room = max(0.035, 0.012 * want)
    return abs(got - want) / want if abs(got - want) <= room else None


def _screw_off(fam, dims, cm, look, length):
    """How far the solid is from this screw, None when it is not this one."""
    if 'd' not in look or look['step']:
        return None
    head, drive = fam['head'], look['drive']
    if drive != {'hex': 'hex', 'phillips': 'other', 'slot': 'slot', 'none': 'none'}[fam['drive']]:
        return None
    socket = 0.0
    if drive == 'hex':
        socket = _off(look['socket'], dims['s'] * cm, 0.93, 1.09)
    if head == 'set':
        plain = _off(look['wide'], look['d'], 0.99, 1.02)
        return _sum(socket, plain, _length_off(look['long'], length)) if look['tip'] == fam['point'] else None
    if (fam.get('thread_form') == 'tapping') != (look['tip'] == 'cone'):
        return None
    if head == 'flat':          # the catalog has the sharp corner's width; real heads are cut back
        wide = _off(look['wide'], dims['dk'] * cm, 0.84, 1.02) if look['sunk'] else None
        return _sum(socket, None if wide is None else 0.0, _length_off(look['long'], length))
    if look['sunk']:
        return None
    high = _off(look['long'] - look['under'], dims['k'] * cm, 0.88, 1.07)
    if head == 'hex':
        across = next((f[0] for f in look['flats'] if f[2] == 6 and f[0] > 1.05 * look['d']), 0.0)
        wide = _off(across, dims['s'] * cm, 0.93, 1.07) if look['wide'] <= 1.2 * across else None
    else:
        wide = _off(look['wide'], dims['dc' if head == 'flbutton' else 'dk'] * cm, 0.94, 1.035)
    return _sum(socket, high, wide, _length_off(look['under'], length))


def _nut_off(fam, row, dims, cm, look):
    shape, d = fam['shape'], row['d'] * cm
    bore = look['blind_bore'] if shape == 'cap' and look['blind'] >= 0.4 else look['bore'] if shape != 'cap' else None
    pitch = (row['pitch'] if 'pitch' in row else 1.0 / row['tpi']) * cm
    if not bore or not 0.97 * (d - 1.0825 * pitch) <= bore <= 1.05 * d:
        return None
    high = _off(look['long'], dims['m'] * cm, 0.92, 1.06)
    if shape == 'wing':
        return _sum(high, _off(look['wide'], dims['w'] * cm, 0.93, 1.07))
    sides = 4 if shape == 'square' else 6
    across = next((f[0] for f in look['flats'] if f[2] == sides and f[0] > 1.2 * bore), 0.0)
    if not across:
        return None
    corner = across * (2 ** 0.5 if sides == 4 else 1.1547)
    if shape == 'flange':
        wide = _off(look['wide'], dims['dc'] * cm, 0.93, 1.05)
    else:
        wide = 0.0 if look['wide'] <= 1.03 * corner else None
    return _sum(high, _off(across, dims['s'] * cm, 0.95, 1.05), wide)


def _washer_off(dims, cm, look):
    if not look['bore'] or any(f[2] for f in look['flats']):
        return None
    return _sum(_off(look['bore'], dims['d1'] * cm, 0.95, 1.06), _off(look['wide'], dims['d2'] * cm, 0.955, 1.045),
                _off(look['long'], dims['t'] * cm, 0.75, 1.3))


def _fits(fam, row, said):
    """False when the words name another thread than this row has."""
    size = said['size']
    if said['types'] and fam['code'].rsplit('-', 1)[0] not in said['types']:
        return False
    if not size:
        return True
    module = core()[0]
    nominal = str(module.nominal(row)).lstrip('#')
    return size['system'] == fam['system'] and size['nominal'] == nominal and all(
        size[k] is None or k not in row or abs(size[k] - row[k]) < 1e-6 for k in ('pitch', 'tpi'))


def catalog_matches(look, kinds=('screw', 'nut', 'washer')):
    """[(how far off, family, row, length or None)] of what SR Fastener has with these measures, the nearest first."""
    module, cat = core()
    out = []
    for fam in cat['families'] + cat['parts']:
        kind, cm = module.kind(fam), CM[fam['system']]
        if kind not in kinds:
            continue
        for row in fam['sizes']:
            dims = row['dims']
            if kind == 'nut':
                found = [(_nut_off(fam, row, dims, cm, look), None)]
            elif kind == 'washer':
                found = [(_washer_off(dims, cm, look), None)]
            else:
                size = _off(look.get('d') or 0.0, row['d'] * cm, 0.93, 1.02)
                found = [] if size is None else [(_sum(size, _screw_off(fam, dims, cm, look, L * cm)), L) for L in row['lengths']]
            out += [(off, fam, row, L) for off, L in found if off is not None]
    return sorted(out, key=lambda m: m[0])


def worded_match(look, said):
    """The SR Fastener screw the words name in full (type, size, length), when the solid has that thread and that length. For a
    plain or simplified head."""
    module, cat = core()
    size = said['size']
    if said['kind'] != 'screw' or not said['types'] or not size.get('length') or 'd' not in look or look['step'] or look['drive'] == 'torx':
        return []
    out = []
    for fam in cat['families']:
        cm = CM[fam['system']]
        for row in fam['sizes'] if fam['code'].rsplit('-', 1)[0] in said['types'] else ():
            if not _fits(fam, row, said) or _off(look['d'], row['d'] * cm, 0.8, 1.03) is None:
                continue
            for L in row['lengths']:
                top = 0.0 if fam['head'] in ('flat', 'set') else (row['dims'].get('k') or 0.0)
                if abs(L - size['length']) < 0.01 and any(_length_off(got, want * cm) is not None for got, want in (
                        (look['under'], L), (look['long'], L + top), (look['long'], L))):
                    high = _off(look['long'] - look['under'], (top or 1.0) * cm, 0.8, 1.2) is None and top > 0      # a head of another height: a type less likely
                    out.append((0.01 if high else 0.0, fam, row, L))
    return sorted(out, key=lambda m: m[0])


def pressed_match(text, look):
    """The PEM part whose own number is in the words ("CLS-M5-2"), when the solid has a thread of that size."""
    module, cat = core()
    for fam in cat['press_in']:
        for row in fam['sizes']:
            for L in row['lengths']:
                number = module.part_number(fam, row, L, fam['finishes'][0])
                if re.search(r'(?<![A-Z0-9-])%s(?![0-9])' % re.escape(number), text, re.I) and any(
                        0.75 * row['d'] * 0.1 <= (got or 0.0) <= 1.05 * row['d'] * 0.1 for got in (look.get('bore'), look.get('d'), look.get('blind_bore'))):
                    return [(0.0, fam, row, L)]
    return []


NEAR = 0.006        # matches this close together can't be told apart by size: they are named together
MOST = 3


def label(match):
    """'Socket Head Screw, M6 x 1, 16 mm long', in SR Fastener's own words."""
    module = core()[0]
    _off_by, fam, row, length = match
    out = '%s, %s' % (fam['name'], module.desc_thread(fam, row))
    if length is None:
        return out + (', outside %g %s' % (module.washer_od(fam, row), 'mm' if fam['system'] == 'metric' else 'in') if module.kind(fam) == 'washer' else '')
    if module.kind(fam) == 'press-in':
        return '%s, %s' % (fam['name'], module.part_number(fam, row, length, fam['finishes'][0]))
    text = module.length_label(fam, length)
    return '%s, %s long' % (out, text)


def judge(rec, look):
    """What the rule says about one part, None when it says nothing: {'level', 'use': [what SR Fastener has], 'why'}.
    BLOCK: SR Fastener has it. OTHER: the same size, but its words say it is a kind SR Fastener does not have. LOOK: it has a
    washer's or nut's size and is called something else."""
    if not look:
        return None
    text = words_of(rec)
    said = read_words(text, '' if rec.get('material_soft') else rec.get('material') or '', rec.get('description') or '')
    found = pressed_match(text, look) or catalog_matches(look, (said['kind'],) if said['kind'] else ('screw', 'nut', 'washer'))
    fitting = [m for m in found if m[1] in core()[1]['press_in'] or _fits(m[1], m[2], said)]
    size = said['size']
    if not fitting and found and size and any(size[k] for k in ('pitch', 'tpi')) and not any(
            _fits(m[1], m[2], dict(said, types=[])) for m in found) and any(_fits(m[1], m[2], dict(said, types=[], size=dict(size, pitch=None, tpi=None))) for m in found):
        return {'level': OTHER, 'use': [], 'why': 'thread %s' % ('%s x %g' % (size['nominal'], size['pitch']) if size['pitch'] else '%s-%d' % (size['nominal'], size['tpi']))}
    found = fitting or found or worded_match(look, said)
    if not found:
        return None
    use = list(dict.fromkeys(label(m) for m in found if m[0] <= found[0][0] + NEAR))[:MOST]
    if said['other']:
        return {'level': OTHER, 'use': use, 'why': said['other']}
    if PARTLY.search(text) and all('fully threaded' in m[1]['name'].lower() for m in found[:1]):
        return {'level': OTHER, 'use': use, 'why': 'partly threaded'}
    module = core()[0]
    kind = module.kind(found[0][1])
    sure = said['kind'] or kind == 'press-in' or (kind == 'screw' and found[0][1]['head'] != 'set') or \
        (not said['thing'] and (kind == 'screw' or kind == 'nut' and not found[0][1]['code'].startswith('NCP')))
    if sure:
        return {'level': BLOCK, 'use': use, 'why': ''}
    return {'level': LOOK, 'use': use, 'why': ''}


# ---------- what the engineer reads ----------

def stopped(rec):
    """True for a part that must come from SR Fastener and did not."""
    return (rec.get('sr_has') or {}).get('level') == BLOCK


def _or(items):
    return ' or '.join(items)


def _places(rec):
    """'4x in this design, 2x in the file SUB-0004 ARM'."""
    found = rec.get('sits_in') or []
    out = ['%dx in %s' % (p['count'], 'the file ' + p['file'] if p['file'] else p['in'] or 'this design') for p in found[:MOST]]
    return ', '.join(out + (['%dx in other places' % sum(p['count'] for p in found[MOST:])] if len(found) > MOST else []))


WAY_OUT = 'If one of these is a kind SR Fastener does not have (316, Torx, fine thread), write that in its Description, then click Rebuild'


def _name(rec):
    return rec.get('name') or rec.get('fusion_name') or 'a part with no name'


def _elsewhere(rec):
    """Where else the work is, when the fastener also sits in linked files: each is opened, put right and saved by itself."""
    found = rec.get('sits_in') or []
    away = list(dict.fromkeys(p['file'] for p in found if p['file']))
    if not away:
        return ''
    files, one = ' and '.join(away[:MOST]), len(away) == 1
    if any(not p['file'] for p in found):
        return '. Do that in this design and in %s; save %s, then update %s here' % (files, 'that file' if one else 'those files', 'it' if one else 'them')
    return '. Do that in %s, save it, then update it here' % files


def lines(records):
    """One line per fastener that must be replaced: which, where it sits, and what to take instead."""
    out = []
    for rec in records:
        if not stopped(rec):
            continue
        has, where = rec['sr_has'], _places(rec)
        if rec.get('is_root'):
            out.append('This design is a fastener SR Fastener has (%s). It needs no file and no vault item: place it with SR Fastener where it is used' % _or(has['use']))
            continue
        out.append('%s%s: this fastener is not from SR Fastener, which has it. Delete it and place %s with SR Fastener%s' % (
            'The solid "%s" in %s' % (has['solid'], _name(rec)) if has.get('solid') else _name(rec), ' (%s)' % where if where else '', _or(has['use']),
            _elsewhere(rec)))
    return out + ([WAY_OUT] if out else [])


def remade_line(rec):
    """What is wrong when a part SR Fastener placed has another material in Fusion than its number stands for (ADR-368), or ''.
    SR Fastener gives each part its material with its number, so another one was set by hand afterwards: the mass is wrong, and
    the part is no longer what the parts list says. A material of the same kind under an older or the library's name passes."""
    number, material = (rec.get('fastener_pn') or '').strip(), (rec.get('material') or '').strip()
    if not number or not material:
        return ''
    from . import materials
    try:
        cat = core()[1]
    except OSError:
        return ''
    said = (rec.get('finish') or '').strip()
    same = [f for key, f in (cat.get('finishes') or {}).items() if said and said in (f.get('name'), f.get('code'), key)]
    if not same:
        return ''
    known = {n for f in same for n in (f.get('material'), f.get('base')) if n} | set((cat.get('alloy_materials') or {}).values())
    if material in known or materials.kinds(material) & materials.kinds(' '.join(sorted({f['name'] for f in same}))):
        return ''
    return 'its material in Fusion is %s, but %s is %s. Delete it and place it again with SR Fastener' % (material, number, same[0]['name'])


def remade(records):
    """One line per SR Fastener part whose material was changed, for Save to vault and SR BOM."""
    return ['%s: %s%s' % (r.get('fastener_pn'), remade_line(r), _elsewhere(r)) for r in records if remade_line(r)]


def notes(records):
    """What Checks says besides: nothing here stops a save."""
    out = [n for n in [(records[0].get('fasteners_unread') if records else '')] if n]
    other = [r for r in records if (r.get('sr_has') or {}).get('level') == OTHER]
    if other:
        out.append('warning: %d fastener%s not in SR Fastener because of what %s name, description or material says: %s. Each needs its own model in the hub\'s '
                   'standard components folder' % (len(other), ' counts as' if len(other) == 1 else 's count as', 'its' if len(other) == 1 else 'their',
                                                  ', '.join('%s (%s)' % (_name(r), r['sr_has']['why']) for r in other[:5]) +
                                                  (' and %d more' % (len(other) - 5) if len(other) > 5 else '')))
    out += ['warning: %s has the size of SR Fastener\'s %s. If it is one, replace it with SR Fastener' % (_name(r), _or(r['sr_has']['use']))
            for r in records if (r.get('sr_has') or {}).get('level') == LOOK]
    return out
