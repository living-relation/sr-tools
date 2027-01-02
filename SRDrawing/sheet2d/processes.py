"""What a process note says about how a part is made, and the tolerance values that follow from it (ADR-208, ADR-218; the
table is handbuilt-cad DRAWING-RULES 58, its `dwg.PROCESSES` and `dwg.TOL_STD`). Values and words change in handbuilt-cad
first, then here. annotate.py prints the block. Plain Python, no imports from this package."""
import math
import re

# key: (kind, whole-word pattern). Order matters where words overlap: the first pattern that fits at a spot wins ("printed
# circuit" is a PCB, "laser engraved" a mark, "CNC router" not a mill).
PROCESSES = {
    # the tool itself, a punch or die for a press brake, never a part bent on one: before 'punch' and 'press_brake', whose words it holds (ADR-391)
    'brake_die': ('die', r'(?:PRESS[\s_-]?)?BRAKE[\s_-]?(?:DIES?|PUNCH(?:ES)?|TOOL(?:S|ING)?)'),
    'pcb': ('pcb', r'PCBA?|PRINTED[\s-]?CIRCUIT(?:[\s-]?BOARDS?)?|FR[\s-]?4'),
    'harness': ('harness', r'(?:WIRE|CABLE)[\s_-]?HARNESS(?:ES)?|HARNESS(?:ES)?|CABLE[\s-]?ASSEMBL(?:Y|IES)'),
    'laser_engrave': ('mark', r'LASER[\s_-]?(?:ENGRAV(?:E|ED|ING)|MARK(?:ED|ING)?)|ENGRAV(?:E|ED|ING)'),
    'co2_laser': ('cut', r'(?:CNC[\s-]+)?(?:CO2[\s_-]?LASER(?:[\s-]?CUT)?|CO2)'),
    'router': ('cut', r'(?:CNC[\s-]?)?ROUT(?:ER|ED|ING)(?:[\s-]?CUT)?'),
    'plasma': ('cut', r'(?:CNC[\s-]+)?PLASMA(?:[\s-]?CUT)?'),
    'laser': ('cut', r'(?:CNC[\s-]+)?(?:FIBER[\s-]?)?LASER(?:[\s-]?CUT)?'),
    'waterjet': ('cut', r'(?:CNC[\s-]+)?WATER[\s-]?JET(?:[\s-]?CUT)?'),
    'punch': ('cut', r'(?:CNC[\s-]+)?PUNCH(?:ED)?'),
    'press_brake': ('bent', r'PRESS[\s_-]?BRAKE(?:D)?|BRAKE[\s-]?FORMED|BENT'),
    'welded_sheet': ('welded', r'WELDED[\s_-]?SHEET(?:[\s_-]?METAL)?|SHEET[\s_-]?METAL[\s_-]?WELDMENTS?'),
    'large_weldment': ('welded', r'LARGE[\s_-]?WELDMENTS?'),
    'weldment': ('welded', r'(?:HAND[\s-]?)?WELD(?:ED|MENT|MENTS|ING)?'),
    'fdm': ('printed', r'FDM|FFF'),
    'mjf': ('printed', r'MJF|(?:HP[\s-]?)?MULTI[\s-]?JET(?:[\s-]?FUSION)?'),
    'sls': ('printed', r'SLS'),
    'sla': ('printed', r'SLA'),
    'printed': ('printed', r'3D[\s-]?PRINT(?:ED|ING)?|PA[\s-]?12|PRINTED'),
    'turn': ('machined', r'TURN(?:ED|ING)?|LATHE'),
    'mill': ('machined', r'(?:CNC[\s-]?)?MILL(?:ED|ING)?|MULTI[\s-]?AXIS|[345][\s-]?AXIS|MACHIN(?:ED|ING)|CNC'),
    'saw': ('machined', r'SAW(?:N|ED|ING)?(?:[\s-]?CUT)?'),
    'generic': ('generic', r'GENERIC|ASSEMBL(?:Y|IES)'),
}
_WORDS = re.compile(r'(?<![A-Za-z0-9])(?:%s)(?![A-Za-z0-9])' % '|'.join(
    '(?P<%s>%s)' % (key, words) for key, (_kind, words) in PROCESSES.items()), re.I)
STRONGEST = ('welded', 'bent', 'pcb', 'harness', 'printed', 'cut', 'machined', 'generic')    # when a note names several
_TUBE = re.compile(r'(?<![A-Za-z0-9])TUB(?:E|ES|ING)(?![A-Za-z0-9])', re.I)

# Machined plastic and wood hold looser than metal.
_SOFT = re.compile(
    r'(?<![A-Za-z0-9])(PLASTIC|ABS|PLA|PETG|ASA|NYLON|PA[\s-]?\d{1,2}|POM|ACETAL|DELRIN|UHMW(?:PE)?|HDPE|LDPE|POLY\w*|PTFE|'
    r'TEFLON|PEEK|PEI|ULTEM|PC|ACRYLIC|PMMA|PVC|G[\s-]?10|FR[\s-]?4|GAROLITE|PHENOLIC|TPU|NORYL|'
    r'WOOD|PLYWOOD|MDF|HDF|HARDBOARD|BIRCH|OAK|MAPLE|PINE|BAMBOO)(?![A-Za-z0-9])', re.I)


def keys(note):
    """The processes a note names, in the order written, each once."""
    return list(dict.fromkeys(m.lastgroup for m in _WORDS.finditer(str(note or ''))))


_STEP = re.compile(r'\s*(?:[,;+&]|(?<!\w)(?:AND|THEN)(?!\w))\s*', re.I)


def split(note):
    """The steps a process note names, one text each, in the order written (ADR-314): "WATERJET CUT, CNC MILLED" is two.
    Words that name no step stay with the one before ("MJF, PA12"), "3D PRINTED, FDM" is one. No step named: the whole note."""
    text = re.sub(r'^\s*PROCESS(?:ES)?\b\s*:?\s*', '', str(note or ''), flags=re.I).strip()
    out, start, end, before = [], 0, 0, None
    for m in list(_STEP.finditer(text)) + [None]:
        now = keys(text[end:m.start() if m else len(text)])
        if now:
            if before and not (['printed'] in (before, now) and all(PROCESSES[k][0] == 'printed' for k in before + now)):
                out.append(text[start:cut].strip())
                start = end
            before = now
        if m:
            cut, end = m.start(), m.end()
    return out + [text[start:].strip()] if text else []


def kind(note):
    """'welded', 'bent', 'pcb', 'harness', 'printed', 'cut', 'machined' or 'generic', the strongest the note names; '' when
    it names none. A cut part that is also machined, or a cut tube, is 'machined'; marks alone are 'generic'."""
    kinds = {PROCESSES[k][0] for k in keys(note)}
    if 'cut' in kinds and ('machined' in kinds or _TUBE.search(str(note))):
        kinds = kinds - {'cut'} | {'machined'}
    return next((k for k in STRONGEST if k in kinds), 'machined' if 'die' in kinds else 'generic' if kinds else '')      # a die alone is milled and ground


def is_brake_die(note):
    """True for a press brake punch or die itself (handbuilt-cad DRAWING-RULES 58d), not for a bent or welded part whose note names its die."""
    return 'brake_die' in keys(note) and kind(note) in ('machined', 'cut')


def is_plate_cut(note):
    """True when a note names a cut from sheet or plate, also with machining after it. A cut tube is no plate."""
    return any(PROCESSES[k][0] in ('cut', 'bent') for k in keys(note)) and not _TUBE.search(str(note)) \
        and kind(note) in ('cut', 'bent', 'machined')


def is_soft(material):
    """True for a plastic or wood."""
    return bool(_SOFT.search(str(material or '')))


# One simple block for every process (handbuilt-cad DRAWING-RULES 58, `dwg.TOL_STD` and `dwg.TOL_CLASS`; ADR-222, ADR-378): the
# numbers other shops publish by decimal places, whatever the part's size, looser only where a process cannot hold them (ADR-390).
# They come from shops' and makers' own pages, named in handbuilt-cad. A 3D print has one block per print method, with rows for
# width and length (XY) and for height (Z) (rule 58c, ADR-385). The mm block prints these values; the inch block prints them converted.
TOL_STD = {     # mm: (X, X.X, X.XX)             inches: .X, .XX, .XXX
    'CAD': (0.5, 0.25, 0.13),           # .1  .01  .005
    'CUT .010': (1.0, 0.5, 0.25),       # .1  .02  .010
    'PUNCH .015': (1.0, 0.5, 0.38),     # .1  .02  .015
    'BENT': (1.0, 0.5, 0.25),           # .1  .02  .010
    'ROUGH': (2.0, 1.5, 0.76),          # .1  .06  .030
    'LARGE WELDMENT': (5.0, 3.2, 1.6),  # .2  .13  .063
    'NYLON Z': (1.0, 0.6, 0.42),        # .1  .02  .017     nylon by SLS or with no method named: height
    'PRINT XY': (0.5, 0.4, 0.3),        # .1  .02  .012     SLS, SLA, and nylon with no method named: width and length
    'FDM XY': (1.0, 0.8, 0.5),          # .1  .03  .020     FDM and a print that names no method: width and length
    'SLA Z': (2.0, 0.8, 0.64),          # .1  .03  .025     height
    'MJF': (0.5, 0.4, 0.3),             # .1  .02  .012     MJF in any material, the same in every direction (ADR-395)
    'LAYER Z': (2.0, 1.0, 0.89),        # .1  .04  .035     SLS, FDM and no method named: height
}
# The rows each process takes. A tighter tolerance goes beside its own dimension, never in the block. Welded with no kind
# has none: the engineer says which (`weld_kind_open`).
TOL_CLASS = {
    'generic': 'CAD',                   # anything that names no process; an assembly takes its parts' loosest rows (`asm_rows`)
    'mill': 'CAD', 'turn': 'CAD', 'router': 'CAD', 'laser': 'CAD', 'co2_laser': 'CAD', 'punch': 'CAD',
    'pcb': 'CAD',                       # our board drawings show assembled boards, not bare ones (ADR-390)
    'brake_die': 'CAD',                 # machined metal; its ground surfaces have a line of their own (GROUND)
    'waterjet': 'CUT .010', 'press_brake': 'BENT',
    'welded_sheet': 'ROUGH', 'plasma': 'ROUGH', 'saw': 'CUT .010', 'large_weldment': 'LARGE WELDMENT',
    'mjf': 'MJF', 'sls': 'PRINT XY', 'sla': 'PRINT XY', 'fdm': 'FDM XY', 'printed': 'FDM XY',      # width and length
}
PRINT_Z = {'mjf': 'MJF', 'sls': 'LAYER Z', 'sla': 'SLA Z', 'fdm': 'LAYER Z', 'printed': 'LAYER Z'}     # height
SOFT_CLASS = 'CUT .010'                 # machined plastic and wood
NYLON_KEYS = ('sls', 'printed')         # prints that take NYLON Z and PRINT XY when the material or the note says nylon
PRINT_PERCENT = {'MJF': 0.3, 'PRINT XY': 0.3, 'FDM XY': 0.5}     # a print holds this percent of its size when that is more than the row
ASM_UNKNOWN = 'PRESS BRAKE'             # a made part of an assembly nobody said how: never the tightest row
_NYLON = re.compile(r'(?<![A-Za-z0-9])(?:NYLON|POLYAMIDE|PA[\s-]?\d{1,2})(?![0-9])', re.I)
# A thick cut holds less: (limit in inches, the limit itself counts as thick, its rows). Other cuts keep theirs at any thickness.
THICK_CUT = {'laser': (0.25, True, 'CUT .010'), 'co2_laser': (0.25, True, 'CUT .010'), 'punch': (0.13, False, 'PUNCH .015')}
WELD_KINDS = ('welded_sheet', 'large_weldment')
ANGLE_TOL_LONG = 2.0                    # sheet metal bends longer than 24 in
# A wire is never short: plus only, by length; the last band is a percentage. (up to (in, mm), plus (in, mm)).
HARNESS_LEN = (((12, 300), (1.0, 25)), ((60, 1500), (2.0, 50)), ((120, 3000), (4.0, 100)), ((300, 7500), (6.0, 150)),
               (None, (5, 5)))
ENGRAVED = ('.020', '0.5')
GROUND = ('.0008', '0.02')              # the ground surfaces of a press brake punch or die (ADR-391)
# What only the engineer knows of such a tool: the drawing says what its notes leave out and never fills it in.
_DIE_SAYS = (('its hardness', r'\bHRC\b|\bRC\b|HARDNESS|HARDEN'), ('which surfaces are ground', r'\bGR(?:IND|OUND)\b'),
             ('its largest load', r'\bMAX(?:IMUM)?\.? LOAD|\bLOAD (?:LIMIT|RATING)|\bTONS?\b|\bKN\b'))


def weld_kind_open(note, weldment=False):
    """True when a note (or the drawing, `weldment`) says welded and not which kind. The two kinds have different blocks and
    nobody guesses which one a part is (handbuilt-cad DRAWING-RULES 58a)."""
    named = keys(note)
    return (weldment or 'weldment' in named) and not any(k in WELD_KINDS for k in named)


def _thick(key, t_mm):
    """The rows a cut takes because of its thickness, or None. No thickness known counts as thin."""
    if key not in THICK_CUT or t_mm is None:
        return None
    limit, counts, rows = THICK_CUT[key]
    return rows if t_mm > limit * 25.4 + (-1e-6 if counts else 1e-9) else None


def print_keys(note):
    """The 3D print methods a note names; 'printed' only when it names none ("MJF, PA12" is MJF)."""
    named = [k for k in keys(note) if k in PRINT_Z]
    return [k for k in named if k != 'printed'] or named


def tol_classes(note=None, material=None, t_mm=None, axis='z'):
    """The TOL_STD rows a process note's block is made from, in that order: one per named process (none named: the
    generic one), with those of machined plastic or wood and of a thick cut added. axis: a 3D print's height ('z', the looser,
    right for any size while nobody said how it is built) or its width and length ('xy')."""
    prints = print_keys(note)
    named = [k for k in keys(note) if k in TOL_CLASS and (k not in PRINT_Z or k in prints)]
    nylon = bool(_NYLON.search('%s %s' % (material or '', note or '')))

    def row(k):
        if nylon and k in NYLON_KEYS:
            return 'NYLON Z' if axis == 'z' else 'PRINT XY'
        return PRINT_Z[k] if axis == 'z' and k in PRINT_Z else TOL_CLASS[k]
    cls = {row(k) for k in named} or {TOL_CLASS['generic']}
    if is_soft(material) and kind(note) in ('machined', 'generic', ''):
        cls.add(SOFT_CLASS)
    cls |= {_thick(k, t_mm) for k in named}
    return tuple(c for c in TOL_STD if c in cls)


def mm_rows(note=None, material=None, t_mm=None, axis='z'):
    """The mm block's (X, X.X, X.XX) values; several processes: the loosest of each row, so no
    step is held tighter than it can make."""
    rows = [TOL_STD[c] for c in tol_classes(note, material, t_mm, axis)]
    return tuple(max(r[i] for r in rows) for i in range(3))


def asm_rows(parts, axis='z', guess=True):
    """An assembly's mm rows: each the loosest of its made parts, so it never asks for more than a part in it holds (rule 58e, ADR-395).
    parts: [(process words or None, material)]. A cut counts as thick, because a parts list gives no thickness. guess: count a part
    nobody said how it is made as bent sheet metal; without it such a part sets nothing (the engineer picked the block)."""
    rows = [TOL_STD[TOL_CLASS['generic']]] + [mm_rows(note or ASM_UNKNOWN, material, 1000.0, axis) for note, material in parts if note or guess]
    return tuple(max(r[i] for r in rows) for i in range(3))


def percent(parts):
    """The percent of its size a print may be off when that is more than its row, the loosest of these (process, material); 0 for none."""
    return max((PRINT_PERCENT[c] for note, material in parts for c in tol_classes(note, material, axis='xy') if c in PRINT_PERCENT), default=0)


def percent_row(parts):
    return ['OR \u00b1%g%% OF SIZE IF LARGER' % p for p in [percent(parts)] if p]


def two_columns(note):
    """True for a print that holds its height looser than its width and length. MJF holds the same in every direction."""
    return any(PRINT_Z[k] != TOL_CLASS[k] for k in print_keys(note))


def dec_rows(note=None, material=None, t_mm=None, axis='z'):
    """The inch block's (.X, .XX, .XXX) values of these mm rows (`inches`)."""
    return inches(mm_rows(note, material, t_mm, axis))


def inches(rows):
    """mm rows converted and rounded (half up) to 1, 2 and 3 decimals, so both blocks allow the same amount per row; .X is
    never under .1, because the next step down is 0."""
    one, two, three = (math.floor(v / 25.4 * 10 ** d + 0.5 + 1e-9) / 10 ** d for v, d in zip(rows, (1, 2, 3)))
    return max(one, .1), two, three


def harness_bands(inch):
    """[(its length, the plus allowed, True for a percentage)] of a harness block, shortest first."""
    i = 0 if inch else 1
    return [('TO %g' % up[i] if up else 'OVER %g' % lo[i], tol[i], not up)
            for (up, tol), lo in zip(HARNESS_LEN, [None] + [u for u, _ in HARNESS_LEN[:-1]])]


def harness_rows(inch, own=None):
    """The rows of a harness block, title first: wire length plus only by length, places along a run half of it each
    way. own: the amounts of this drawing's own, one for each band (ADR-392)."""
    bands = ['%s +%g%s' % (name, value, '%' if part else '')
             for (name, _std, part), value in zip(harness_bands(inch), own or [b[1] for b in harness_bands(inch)])]
    return ['HARNESS TOLERANCES:', '  LENGTH (NEVER SHORT): ' + '  '.join(bands[:2]), '    ' + '  '.join(bands[2:]),
            '  POSITIONS: \u00b1 HALF THE LENGTH TOLERANCE']


def ground_row(inch):
    return 'GROUND SURFACES \u00b1%s' % GROUND[0 if inch else 1]


def die_unsaid(note, said):
    """What the words on the drawing of a press brake punch or die leave out (rule 58d); [] for any other part."""
    return [what for what, words in _DIE_SAYS if not re.search(words, str(said or '').upper())] if is_brake_die(note) else []


def engraved_row(inch):
    return 'ENGRAVED MARKS: POSITION \u00b1%s' % ENGRAVED[0 if inch else 1]
