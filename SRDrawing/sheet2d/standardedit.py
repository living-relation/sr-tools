"""What an app owner sees while changing a tolerance block or a sheet template (ADR-393): a live sample as the sheet prints it, what
stops the submit, and what changed since the approved rev. The same answers are for the one who approves.
Plain Python: no Fusion and no OCP."""
import copy

from . import blocks as B
from . import standards as S
from .formats import (
    CONTINUATION, FIELDS, SIZES, attach_template, block_rects, box_problems, clean_template, default_template, format_key, sheet_format,
)

MARGIN = 10.0
TOL_ROOM = (92.0, 44.0)         # the tolerance rows are set for a box this large (`canvas.TOL_W`, TOL_TOP)
FIELD_NAMES = {
    'logo': 'Company logo', 'title': 'Description', 'pn': 'Part number', 'rev': 'Rev', 'material': 'Material', 'scale': 'Scale', 'units': 'Units',
    'size': 'Sheet size', 'size_letter': 'Sheet size, letter only', 'sheet': 'Sheet number', 'drawn': 'Drawn by', 'approved': 'Approved by', 'date': 'Date',
    'source': 'Model file', 'tol': 'Tolerance block', 'angle': 'Projection symbol', 'sheet1': 'See sheet 1', 'project': 'Project', 'static': 'Your own text',
}
NEEDED = {False: ('logo', 'title', 'pn', 'rev', 'material', 'scale', 'units', 'size', 'sheet', 'drawn', 'approved', 'date', 'tol', 'angle'),
          True: ('logo', 'pn', 'rev', 'scale', 'units', 'size_letter', 'sheet', 'sheet1')}
# As long as they come: a template must hold these.
SAMPLE = {'title': 'BRACKET, MOTOR MOUNT, LEFT HAND', 'pn': 'PRT-000000', 'rev': 'A', 'material': '5052-H32 ALUMINUM', 'scale': '1:2', 'units': 'in',
          'drawn': 'ABC', 'approved': 'XYZ', 'approved_date': '2026-12-31', 'source': 'PRT-000000 BRACKET, MOTOR MOUNT'}


def start(kind, key):
    """The record a change starts from: the vault's as this PC has it, else the built-in one; None when there is neither."""
    have = S.have_all().get((kind, key))
    if have:
        return copy.deepcopy(have)
    if kind == S.BLOCK:
        return copy.deepcopy(B.built_in().get(key))
    size, _, more = key.partition(':')
    return default_template(size, bool(more)) if size in SIZES and more in ('', CONTINUATION) else None


def names():
    """[{'kind', 'key', 'name', 'group', 'rev', 'retired'}] of every block and template there is, in the order of the list."""
    have, out = S.have_all(), []
    blocks = dict(B.built_in(), **S.blocks())
    for key, b in sorted(blocks.items(), key=lambda kv: (kv[1].get('order', 0), kv[0])):
        out.append({'kind': S.BLOCK, 'key': key, 'name': b['name'], 'group': b['group'], 'rev': b.get('rev') or '', 'retired': bool(b.get('retired'))})
    for size, (_w, _h, label) in SIZES.items():
        for more in (False, True):
            key = format_key(size, more)
            out.append({'kind': S.TEMPLATE, 'key': key, 'name': label + (', sheet 2 and on' if more else ''), 'group': 'Sheet templates',
                        'rev': (have.get((S.TEMPLATE, key)) or {}).get('rev') or '', 'retired': False})
    return out


def checked(kind, content):
    """The record as the vault keeps it; ValueError in plain words. The rev letter is the vault's own, so it is left out."""
    if not isinstance(content, dict):
        raise ValueError('Something is missing. Fill in every box')
    try:
        out = B.clean(content) if kind == S.BLOCK else clean_template(content)
    except (AttributeError, KeyError, TypeError):
        raise ValueError('Something is missing. Fill in every box') from None
    out.pop('rev', None)
    return out


def look(kind, content, was=None):
    """{'content': checked, 'pictures': [[title, svg]], 'problems': [[text, stops]], 'changes': [[what, was, now]]} for what the owner has
    typed so far; {'error': in plain words} while it cannot be read. was: the one in use, None for a new one."""
    try:
        now = checked(kind, content)
    except ValueError as e:
        return {'error': str(e)}
    if kind == S.BLOCK:
        others = [b for b in dict(B.built_in(), **S.blocks()).values()]
        problems, pictures = B.doubts(now, others), [['Inches', block_picture(now, 'in')], ['Millimeters', block_picture(now, 'mm')]]
        changes = block_changes(was, now)
    else:
        problems, pictures = template_doubts(now), [['', template_picture(now)]]
        changes = template_changes(was, now)
    return {'content': now, 'pictures': pictures, 'problems': [list(p) for p in problems], 'changes': changes}


def _sheet(size, template, more=False, tol=None, units='in'):
    """(svg, template as drawn) of an empty sheet with this template."""
    from .model import DrawingDocument
    from .render import render_sheets
    from .scene import render_svg
    props = dict(SAMPLE, units=units, tol=tol)
    doc = attach_template({'version': 1, 'properties': props, 'revlog': [{'rev': 'A', 'desc': 'RELEASED', 'by': 'ABC', 'date': '2026-12-31'}],
                           'sheets': [{'id': 's%d' % i, 'size': size, 'elements': []} for i in range(1 + more)]}, template)
    sheet = render_sheets(DrawingDocument.from_dict(doc))[int(more)]
    return render_svg(sheet.items, SIZES[size][0], SIZES[size][1])


def template_picture(template):
    return _sheet(template['size'], template, template.get('kind') == CONTINUATION)


def block_picture(block, unit):
    """The tolerance box of a B sheet with this block in it, drawn by the drawing code itself."""
    from .annotate import sample_text
    template = sheet_format(None, 'B')
    svg = _sheet('B', template, tol=sample_text(block, unit), units=unit)
    rect = dict(block_rects(template)).get('the tolerance block') or (0, 0, 431.8, 279.4)
    x0, y0, x1, y1 = rect[0] - 1, rect[1] - 1, rect[2] + 1, rect[3] + 1
    head, _, rest = svg.partition('viewBox="')
    return '%sviewBox="%.2f %.2f %.2f %.2f"%s' % (head, x0, SIZES['B'][1] - y1, x1 - x0, y1 - y0, rest.partition('"')[2])


def _name(box):
    return box['label'] or FIELD_NAMES.get(box['field'], box['field'])


def template_doubts(template):
    """[(text, True when it stops the submit)] of a template."""
    more, boxes, out = template.get('kind') == CONTINUATION, template['boxes'], []
    fields = [b['field'] for b in boxes]
    for field in NEEDED[more]:
        if field not in fields:
            out.append(('The %s box is missing' % FIELD_NAMES[field], True))
    for field in dict.fromkeys(f for f in fields if f != 'static' and fields.count(f) > 1):
        out.append(('%s is there twice' % FIELD_NAMES[field], False))
    w, h = template['width'], template['height']
    for b in boxes:
        if b['x'] < MARGIN - 0.05 or b['y'] < MARGIN - 0.05 or b['x'] + b['w'] > w - MARGIN + 0.05 or b['y'] + b['h'] > h - MARGIN + 0.05:
            out.append(('%s reaches over the border' % _name(b), True))
        if b['field'] == 'tol' and (b['w'] < TOL_ROOM[0] - 0.05 or b['h'] < TOL_ROOM[1] - 0.05) and min(w, h) > 216:
            out.append(('The tolerance block needs a box %g by %g mm at least' % TOL_ROOM, True))
    for i, a in enumerate(boxes):
        for b in boxes[i + 1:]:
            if min(a['x'] + a['w'], b['x'] + b['w']) - max(a['x'], b['x']) > 0.1 and min(a['y'] + a['h'], b['y'] + b['h']) - max(a['y'], b['y']) > 0.1:
                out.append(('%s lies over %s' % (_name(a), _name(b)), True))
    info = dict(SAMPLE, size=template['size'], date='2026-12-31')
    out += [(line[:1].upper() + line[1:], True) for line in box_problems(template, info, 1 + more, 10)]
    rects = dict(block_rects(template))
    title = rects.get('the title block')
    if title and abs(title[2] - (w - MARGIN)) > 0.1:
        out.append(('The title block does not end at the right border: the parts list stands on it there', False))
    if title and title[3] > h / 2:
        out.append(('The title block reaches over half of the sheet', True))
    return list(dict.fromkeys(out))


def _say(value):
    if value in (None, '', [], ()):
        return ''
    if isinstance(value, bool):
        return 'yes' if value else 'no'
    if isinstance(value, (list, tuple)):
        return ', '.join(_say(v) for v in value)
    return '%g' % value if isinstance(value, float) else str(value)


MATERIAL_NAMES = {'': 'any', 'soft': 'plastic or wood', 'nylon': 'nylon'}


def _thick(thick):
    if not thick:
        return ''
    return '%s %g in%s' % ('over' if thick['over'] else 'under', thick['in'], ', that size too' if thick['limit'] else '')


def _flat(block):
    """{what it is called on the screen: what it says} of a block, in the order of the form."""
    if block is None:
        return {}
    out = {'Name': block['name'], 'Group': block['group'], 'Processes': _say([k.replace('_', ' ') for k in block['process']]), 'Words in the process note': _say(block['words']),
           'Material': MATERIAL_NAMES[block['material']], 'Thickness': _thick(block['thick'])}
    for unit, signs in B.ROWS.items():
        for part, said in (('', ''), ('_height', ', height')):
            for sign, v in zip(signs, block.get(unit + part) or ()):
                out['%s %s%s' % (sign, 'in' if unit == 'in' else 'mm', said)] = '\u00b1' + _say(v)
        for i, t in enumerate((block.get('lines') or {}).get(unit) or []):
            out['Line %d, %s' % (i + 1, unit)] = t
        last = 0
        for up, plus in (block.get('harness') or {}).get(unit) or []:
            out['Wire %s %g %s' % ('to' if up else 'over', up or last, unit)] = '+%g%s' % (plus, '' if up else ' %')
            last = up or last
    out['Angles'] = '\u00b1%g\u00b0' % block['angle'] if block.get('angle') else ''
    out['Percent of a large size'] = '\u00b1%g%%' % block['percent'] if block.get('percent') else ''
    out['Angles of a long bend'] = '\u00b1%g\u00b0' % block['angle_long'] if block.get('angle_long') else ''
    out['In the list'] = 'no, retired' if block.get('retired') else 'yes'
    return out


def block_changes(was, now):
    old, new = _flat(was), _flat(now)
    return [[k, old.get(k, ''), new.get(k, '')] for k in dict.fromkeys(list(new) + list(old)) if old.get(k, '') != new.get(k, '')]


def template_changes(was, now):
    """One line for each box that came, went, moved, changed size or says something else."""
    old, new = ({b['id']: b for b in (t or {}).get('boxes') or []} for t in (was, now))
    out = []
    for bid in dict.fromkeys(list(new) + list(old)):
        a, b = old.get(bid), new.get(bid)
        if a is None or b is None:
            out.append([_name(a or b), '' if a is None else 'there', 'removed' if b is None else 'new, %g by %g mm' % (b['w'], b['h'])])
            continue
        for what, said in (('place', lambda r: '%g, %g mm' % (r['x'], r['y'])), ('size', lambda r: '%g by %g mm' % (r['w'], r['h'])),
                           ('shows', lambda r: FIELD_NAMES.get(r['field'], r['field'])), ('label', lambda r: r['label']), ('text', lambda r: r.get('text') or '')):
            if said(a) != said(b):
                out.append(['%s, %s' % (_name(b), what), said(a), said(b)])
    return out


def choices():
    """What the form offers."""
    from .processes import PROCESSES
    return {'fields': [[f, FIELD_NAMES[f]] for f in FIELDS if f in FIELD_NAMES], 'materials': [[k, v] for k, v in MATERIAL_NAMES.items()],
            'processes': [[k, PROCESS_NAMES[k]] for k in PROCESSES if k in PROCESS_NAMES], 'rows': B.ROWS}


PROCESS_NAMES = {
    'generic': 'Assembly, or no process named', 'mill': 'Milled', 'turn': 'Turned', 'saw': 'Sawn', 'brake_die': 'Press brake punch or die', 'router': 'Routed',
    'laser': 'Laser cut', 'co2_laser': 'CO2 laser cut', 'waterjet': 'Waterjet cut', 'plasma': 'Plasma cut', 'punch': 'Punched', 'press_brake': 'Press brake',
    'welded_sheet': 'Welded sheet metal', 'large_weldment': 'Large weldment', 'mjf': 'MJF', 'sls': 'SLS', 'sla': 'SLA', 'fdm': 'FDM', 'printed': '3D printed, no method named',
    'pcb': 'Circuit board', 'harness': 'Wire harness', 'laser_engrave': 'Engraved',
}
