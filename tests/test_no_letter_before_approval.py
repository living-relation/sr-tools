"""ADR-352, Daniel 2026-12-26: "no rev should appear until after it is approved or at the moment of approval. The revlog is allowed to show
the next approved Rev because that's also tied to the rav markers that are being put down which you do not want to appear blank"."""
import pytest

from drawing_editor import exports
from sheet2d import render, revmarks
from sheet2d.commands import execute
from sheet2d.pdf import write_pdf
from sheet2d.sample import build_sample
from sheet2d.scene import build_scene


@pytest.fixture
def printed(monkeypatch, tmp_path):
    """printed(doc, letter): how often each sheet of the drawing's PDF prints this text."""
    def prints(doc, letter='E'):
        got = []
        monkeypatch.setattr(render, 'write_pdf', lambda sheets, path, *a: got.extend(sheets) or write_pdf(sheets, path, *a))
        exports.export_pdf(doc, str(tmp_path / 'x.pdf'))
        return [sum(it[0] == 'tx' and it[3] == letter for it in sheet.items) for sheet in got]
    return prints


def _change():
    """The sample (approved to Rev C) with Rev E open (D is also a zone of the border), a triangle on each of its two sheets."""
    doc = execute(build_sample(), 'new_rev', {'by': 'DG', 'desc': 'HOLE TO 9', 'rev': 'E'})['document']
    for sheet in ('s1', 's2'):
        doc = execute(doc, 'place_rev_mark', {'sheet': sheet, 'x': 60, 'y': 60})['document']
    return doc


OPEN, APPROVED = [2, 1], [3, 2]         # the row and a triangle, a triangle; and REV on each sheet


@pytest.mark.parametrize('made', [
    lambda doc: dict(doc, draft=2),                             # the editor's check print
    lambda doc: dict(doc, draft=None),                          # the engine's own export
    lambda doc: revmarks.vault_copy(dict(doc, draft=None))],    # Save to vault
    ids=['check print', 'export', 'vault'])
def test_rev_is_blank_before_approval_and_the_table_and_the_triangles_show_the_letter(printed, made):
    doc = _change()
    assert printed(made(doc)) == OPEN
    assert doc['properties']['rev'] == 'E'          # the drawing itself knows it


def test_an_approved_rev_prints_in_the_title_block_too(printed):
    doc = execute(_change(), 'approve_rev', {'rev': 'E', 'date': '2026-12-20'})['document']
    assert printed(dict(doc, draft=None)) == APPROVED
    assert printed(dict(doc, draft=1)) == OPEN          # changed again, so what it shows is not approved


def test_a_drawing_only_change_shows_no_rev_until_it_is_approved(printed):
    doc = build_sample()
    doc['properties']['rev'] = 'C.01'
    assert printed(dict(doc, draft=1), 'C.01') == [0, 0] and printed(dict(doc, draft=None), 'C.01') == [1, 1]


def test_the_editor_shows_the_sheet_as_it_prints():
    doc = _change()
    approved = dict(execute(doc, 'approve_rev', {'rev': 'E', 'date': '2026-12-20'})['document'], draft=None)
    assert [build_scene(doc, s)['svg'].count('>E<') for s in ('s1', 's2')] == OPEN
    assert [build_scene(approved, s)['svg'].count('>E<') for s in ('s1', 's2')] == APPROVED


def test_the_words_about_an_open_version_name_no_letter():
    """sparkCAD's answer about the version of an open change has the coming letter in it."""
    from srdp_lifecycle.checkout import look_only, version_words
    seen = {'number': 'PRT-0001', 'which': 'working', 'rev': 'B', 'held_by': '', 'change_open': True}
    assert version_words(seen) == 'under change, last checked-in version' and 'Rev' not in look_only(seen)
    assert version_words(dict(seen, which='released', rev='A')) == 'Rev A, released'


def test_a_new_drawing_says_a_initial_before_its_first_save(printed):
    """Seen in work Fusion on 2026-12-27: the table of a new drawing said "(NO REV LOG)" until Save to vault."""
    doc = build_sample()
    doc['revlog'], doc['properties']['rev'] = [], ''
    assert sum(printed(dict(doc, draft=1), 'Initial')) == 1 and sum(printed(dict(doc, draft=1), '(NO REV LOG)')) == 0
