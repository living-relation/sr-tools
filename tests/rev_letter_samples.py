"""Two made-up drawings with a rev that is not approved, as Save to vault sends them, with their stamp maps: tests/data/rev-letters.
sparkCAD tests its approval stamp with them (ADR-352). `python tests/rev_letter_samples.py` makes them again."""
import json
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, '..', 'SRDrawing'))

from drawing_editor import exports  # noqa: E402
from sheet2d import revmarks  # noqa: E402
from sheet2d.commands import execute  # noqa: E402
from sheet2d.model import DrawingDocument  # noqa: E402
from sheet2d.sample import build_sample  # noqa: E402
from sheet2d.stampmap import stamp_map  # noqa: E402

DATA = os.path.join(HERE, 'data', 'rev-letters')


def _change(letter=None, sheets=('s1', 's2')):
    """The sample (approved to Rev C) with an open change, one triangle on each of these sheets."""
    doc = execute(build_sample(), 'new_rev', dict({'by': 'DG', 'desc': 'HOLE TO 9'}, **({'rev': letter} if letter else {})))['document']
    for sheet in sheets:
        doc = execute(doc, 'place_rev_mark', {'sheet': sheet, 'x': 60, 'y': 60})['document']
    return doc


def _first_change():
    """The sample as if only Rev A was approved, with Rev B open and one triangle on sheet 1."""
    doc = build_sample()
    doc['revlog'] = [r for r in doc['revlog'] if r['rev'] == 'A']
    doc['properties']['rev'] = 'A'
    for sheet in doc['sheets']:
        sheet['elements'] = [e for e in sheet['elements'] if e['type'] != 'rev_mark']
    doc = execute(doc, 'new_rev', {'by': 'DG', 'desc': 'HOLE TO 9'})['document']
    return execute(doc, 'place_rev_mark', {'sheet': 's1', 'x': 160, 'y': 185})['document']


if __name__ == '__main__':
    for name, doc in (('rev-AA-two-sheets', _change('AA')), ('rev-B', _first_change())):
        doc = revmarks.vault_copy(dict(doc, draft=None))
        exports.export_pdf(doc, os.path.join(DATA, name + '.pdf'))
        with open(os.path.join(DATA, name + '.stamp-map.json'), 'w', encoding='utf-8', newline='\n') as f:
            json.dump(stamp_map(DrawingDocument.from_dict(doc)), f, indent=1)
