"""Find the fasteners in the open design that must come from SR Fastener and did not (ADR-347). The rule itself is in
srdp_lifecycle/sr_fasteners.py and the measuring in fastener_shape.py; this file only goes through the design."""
import fastener_shape
from srdp_lifecycle import part_numbers, sr_fasteners

MOST_SOLIDS = 60        # solids of one part looked at one by one: a part drawn with its screws in it has few


def _safe(fn, default=None):
    try:
        return fn()
    except Exception:  # noqa: BLE001 - what Fusion cannot say about one part must not stop the read
        return default


def _measure(body, point):
    def of_fusion(x, y, z):
        import adsk.core
        return adsk.core.Point3D.create(x, y, z)
    return _safe(lambda: fastener_shape.measure(body, point or of_fusion))


def mark(design, records, comps, solids_of, part_id, file_of, point=None):
    """Give each record of a fastener its 'sr_has' (sr_fasteners.judge) and 'sits_in' [{'in', 'file', 'count'}]. comps: {part id:
    component}; solids_of(component); file_of(component): the name of the file a linked component comes from. Returns why
    nothing could be checked, or ''. A bought part made of several components keeps the screws its maker put in it."""
    try:
        sr_fasteners.core()
    except Exception as e:  # noqa: BLE001 - a damaged SR Fastener folder: said in Checks, the drawing is still made
        return 'The fasteners were not checked: the SR Fastener part of SR Tools is missing or damaged on this PC (%s). Install SR Tools again' % (
            (str(e).splitlines() or ['no reason given'])[0])
    found = set()
    for rec in records:
        if rec.get('fastener_pn') or rec.get('holds') or rec.get('has_children') or rec['id'] not in comps:
            continue
        solids = solids_of(comps[rec['id']])
        has = None
        if len(solids) == 1:
            look = _measure(solids[0], point)
            rec['solid_read'] = bool(look)      # then this rule has said what there is to say, and no word check comes after it
            has = sr_fasteners.judge(rec, look)
        elif 1 < len(solids) <= MOST_SOLIDS and part_numbers.classify(rec)['source'] == 'made':
            has = _first_inside(solids, point)
        if has:
            rec['sr_has'] = has
            found.add(rec['id'])
    if found:
        _where(design.rootComponent, records, found, part_id, file_of)
    return ''


def _first_inside(solids, point):
    """A fastener drawn as one of the solids of a part Spark makes. Only its own solid's name says what it is."""
    for body in solids:
        look = _measure(body, point)
        has = sr_fasteners.judge({'name': _safe(lambda: body.name, '') or ''}, look) if look else None
        if has and has['level'] == sr_fasteners.BLOCK:
            return dict(has, solid=_safe(lambda: body.name, '') or 'a solid')
    return None


def _where(root, records, found, part_id, file_of):
    places = {cid: {} for cid in found}
    holders = {cid for rec in records for cid in rec.get('around') or ()}       # they only hold an imported part
    occs = root.allOccurrences
    for i in range(occs.count):
        occ = occs.item(i)
        cid = part_id(occ.component)
        if cid not in found:
            continue
        above, file = _safe(lambda: occ.assemblyContext), ''
        while above is not None and part_id(above.component) in holders:
            above = _safe(lambda: above.assemblyContext)
        parent = above.component.name if above is not None else ''
        while above is not None and not file:
            if _safe(lambda: above.isReferencedComponent, False):
                file = file_of(above.component) or above.component.name
            above = _safe(lambda: above.assemblyContext)
        places[cid][(parent, file)] = places[cid].get((parent, file), 0) + 1
    for rec in records:
        if rec['id'] in found:
            rec['sits_in'] = [{'in': parent, 'file': file, 'count': n} for (parent, file), n in places[rec['id']].items()]
