from sheet2d import canvas as D
from sheet2d import revs as R

LONG = 'Lug machined integral with the flange (N6 option 2), M5 screws + dowels deleted; first drawing issued (#279)'


def _texts(sh):
    return [it[3] for it in sh.items if it[0] == 'tx']


def test_long_text_wraps_never_truncates():
    rows = [R.RevEntry('A', 'Initial', 'DG', '14/10/26'), R.RevEntry('G', LONG, 'DG', '17/10/26')]
    sh = D.Sheet()
    x0, y0, x1, y1 = D.revlog_table(sh, rows)
    tx = _texts(sh)
    assert not any('...' in t for t in tx)
    assert ' '.join(tx).replace('  ', ' ').count('dowels') == 1
    assert round(x1 - x0, 6) == sum(D.REVLOG_COLS) and x1 == D.PW - 10 and y1 == D.PH - 10
    assert (y1 - y0) > D.REVLOG_RH * 4
    assert D.revlog_rect(rows) == (x0, y0, x1, y1)


def test_cap_counts_releases_and_font_shrinks_before_growing():
    rows = [R.RevEntry(letter, LONG * 2, 'DG', '17/10/26') for letter in 'BCDEFG']
    cells, hts, (hd, ho), tot = D.revlog_layout(rows)
    assert len(cells) == 6
    assert hd < D.REVLOG_H[0]
    assert tot <= D.REVLOG_MAX_H or hd == D.REVLOG_HMIN


def test_description_uses_the_column_width():
    from sheet2d.font import text_width_mm
    wide = D.REVLOG_COLS[D.REVLOG_DESC]
    text = 'Added the bracket and updated the note list'
    old_count = int((wide - 1.5) / (D.REVLOG_H[0] * 0.82))
    assert len(text) > old_count
    assert text_width_mm(text, D.REVLOG_H[0]) <= wide - 1.0
    cells, _hts, _fonts, _tot = D.revlog_layout([R.RevEntry('B', text, 'DG', '01/11/26')])
    assert cells[0][D.REVLOG_DESC] == [text]


def test_short_rows_keep_old_height():
    rows = [R.RevEntry('A', 'Initial', 'DG', '17/10/26')]
    assert D.revlog_rect(rows)[1] == D.PH - 10 - 3 * D.REVLOG_RH


def test_the_columns_are_as_wide_as_their_longest_text():
    """handbuilt-cad DRAWING-RULES 8 (ADR-372): 108 mm as before, 1 mm of room on each side of the short ones."""
    from sheet2d.font import text_width_mm
    assert sum(D.REVLOG_COLS) == 108
    for k, text in ((0, 'ECR-999999'), (4, '12/27/2026')):
        assert 1.5 <= D.REVLOG_COLS[k] - text_width_mm(text, D.REVLOG_H[1]) <= 3.5


def test_dates_print_month_day_year_with_their_zeros():
    """Daniel 2026-12-26: "Two digits two digits four digits always" (ADR-369)."""
    sh = D.Sheet()
    D.revlog_table(sh, [R.RevEntry('B', 'x', 'DG', '03/04/26'), R.RevEntry('C', 'y', 'DG', '')])
    assert '04/03/2026' in _texts(sh) and '03/04/26' not in _texts(sh)
    assert R.to_mmddyyyy('2026-01-02') == '01/02/2026' and R.to_mmddyyyy('') == '' and R.to_mmddyyyy('soon') == 'soon'


def test_the_ecr_number_comes_first_and_two_stack():
    sh = D.Sheet()
    D.revlog_table(sh, [R.RevEntry('A', 'Initial', 'DG', '01/02/26'), R.RevEntry('B', 'x', 'DG', '03/04/26', 'ECR-7, ECR-123456')])
    at = {it[3]: it for it in sh.items if it[0] == 'tx'}
    assert at['ECR'][1] < at['REV'][1] < at['DESCRIPTION'][1] and at['ECR-7'][1] == at['ECR-123456'][1] == at['ECR'][1]
    assert at['ECR-7'][2] > at['ECR-123456'][2]


def test_an_ecr_number_is_typed_as_the_app_shows_it():
    import pytest
    assert R.ecr_numbers('ecr-12') == ['ECR-12'] and R.ecr_numbers('12 13,12') == ['ECR-12', 'ECR-13'] and R.ecr_numbers('') == []
    for bad in ('pending', 'ECR-', 'ECR-12a', '1234567'):
        with pytest.raises(ValueError, match='no ECR number'):
            R.ecr_numbers(bad)


def test_the_ecr_number_is_kept_in_the_file_and_an_older_file_reads(tmp_path):
    from sheet2d.commands import execute
    from sheet2d.model import DrawingDocument
    path = str(tmp_path / 'REVLOG.md')
    rows = [R.RevEntry('A', 'Initial', 'DG', '01/02/26'), R.RevEntry('B', 'x', 'DG', '03/04/26', 'ECR-7')]
    R.write_revlog(path, rows)
    assert R.read_revlog(path) == rows
    with open(path, 'w') as f:
        f.write('| Rev | Description | By | Date |\n|---|---|---|---|\n| A | Initial | DG | 01/02/26 |\n')
    assert R.read_revlog(path) == rows[:1]
    doc = execute(None, 'add_sheet', {'id': 's1'})['document']
    for rev in ('A', 'B'):
        doc = execute(doc, 'add_revision', {'rev': rev, 'by': 'DG', 'desc': 'x', 'date': '2026-02-01'})['document']
    doc = execute(doc, 'edit_rev_desc', {'rev': 'B', 'ecr': '7'})['document']
    assert (doc['revlog'][1]['desc'], doc['revlog'][1]['ecr']) == ('x', 'ECR-7') and 'ecr' not in doc['revlog'][0]
    doc = execute(doc, 'edit_rev_desc', {'rev': 'B', 'desc': 'new words'})['document']
    doc = execute(doc, 'approve_rev', {'rev': 'B', 'date': '2026-02-03'})['document']
    row = DrawingDocument.from_dict(doc).to_dict()['revlog'][1]
    assert (row['desc'], row['ecr'], row['date']) == ('new words', 'ECR-7', '03/02/26')
    doc = execute(doc, 'edit_rev_desc', {'rev': 'B', 'ecr': ''})['document']
    assert 'ecr' not in doc['revlog'][1]
