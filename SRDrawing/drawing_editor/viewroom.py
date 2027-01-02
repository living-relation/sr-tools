"""A balloon whose leader still crosses something goes to another view that has room for it (ADR-358, handbuilt-cad DRAWING-RULES 27a).
Daniel, 2026-12-26: "making the leaders longer so that they have more space or simply not calling out the items in that view and doing it
in another view where there is more room for more balloons".

Longer leaders come first: `callouts.settle` has tried every place near by when this runs. A view with nothing crossed is not looked at.
Every item keeps one balloon: what no other view can take stays where it is, and Checks tells its crossing. The engineer's own balloons
are never moved. The assembled 3D view takes one only when no other view does (ADR-227)."""
import copy
import math

from sheet2d.commands import execute
from sheet2d.model import DrawingDocument
from sheet2d.viewsheet import view_geometry

from . import links

NO_SPOT = (18.0, 12.0)      # how far from its tip `partpick.bubble_spot` puts a balloon when it found no free place


def crossed(doc, vid):
    """{balloon of view `vid`: how much is wrong with its leader}: 3 for each balloon it runs over, or whose leader runs over it, and for the
    view's caption; 1 for each leader it crosses or touches. Balloons with nothing wrong are left out."""
    from sheet2d.callouts import _through, meet, path_of, runs_into
    from sheet2d.canvas import balloon_radius
    from sheet2d.layoutcheck import caption_box
    from sheet2d.model import find_element, item_of
    from sheet2d.partpick import balloon_tip
    drawing = DrawingDocument.from_dict(doc)
    sheet, view = find_element(drawing, vid)
    caption = caption_box(drawing, sheet, view)
    at = [(b['id'], (float(b['x']), float(b['y'])) + tuple(balloon_tip(drawing, b)), balloon_radius(item_of(drawing, b.get('bom_key')) or ''))
          for b in sheet.get('elements') or [] if b.get('type') == 'balloon' and b.get('view') == vid and not b.get('off')]
    bad = {}
    for i, (one, p, r) in enumerate(at):
        if caption and runs_into(p, caption):
            bad[one] = bad.get(one, 0) + 3
        for other, q, r2 in at[:i]:
            worth = 3 if _through(p, q, r2) or _through(q, p, r) else 1 if meet(path_of(p, r), path_of(q, r2)) else 0
            if worth:
                bad[one], bad[other] = bad.get(one, 0) + worth, bad.get(other, 0) + worth
    return bad


def share(ses, doc, only=None):
    """The drawing with each of the program's balloons whose leader still crosses something on another view that shows its part and has a
    clean place for it; then the leaders of the exploded views off other parts (`offparts`). only: ids of the balloons that may go; None for all."""
    from .first_explode import ASSEMBLED, FLAT
    from .grown import _balloons, _own, _tips
    from .offparts import keep_off
    if ses.step is None:
        return doc
    views = [el['id'] for s in doc['sheets'] for el in links.views(s)
             if (el.get('kind') == 'exploded' or el['id'] in FLAT + (ASSEMBLED,)) and view_geometry(el.get('geom')) is not None]
    tips = {}

    def shows(vid):
        if vid not in tips:
            tips[vid] = _tips(ses.step, doc, vid)
        return tips[vid]
    for vid in views:
        stuck = set()
        while True:
            bad = crossed(doc, vid)
            mine = {b['id']: b for b in _balloons(doc, vid) if b['id'] in bad and b['id'] not in stuck and not _own(b)
                    and (only is None or b['id'] in only)}
            if not mine:
                break
            b = max(mine.values(), key=lambda b: (bad[b['id']], math.dist((b['x'], b['y']), (b['ax'], b['ay'])), b['id']))
            keys = {m['bom_key'] for m in mine.values()}
            others = sorted((v for v in views if v != vid and b['bom_key'] in shows(v)),       # the one that can take the most, then the emptiest
                            key=lambda v: (v == ASSEMBLED, -len(keys & set(shows(v))), len(_balloons(doc, v)), views.index(v)))
            new = next((d for d in (_taken(ses, doc, b, v, shows(v)[b['bom_key']]) for v in others) if d), None)
            if new is None:
                stuck.add(b['id'])
            else:
                doc = new
    for vid in views:
        doc = keep_off(ses, doc, vid, only)
    return doc


def _taken(ses, doc, b, vid, tip):
    """The drawing with the balloon `b` on view `vid` instead, or None when that view has no clean place for it."""
    from sheet2d.callouts import TIP_MIN_SEP
    from sheet2d.canvas import balloon_radius
    from sheet2d.model import item_of
    from .first_explode import FLAT, FLAT_MOST, tie
    from .grown import _balloons
    there = _balloons(doc, vid)
    if vid in FLAT and len(there) >= FLAT_MOST or any(math.dist((tip['x'], tip['y']), (o['ax'], o['ay'])) < 0.6 * TIP_MIN_SEP for o in there):
        return None
    before, key = crossed(doc, vid), b['bom_key']
    doc = execute(copy.deepcopy(doc), 'delete_balloon', {'id': b['id']})['document']
    sheet, el = links.find_view(doc, vid)
    x, y = ses._bubble_spot(doc, sheet['id'], el, tip['x'], tip['y'], balloon_radius(item_of(DrawingDocument.from_dict(doc), key) or ''))
    if math.isclose(abs(x - tip['x']), NO_SPOT[0]) and math.isclose(abs(y - tip['y']), NO_SPOT[1]):
        return None
    ident = ('ab-%s-%s-0' % (vid, key)).replace(':', '-')
    doc = execute(doc, 'place_balloon', {'id': ident, 'sheet': sheet['id'], 'bom_key': key, 'view': vid, 'auto': True,
                                         'x': x, 'y': y, 'ax': tip['x'], 'ay': tip['y']})['document']
    tie(doc, vid, {key: tip})
    after = crossed(doc, vid)
    return None if ident in after or sum(after.values()) > sum(before.values()) else doc
