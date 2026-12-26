"""ADR-352, Daniel 2026-12-26: "A file which hasn't been approved may not have a revision letter stamped on it. Period." Read in the
PDF's own text: not in the REV box, not in the revision table, not in a triangle."""
import json
import os
import re
import shutil
import subprocess

import pytest

import engine_cli
from drawing_editor import exports
from sheet2d import drawingfile, render, revmarks
from sheet2d.commands import execute
from sheet2d.model import DrawingDocument
from sheet2d.pdf import MM, write_pdf
from sheet2d.sample import build_sample
from sheet2d.stampmap import stamp_map
from test_rev_letter_rule import MATERIAL, _asked, _says

WRITTEN = {}
DATA = os.path.join(os.path.dirname(os.path.abspath(__file__)), 'data', 'rev-letters')


def _change(letter=None, sheets=('s1', 's2')):
    """The sample (approved to Rev C) with an open change, one triangle on each of these sheets."""
    doc = execute(build_sample(), 'new_rev', dict({'by': 'DG', 'desc': 'HOLE TO 9'}, **({'rev': letter} if letter else {})))['document']
    for sheet in sheets:
        doc = execute(doc, 'place_rev_mark', {'sheet': sheet, 'x': 60, 'y': 60})['document']
    return doc


@pytest.fixture(autouse=True)
def sheets_written(monkeypatch):
    """What each PDF was written from, by its path: the test PCs of GitHub have no program that reads a PDF's text."""
    monkeypatch.setattr(render, 'write_pdf', lambda sheets, path, *a: WRITTEN.update({str(path): sheets}) or write_pdf(sheets, path, *a))
    yield
    WRITTEN.clear()


def _words(pdf):
    """[(page, text, x, y)] of every text in the PDF, y up from the bottom, in points."""
    return [(n, it[3], it[1] * MM, it[2] * MM) for n, sheet in enumerate(WRITTEN[str(pdf)], 1) for it in sheet.items if it[0] == 'tx' and it[3]]


def _first_change():
    """The sample as if only Rev A was approved, with Rev B open and one triangle on sheet 1."""
    doc = build_sample()
    doc['revlog'] = [r for r in doc['revlog'] if r['rev'] == 'A']
    doc['properties']['rev'] = 'A'
    for sheet in doc['sheets']:
        sheet['elements'] = [e for e in sheet['elements'] if e['type'] != 'rev_mark']
    doc = execute(doc, 'new_rev', {'by': 'DG', 'desc': 'HOLE TO 9'})['document']
    return execute(doc, 'place_rev_mark', {'sheet': 's1', 'x': 160, 'y': 185})['document']


def _in(words, page, box):
    x, y, w, h = box
    return [t for p, t, wx, wy in words if p == page and x <= wx <= x + w and y <= wy <= y + h]


def _places(pages, key='rev_letters'):
    return [(p['page'], e) for p in pages for e in p[key]]


@pytest.mark.parametrize('letter', ['D', 'AA'])
def test_the_pdf_leaves_the_letter_out_and_the_map_says_where(tmp_path, letter):
    doc = revmarks.vault_copy(dict(_change(letter), draft=None))
    exports.export_pdf(doc, str(tmp_path / 'open.pdf'))
    exports.export_pdf(doc, str(tmp_path / 'printed.pdf'), open_letters=True)
    left, printed = _words(tmp_path / 'open.pdf'), _words(tmp_path / 'printed.pdf')
    places = _places(stamp_map(DrawingDocument.from_dict(doc))['pages'])
    assert [(page, e['where']) for page, e in places] == [(1, 'table'), (1, 'marker'), (2, 'marker')]
    for page, e in places:
        assert (e['rev'], e['bold'], e['blank'], e['turn']) == (letter, True, True, 0)
        assert _in(left, page, e['box']) == [] and _in(printed, page, e['box']) == [letter]      # the box is where it would stand
        x, y = next((x, y) for p, t, x, y in printed if p == page and t == letter and _in([(p, t, x, y)], page, e['box']))
        assert (round(x, 1), round(y, 1)) == (round(e['center'][0], 1), round(e['center'][1], 1))
    assert 'HOLE TO 9' in [t for _p, t, _x, _y in left]           # the row's words stay


def test_the_letters_of_approved_revs_stay(tmp_path):
    doc = revmarks.vault_copy(dict(_change(), draft=None))
    exports.export_pdf(doc, str(tmp_path / 'a.pdf'))
    exports.export_pdf(doc, str(tmp_path / 'b.pdf'), open_letters=True)
    left, printed = (sorted((p, t) for p, t, _x, _y in _words(tmp_path / f)) for f in ('a.pdf', 'b.pdf'))
    for gone in [(1, 'D'), (1, 'D'), (2, 'D')]:
        printed.remove(gone)
    assert left == printed


def test_the_letter_fits_its_triangle():
    from sheet2d.font import text_width_mm
    for letter in ('B', 'D', 'M', 'W', 'AA', 'WW'):
        assert text_width_mm(letter, revmarks.TEXT_H, True) <= revmarks.letter_width(letter) < revmarks.side_of(letter)


def test_a_drawing_with_no_open_rev_has_an_empty_list_on_every_page():
    pages = stamp_map(DrawingDocument.from_dict(revmarks.vault_copy(build_sample())))['pages']
    assert len(pages) > 1 and [p['rev_letters'] for p in pages] == [[]] * len(pages)
    assert not any('rev_letters' in p for p in stamp_map(DrawingDocument.from_dict(_change()), open_letters=True)['pages'])


def test_every_other_pdf_of_an_open_change_leaves_it_out_too(tmp_path):
    """The editor's check print, the engine's own export and the sheet a script asks for."""
    doc = dict(_change(), draft=2)
    src = str(tmp_path / 'PRT-0043.srdrawing')
    drawingfile.write_drawing_file(src, doc)
    exports.export_pdf(doc, str(tmp_path / 'check.pdf'))
    execute(doc, 'export_pdf', {'path': str(tmp_path / 'engine.pdf')})
    got = engine_cli.run({'command': 'reexport', 'drawing': src, 'out_folder': str(tmp_path / 'o')})
    pages = stamp_map(DrawingDocument.from_dict(doc))['pages']
    for pdf in (tmp_path / 'check.pdf', tmp_path / 'engine.pdf', got['pdf']):
        words = _words(pdf)
        assert [_in(words, page, e['box']) for page, e in _places(pages)] == [[]] * 3
        for page in pages:
            box = page['fields']['rev']
            assert _in(words, page['page'], [box['center'][0] - 5, box['center'][1] - 5, 10, 10]) == []
        assert _in(words, 1, pages[0]['fields']['revdate']['box']) == []       # nor New rev's own date
    assert doc['properties']['rev'] == 'D' and doc['revlog'][-1]['rev'] == 'D'       # the drawing keeps its letter


def test_a_check_print_of_a_changed_released_drawing_has_no_letter_in_the_rev_box(tmp_path):
    doc = dict(build_sample(), draft=1)         # a spelling change: no row, and it will be C.01
    exports.export_pdf(doc, str(tmp_path / 'x.pdf'))
    box = stamp_map(DrawingDocument.from_dict(doc))['pages'][0]['fields']['rev']['box']
    assert _in(_words(tmp_path / 'x.pdf'), 1, box) == ['REV']
    exports.export_pdf(dict(doc, draft=None), str(tmp_path / 'y.pdf'))          # released: it is approved
    assert _in(_words(tmp_path / 'y.pdf'), 1, box) == ['REV', 'C']


def test_an_approved_rev_prints_its_letter_again(tmp_path):
    doc = execute(_change(), 'approve_rev', {'rev': 'D', 'date': '2026-12-20'})['document']
    exports.export_pdf(dict(doc, draft=None), str(tmp_path / 'x.pdf'))
    assert [t for _p, t, _x, _y in _words(tmp_path / 'x.pdf')].count('D') >= 5       # REV on two sheets, the row, two triangles
    assert not _places(stamp_map(DrawingDocument.from_dict(doc))['pages'])


def _new_rev(ses):
    ses.command('new_rev', {'by': 'DG', 'desc': 'Material'})
    ses.command('place_rev_mark', {'x': 100, 'y': 100})


def _saved(tmp_path, monkeypatch, says, change=_new_rev):
    """Save to vault of a part changed since Rev A, and what the vault got: (its PDF's words, its stamp map's pages)."""
    ses, _asked_, _say = _asked(tmp_path, monkeypatch, _says(**MATERIAL))
    state = ses.vault_client.checkout_state
    ses.vault_client.checkout_state = lambda number: dict(state(number), **says)
    change(ses)
    sent, upload = [], ses.vault_client.upload
    ses.vault_client.upload = lambda folder, handover: sent.append((folder, handover)) or upload(folder, handover)
    assert ses.command('save_to_vault', {'wanted': ['drawing_pdf']})['vault']['uploaded']
    folder, handover = sent[0]
    name = next(f['name'] for f in handover['files'] if f['role'] == 'drawing_pdf')
    assert ses.doc['properties']['rev'] == 'B'
    assert os.path.isfile(os.path.join(folder, name))
    return _words(ses.exports['pdf']), handover['stamp_map']['pages']


def test_save_to_vault_leaves_it_out_only_when_sparkcad_writes_it_in(tmp_path, monkeypatch):
    words, pages = _saved(tmp_path, monkeypatch, {'stampsRevLetters': True})
    assert [(e['where'], e['rev'], _in(words, page, e['box'])) for page, e in _places(pages)] == [('table', 'B', []), ('marker', 'B', [])]


@pytest.mark.parametrize('says', [{}, {'stampsRevLetters': False}, {'stampsRevLetters': None}])
def test_an_older_sparkcad_gets_the_letters_printed_as_before(tmp_path, monkeypatch, says):
    words, pages = _saved(tmp_path, monkeypatch, says)
    assert not any('rev_letters' in p for p in pages) and [t for _p, t, _x, _y in words].count('B') >= 2


def test_a_row_nobody_marked_as_open_is_open_when_sparkcad_never_released_it(tmp_path, monkeypatch):
    """A row that a script or the assistant wrote has no mark that says so."""
    def script(ses):
        _new_rev(ses)
        assert ses.doc['revlog'][-1].pop('draft')
    words, pages = _saved(tmp_path, monkeypatch, {'stampsRevLetters': True}, script)
    assert [(e['where'], _in(words, page, e['box'])) for page, e in _places(pages)] == [('table', []), ('marker', [])]
    assert pages[0]['fields']['revdate']['blank']


def test_the_file_names_carry_no_letter():
    assert drawingfile.file_name('PRT-0043', 'PLATE') == 'PRT-0043.srdrawing'


@pytest.mark.skipif(not shutil.which('pdftotext'), reason='no program here that reads a PDF')
def test_the_finished_file_read_back(tmp_path):
    """The same in the PDF file itself, by where its words stand."""
    doc = revmarks.vault_copy(dict(_change('AA'), draft=None))
    for name, printed in (('open.pdf', False), ('printed.pdf', True)):
        exports.export_pdf(doc, str(tmp_path / name), open_letters=printed)
        text = subprocess.run(['pdftotext', '-bbox', str(tmp_path / name), '-'], capture_output=True, text=True, check=True).stdout
        at = [(float(a), 792.0 - float(b), float(c), 792.0 - float(d)) for a, b, c, d in
              re.findall(r'xMin="([\d.]+)" yMin="([\d.]+)" xMax="([\d.]+)" yMax="([\d.]+)">AA<', text)]
        assert len(at) == (3 if printed else 0)
        for _page, e in _places(stamp_map(DrawingDocument.from_dict(doc))['pages']) if printed else ():
            assert any(x0 <= e['center'][0] <= x1 and y0 <= e['center'][1] <= y1 for x0, y1, x1, y0 in at)


def test_the_editor_page_itself_does_not_print():
    """Printed from a browser it would show the open letter, which the screen may. Tried in Chrome."""
    page = open(os.path.join(os.path.dirname(exports.__file__), 'static', 'index.html'), encoding='utf-8').read()
    assert re.search(r'@media print \{ body > \* \{ display: none !important; \}', page)


@pytest.mark.parametrize('name, doc', [('rev-AA-two-sheets', lambda: _change('AA')), ('rev-B', _first_change)])
def test_the_map_sparkcad_tests_its_stamp_with_is_still_the_one_made_here(tmp_path, name, doc):
    """tests/data/rev-letters: two made-up PDFs and their maps. sparkCAD's own tests fill in the same two, so a change here goes there
    too. `python tests/test_no_letter_before_approval.py` makes them again."""
    made = revmarks.vault_copy(dict(doc(), draft=None))
    with open(os.path.join(DATA, name + '.stamp-map.json'), encoding='utf-8') as f:
        assert json.load(f) == stamp_map(DrawingDocument.from_dict(made))
    assert os.path.getsize(os.path.join(DATA, name + '.pdf')) > 10000


def test_the_strip_and_the_list_show_the_approved_letter_only(monkeypatch):
    """sparkCAD's answers name the coming letter of an open change."""
    from srdp_lifecycle import strip, vault_client
    files = [{'file_name': 'P.srdrawing', 'stored': True, 'sha256': 'a' * 64, 'path': 'x'}]
    new = {'vault_id': 'PRT-0001', 'rev': 'A', 'working': {'files': files}, 'released': None, 'checked_out_by_me': True}
    change = dict(new, vault_id='PRT-0002', rev='B', released={'rev': 'A', 'files': files})
    done = dict(change, vault_id='PRT-0003', working=None, checked_out_by_me=False, released={'rev': 'B', 'files': files})
    vault = vault_client.HttpVault('http://vault.test')
    monkeypatch.setattr(vault, '_rpc', lambda name, args: [new, change, done])
    assert [(i['number'], i['rev']) for i in vault.items()] == [('PRT-0001', ''), ('PRT-0002', 'A'), ('PRT-0003', 'B')]
    cards = [strip.card(i['vault_id'], i) for i in (new, change, done)]
    assert [(c['rev'], c['state']['text']) for c in cards] == [
        ('', 'Change open, not released yet'), ('A', 'Change open on Rev A'), ('B', 'Released Rev B')]


if __name__ == '__main__':
    for _name, _doc in (('rev-AA-two-sheets', _change('AA')), ('rev-B', _first_change())):
        _doc = revmarks.vault_copy(dict(_doc, draft=None))
        exports.export_pdf(_doc, os.path.join(DATA, _name + '.pdf'))
        with open(os.path.join(DATA, _name + '.stamp-map.json'), 'w', encoding='utf-8', newline='\n') as _f:
            json.dump(stamp_map(DrawingDocument.from_dict(_doc)), _f, indent=1)
