"""How the parts of an assembly are made, for its tolerance block: an assembly never asks for more than a part in it holds (handbuilt-cad
DRAWING-RULES 58e, `dwg.asm_part`, ADR-394). Plain Python: no Fusion and no OCP."""
import re

from . import processes as P

_BOUGHT = re.compile(r'PURCHASED|BOUGHT|\bOTS\b|OFF.THE.SHELF', re.I)


def parts(doc):
    """[(item number, process words or None, material)] of the rows that set a tolerance. A fastener, a bought part and a wire harness
    set none: their makers' own, and a length block. None: nobody said how it is made; the parts list only has its material's words."""
    from srdp_lifecycle.hardware import FASTENER, SMART, read_name

    from .meshparts import is_hardware, says_board
    out = []
    for row in doc.bom:
        pn, desc, mat = (str(row.get(k) or '').strip() for k in ('pn', 'desc', 'mat'))
        if str(row.get('mfr') or '').strip() or _BOUGHT.search(mat) or 'harness' in P.keys(desc):
            continue
        if not row.get('sub') and (SMART.match(pn) and FASTENER.search(desc.split(',')[0]) or read_name(pn) or is_hardware(desc)):
            continue
        said = [k for k in P.keys(mat) if k in P.TOL_CLASS and k not in ('pcb', 'generic')]       # FR4 is what a part is of, not how it is made
        out.append((row.get('item'), 'PCB' if says_board(pn, desc) else mat if said else None, mat))
    return out


def unsaid(doc):
    """The line for Checks: which parts nobody said how they are made, so the block goes by a guess. None once the engineer picked the block."""
    from .model import is_assembly, props_with_process
    from .tolblock import picked
    props = props_with_process(doc) if is_assembly(doc) else {}
    if props.get('made_parts') is None or picked(props) or props.get('tol') or props.get('tol_tiers'):
        return []
    left = [str(item) for item, said, _mat in parts(doc) if not said]
    if not left:
        return []
    return ['the parts list does not say how item%s %s %s made, so the tolerance block takes the numbers of bent sheet metal: pick the block of the loosest '
            'part on the Sheet tab' % ('' if len(left) == 1 else 's', ', '.join(left) if len(left) <= 6 else ', '.join(left[:6]) + ' and %d more' % (len(left) - 6),
                                       'is' if len(left) == 1 else 'are')]
