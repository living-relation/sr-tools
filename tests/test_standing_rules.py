"""Rules Daniel gave more than once that hold for the whole package, not for one feature (ADR-349).

Each finder below is also run on a made-up miss, so a check that stops seeing anything fails too."""
import ast
import os
import re
import subprocess

import pytest

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
ADDINS = ('SRDrawing', 'SRExport', 'SRBom', 'SRFastener')
OURS_NOT = ('explode-editor.js', 'explode-planner.js', 'three.module.js')      # built from other people's code


def _files(*ends):
    for addin in ADDINS:
        for folder, _, names in os.walk(os.path.join(ROOT, addin)):
            for name in names:
                if name.endswith(ends) and name not in OURS_NOT:
                    path = os.path.join(folder, name)
                    with open(path, encoding='utf-8') as f:
                        yield os.path.relpath(path, ROOT).replace(os.sep, '/'), f.read()


def _hits(rx, texts):
    return ['%s: %s' % (where, m.group(0)) for where, text in texts for m in re.finditer(rx, text)]


def _docstrings(tree):
    for node in ast.walk(tree):
        body = getattr(node, 'body', None)
        if isinstance(body, list) and body and isinstance(body[0], ast.Expr) and isinstance(body[0].value, ast.Constant):
            yield id(body[0].value)


def _words(name, text):
    """The pieces of text in a file a person may read: strings with a space in them, and what a page shows. Comments and docstrings don't count."""
    if name.endswith('.py'):
        tree = ast.parse(text)
        skip = set(_docstrings(tree))
        return [n.value for n in ast.walk(tree)
                if isinstance(n, ast.Constant) and isinstance(n.value, str) and ' ' in n.value and id(n) not in skip]
    text = re.sub(r'(?s)<!--.*?-->|/\*.*?\*/', ' ', text)
    text = re.sub(r'(?m)(^|\s)//.*$', ' ', text)
    shown = re.findall(r'>([^<>{}]*\s[^<>{}]*)<', text) if name.endswith('.html') else []
    return shown + [s for _, s in re.findall(r'''(["'`])((?:(?!\1)[^\\\n]|\\.)* (?:(?!\1)[^\\\n]|\\.)*)\1''', text)]


# ---- our engine only (ADR-072, ADR-093) ----

FUSION_DRAWING = r'adsk\.drawing\b|import drawing\b|DrawingProductType|DrawingExportManager|createPDFExportOptions|FusionDrawingDocumentType|\.f2d\b'


def test_no_file_of_the_package_reaches_fusions_drawing_engine():
    assert _hits(FUSION_DRAWING, _files('.py', '.js', '.html')) == []
    assert _hits(FUSION_DRAWING, [('miss.py', 'import adsk.core, adsk.drawing')])


# ---- what we make and read (ADR-013, ADR-018, ADR-028) ----

def test_no_dwg_is_made_and_the_engine_never_reads_an_f3d():
    assert _hits(r'''(?i)["'][^"'\n]*\.dwg["']|createDWG\w*''', _files('.py', '.js')) == []
    engine = [(p, t) for p, t in _files('.py') if p.startswith(('SRDrawing/sheet2d/', 'SRDrawing/vieweng/'))]
    assert len(engine) > 50 and _hits(r'''(?i)["'][^"'\n]*\.f3d["']''', engine) == []


# ---- the vault gives every number (ADR-019) ----

NUMBER_MADE_HERE = r'''["'][^"'\n]*(?:PRT|SUB|ASY|CBL|WIR|%s|\{\w*\})-(?:%0\d?d|\{\w*:0\dd?\})'''


def test_no_code_makes_up_a_part_number():
    assert _hits(NUMBER_MADE_HERE, _files('.py')) == []
    for miss in ("'PRT-%04d' % n", "'%s-%04d' % (kind, n)", "f'{kind}-{n:04d}'"):
        assert re.search(NUMBER_MADE_HERE, miss), miss


# ---- words (ADR-289, ADR-301, ADR-305) ----

BANNED_WORDS = (
    (r'(?i)\b(?:slanted|tilted|oval|angled|skewed|oblique)[ -](?:\w+ )?holes?\b|\bholes? (?:is|are|at) (?:slanted|tilted|an angle)', 'there are no slanted holes'),
    (r"(?i)\b(?:part|component|item)(?:'s|s')? names?\b", 'a part has a part number and a description; a name is only for a file'),
    (r'(?i)\bscale as shown\b|^\s*as shown\s*$', 'the SCALE box prints the ratio'),
)
# Where the words stand for something else. One entry per line, with why.
WORDS_THAT_STAY = {
    ('SRFastener/fastener_core.py', 'component name'),      # Fusion's own field, in a stop on a wrong catalog; no engineer sees it
}


def _banned(texts):
    return ['%s: "%s" (%s)' % (where, piece.strip()[:120], why) for where, text in texts for piece in _words(where, text)
            for rx, why in BANNED_WORDS if re.search(rx, piece) and (where, piece) not in WORDS_THAT_STAY]


def test_nothing_on_screen_uses_a_word_daniel_banned():
    assert _banned(_files('.py', '.js', '.html')) == []


@pytest.mark.parametrize('name, text', [
    ('miss.py', "say('Fusion asks about part names or materials')"), ('miss.py', "say('no view shows this slanted hole')"),
    ('miss.js', "say('2 tilted holes have no callout')"), ('miss.html', '<label>Part name</label>'), ('miss.py', "row('SCALE AS SHOWN')")])
def test_a_banned_word_is_seen(name, text):
    assert _banned([(name, text)])


def test_the_words_agents_read_say_it_too():
    """The short list is read every session: what it says comes back in replies and on drawings."""
    with open(os.path.join(ROOT, 'docs', 'DECISIONS.md'), encoding='utf-8') as f:
        text = f.read()
    listed = re.sub(r'\s+', ' ', text[text.index('<!-- short list'):text.index('<!-- end of the short list')])
    assert [m.group(0) for m in re.finditer(BANNED_WORDS[0][0], listed)] == []


# ---- the repo itself ----

def test_third_angle_is_where_every_drawing_starts():
    """ADR-069."""
    from sheet2d.model import DrawingDocument, projection_of
    from sheet2d.viewsheet import check_projection
    assert projection_of(DrawingDocument()) == 'third' and check_projection(None) == 'third'


def test_line_endings_are_lf_in_git_and_crlf_only_in_windows_scripts():
    """ADR-044."""
    with open(os.path.join(ROOT, '.gitattributes'), encoding='utf-8') as f:
        rules = [line.split() for line in f if line.strip() and not line.startswith('#')]
    assert rules[0] == ['*', 'text=auto', 'eol=lf']
    assert {r[0] for r in rules if 'eol=crlf' in r} == {'*.bat', '*.cmd', '*.ps1', '*.psd1', '*.vbs'}
    out = subprocess.run(['git', 'ls-files', '--eol'], cwd=ROOT, capture_output=True, text=True, encoding='utf-8')
    if out.returncode:
        pytest.skip('not a git checkout')
    wrong = [line for line in out.stdout.splitlines() if line.startswith(('i/crlf', 'i/mixed')) and 'attr/-text' not in line]
    assert wrong == []


@pytest.mark.parametrize('other', ['CLAUDE.md', 'GEMINI.md', '.cursorrules', '.github/copilot-instructions.md'])
def test_agents_md_is_the_only_agent_file(other):
    """ADR-017. `scripts/check_no_claude_md.py` looks for every CLAUDE file in every folder."""
    assert os.path.exists(os.path.join(ROOT, 'AGENTS.md')) and not os.path.exists(os.path.join(ROOT, other))


# ---- the sheet itself (Daniel 2026-11-22; no decision of its own) ----

def test_the_house_sheet_and_its_text(tmp_path):
    """11x17 landscape with 8 x 4 zones; text 3.0 mm, view labels 3.4 mm; DejaVu Sans goes into the PDF."""
    from sheet2d import canvas, formats
    assert (canvas.PW, canvas.PH) == (431.8, 279.4) == formats.SIZES['B'][:2] and formats.SIZES['B'][2] == 'B (11x17)'
    assert canvas.TH == 3.0 and canvas.VIEW_CAPTION_H == 3.4
    from sheet2d.commands import execute
    from sheet2d.sample import build_sample
    out = tmp_path / 'sheet.pdf'
    execute(build_sample(), 'export_pdf', {'path': str(out)})
    assert b'DejaVuSans' in out.read_bytes()


ASSEMBLY_NOTES = r'(?i)\btorque\b|\btighten|thread ?lock|\bloctite\b|break (?:all )?(?:sharp )?edges|\bdeburr'


def test_no_tool_prints_an_assembly_instruction():
    """No torque, threadlocker or edge-break note, in any of the four add-ins. Only the engineer types one."""
    assert ['%s: %s' % (where, piece[:100]) for where, text in _files('.py', '.js', '.html') for piece in _words(where, text)
            if re.search(ASSEMBLY_NOTES, piece)] == []
    for miss in ('TORQUE TO 5 NM', 'APPLY THREADLOCKER', 'BREAK SHARP EDGES 0.5', 'Tighten in a cross pattern'):
        assert re.search(ASSEMBLY_NOTES, miss), miss
