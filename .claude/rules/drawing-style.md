---
paths: ["SRDrawing/**", "tests/**", "dev/**", "research/**", "docs/RESEARCH.md"]
description: Every rule for how a drawing looks and is made (sheet, views, lines, sizes, holes, BOM, balloons). Read before changing SRDrawing or making a drawing.
---
# Drawing rules (one line each)

A line is the rule; its number is the decision with the details and the test that holds it. **Before you change what a line covers, read that
decision** (`docs/DECISIONS-ARCHIVE.md`, search `## ADR-<number>:`). Where they differ the decision wins, the newest first. The template and
its rules come from handbuilt-cad `drawing/DRAWING-RULES.md`; where the two differ on purpose: `docs/engine/hb-drawing-template.json`.
`tools/rules/rules_check.py` keeps this file short: one line per rule, 200 characters at most, held by a test or in the last section.

## The model drives the drawing
- The drawing shows what is in the model. Never assume a size, a tolerance, a hole's use or a process: the engineer types it, or it isn't drawn (ADR-301, `tests/test_model_rule.py`).
- Nothing that comes from the model can be typed over on the drawing; a new way found goes on `docs/engine/one-rev-test-list.md` with its test (ADR-319).
- A part has a part number and a description; "name" is only for a file name (ADR-296, `tests/test_standing_rules.py`).
- A process is only suggested and prints nothing until the engineer picks it or the description says it; every step of it is saved on its own (ADR-166, ADR-301, ADR-314).
- A part drawing never says what goes into a hole or what a cut-out is for (ADR-308, ADR-315).

## Sheet and title block
- Size B (11x17), landscape, double border, 8 x 4 zones; DejaVu Sans embedded; text 3.0 mm, view labels 3.5 mm bold (`tests/test_standing_rules.py`).
- Title block: company row with no PROJECT box, DESCRIPTION, PART / DWG NO., REV, MATERIAL, SCALE, UNITS, SIZE, SHEET, DATE, DRAWN, APPROVED BY, SOURCE (ADR-097, ADR-143, ADR-149).
- REV, APPROVED BY and DATE stay blank until the vault stamps them at approval, on screen and check print too; no drawn date prints; every other field is filled (ADR-121, ADR-306, ADR-352).
- DRAWN and BY are a person's initials, never an agent's or a tool's (ADR-082, ADR-289).
- MATERIAL prints the model's own; a typed one goes into the model first; with none the box stays blank (ADR-367).
- MATERIAL says `SEE BOM` only when the drawing has a BOM; a long one breaks onto two lines before it shrinks (ADR-121, ADR-222).
- The SCALE box of every sheet prints that sheet's ratio, never words; a view at another scale prints its own (ADR-332).
- A scale the engineer typed or picked prints as given and is never swapped; standard scales go on past 1:200 in 1-2-5 steps (ADR-357).
- Text stays inside its box, 0.5 mm clear, and shrinks only when it is too long (ADR-241, ADR-258).
- Sheet 2 and on carry one thin strip, with no rev table and no tolerance block (ADR-155). The Spark logo is locked on Spark's own drawings (ADR-204).
- Tolerance block: one simple block, rows by the way the part is made, all locked; it names no standard and has no rows by feature (ADR-218, ADR-222, ADR-333).
- Nothing is drawn over a table, the title block, the tolerance block, the rev log or the border (ADR-289, ADR-336).
- Notes are numbered and upper case, and belong to one sheet; a note the engineer typed prints word for word (ADR-180, ADR-233).
- No torque, threadlocker or edge-break note, and no other assembly instruction (`tests/test_standing_rules.py`; edge breaks: DRAWING-RULES 19).

## Revs
- Rev-log rows come only from New Rev, dates dd/mm/yy, newest 6 shown, Rev A = `Initial`; never filled from the vault's history (ADR-098, ADR-148, ADR-179).
- A clerical rev (C.01) is for layout and spelling only: no row, no triangles. Anything else takes a letter, and sparkCAD says which (ADR-153, ADR-318, ADR-319).
- Every rev after A has at least one triangle, old ones stay, and none touches a line or text; a missing one stops Save to vault (ADR-148).
- New rev is refused while nothing that takes a letter changed; a started rev can be removed until it is approved (ADR-191).
- Each annotation has its own shape: balloon a circle, rev a triangle, note flag a flag pentagon (ADR-154).

## Views and lines
- Our own engine only: exact lines from the STEP; a mesh is only the depth picture, never drawn (ADR-083, ADR-096). No path to Fusion's drawing engine (ADR-072).
- A scan or a mesh gets no part drawing: the message says to rebuild it as a real model first; beside other parts it keeps its outline (ADR-362).
- Five modes per view, as in SOLIDWORKS: hidden lines removed (default), hidden lines visible, wireframe, shaded with edges, shaded (ADR-074, ADR-164).
- Hidden lines never turn on by themselves. A hidden feature gets a section, never hidden lines (ADR-074, ADR-117).
- Tangent edges are always drawn, thin and dashed, in every mode but shaded; there is no setting (ADR-164).
- Two qualities: draft (Quick Look) for previews, high (Exact Lines) for released files (ADR-052, ADR-077).
- Third angle by default; first angle is a choice per drawing, and the title block says so (ADR-069).
- The sheet scale is the largest standard scale that fits with room for sizes (ADR-035). Every option a view offers stays editable on it (ADR-084).
- Default views get no label. A detail is `DETAIL B  SCALE 3:1`, a section `SECTION A-A` with its scale when it differs (ADR-026).
- Details and sections are linked to their parent and draw blank when it is out of date, never old lines (ADR-114). Sections are cut from the model, each part hatched its own way; small parts stay whole (ADR-117, ADR-140).
- The first drawing adds a detail or section only where a fit is hidden; later ones are suggested and the engineer adds them (ADR-117, ADR-248).
- No stray lines: one line per edge, ends that meet, loops that close, and no line moved more than 4 px (ADR-119, ADR-122, ADR-125).
- Round edges print round, within 0.005 mm of the true curve (ADR-095). Centre marks: a small cross on every hole and on arcs of 150 deg or more (ADR-167).
- Small parts draw as an outline by size, never by name (ADR-114). Threads draw as the ISO 6410 symbol, never their teeth (ADR-114, ADR-235).
- A speed-up never changes a line: prove it line by line on the four test models (ADR-124, ADR-175).
- A change that makes views come out with other sizes or lines raises `VIEW_RULES` in the same PR, so older drawings ask for Rebuild (ADR-264, ADR-298).
- A saved drawing keeps its words and its look when SR Tools is updated; what is placed at draw time needs a mark in the file (ADR-330).

## Sizes
- Parts get full sizes, assemblies only overall reference sizes in parentheses (ADR-006). Each size once, in one method (ADR-160, ADR-221).
- Size a feature only where it is parallel to the screen: never on a 3D view or a detail of one, by hand either (ADR-302).
- A size prints as modeled, with the decimals typed in Fusion and no zero added; an engineer can add zeros, never take a digit away (ADR-295, ADR-326, ADR-331).
- SR Drawing adds no tolerance of its own; one prints beside a size only where the engineer typed it (ADR-027, ADR-146).
- Dimension style: value level in the broken line, 1 mm gaps, extension lines 1 mm off the edge and 1 mm past the arrow (ADR-218).
- An overall size takes the side where it crosses the fewest lines and nothing covers it (ADR-218, ADR-323).
- Dimensions sheet: ordinates from the lower left 0,0, one callout per hole size, a hole table for 6 or more of a size (ADR-160, ADR-229).
- A location line stops at the first feature it places, and its number counts the ones that share the place, count first (`2X HOLE 60`, ADR-377).
- Every location line runs to its feature and stops at other words (ADR-324). Callouts stand beside the views, not on the part (ADR-263).
- Checks lists drafting mistakes (text on the part, a size twice, a far-side size); it only tells (ADR-263, ADR-267).
- Letters cut in a part get no sizes (ADR-341); a text is one note: its words, font, size, depth, a color other than the part's, and the line under it is placed (ADR-355).

## Holes, sheet metal, welds
- There are no slanted holes. A hole in an angled face is sized in a view square to that face, `VIEW A` (ADR-305, ADR-328, ADR-340).
- One leader per hole, in a view that looks into its open end or at its step; a count covers only what that view shows; no such view: a section, else a line in Checks (ADR-309, ADR-360).
- `BOTH SIDES` and `FAR SIDE` are for the steps of one through hole; a countersink prints its diameter and angle, whatever the angle (ADR-360).
- `THRU` means all the way through; with more walls in line it says which: `THRU ALL`, `THRU NEAR SIDE ONLY`, `THRU 2 WALLS` (ADR-360).
- A slot is sized by its width or end radius and the distance between its two radius centers, never by its overall length (ADR-359).
- Callouts in ISO syntax. `THRU` only when it goes through; never invent a depth. A thread comes from Fusion's own feature, never from the bore's size; no tap drill prints (ADR-172, ADR-288, ADR-295).
- A bent part's holes and cutouts are sized on the FLAT PATTERN sheet only; the formed views give every size bending makes (ADR-304, ADR-308, ADR-320).
- A bend radius prints once, in the note, or in the bend table when bends differ (ADR-327, ADR-329).
- Sheet metal and weld lines say only what the model or the engineer says; what nobody gave prints NOT READ or ASSUMED (ADR-313).
- Flat bar: thickness x width and metal, then `FLAT BAR`; no gauge (ADR-239).
- Weldment: a cut list read from the model, bottom to top, which the engineer can turn around on one drawing; ISO 2553 system B symbols, weld notes and key (ADR-161, ADR-279, ADR-365).

## BOM and balloons
- The BOM always reads bottom to top, on every sheet: header at the bottom, item 1 just above it, later items upward (ADR-353).
- The drawing carries its own BOM on top of the title block; it continues on added sheets, every row once (ADR-089, ADR-221).
- A dragged BOM goes anywhere, lines up within 4 mm of the border or the title block, and grows upward with new rows (ADR-370).
- Columns: ITEM, QTY, PART NUMBER, DESCRIPTION, MFR P/N, MATERIAL / FINISH; every cell but MFR P/N is locked to the part files (ADR-088, ADR-134).
- Every row has a Spark or a maker's part number; one with neither stops Save to vault (ADR-226, ADR-227).
- One place decides what a BOM row is; a sub-assembly that is its own file is one row and one balloon (ADR-317).
- Balloon number = BOM item of the part its leader is on; one automatic balloon per item, only on parts that show (ADR-089, ADR-121, ADR-227).
- Every leader ends in the one filled arrowhead, on a line of its own part, stays attached to it, and crosses no other leader (ADR-100, ADR-121, ADR-239).
- Every leader leaves its feature at an angle and ends in a level line at the side of its text, balloon or flag; points from `sheet2d/leads.py` (ADR-354).
- A leader over a balloon, a text or another leader is told in Checks and never stops a save (ADR-358).
- An exploded view has no caption and no turned parts; its balloons go along with their parts (ADR-147, ADR-222, ADR-343).
- A STEP's type names (COMPOUND, SOLID) never name a row; each column is at least as wide as its bold header (ADR-121, ADR-155).
- File names are `<part number> <description>`, no rev, version, copy word or date; SR Drawing proposes, the engineer approves (ADR-090, ADR-169).
- Stainless is the default for screws, nuts and washers; Checks lists another finish (ADR-263).

## No test can hold these: look yourself
- Look a practice up online first (Machinery's Handbook, Fusion, SOLIDWORKS, Inventor help) and link it in the PR; name a standard only for text you read (ADR-302).
- A new drawing item offers the options SOLIDWORKS offers for it; cite its help page (ADR-084).
- Test every drawing change on a part, the FH-200 fuel hanger and the AOI enclosure, look at every picture at print scale, and log it in `docs/RENDER-LOG.md` (ADR-080).
- A detail view only when it carries a size, a callout or a fit; a sheet only when it carries content.
- More than 2 minutes from the STEP to the views of any model is a fail; AOI: Exact cached 60 s or less (ADR-051).
- Every BOM row, a sub-assembly too, is one item, one balloon and one piece in an exploded view; a view that takes a row apart stops Save to vault (ADR-034, ADR-348).
- Every made part gets its own drawing; bought parts get none (ADR-086). "Parts list" means BOM.
