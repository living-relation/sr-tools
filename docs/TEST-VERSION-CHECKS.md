# Test version: what to check in work Fusion

One test version is built up in batches; there is no formal SR Tools release until Daniel has tested it (ADR-375). After a batch,
check only what that batch changed. When everything on the finish list is in, do ONE full run from Fusion to an approved part.
New made-up parts or copies only. Keep an empty design open during a scripted check (BACKLOG, Fusion crashes).
Cross a point off here when it passed; a fault goes to its thread and stays here until fixed.

## The workflow run (first, Daniel 2026-12-26: the workflow in the real screens comes before drawing standards)
A made-up part and a small assembly, with an engineer, an approver and a read-only login, a picture of each screen:
design in Fusion, SR Drawing, Save to vault, check in, submit, approve, start change, Rev B, one reject, one roll back, view as read-only.
Result as a table: step, seen or failed, who fixes it. A fault is fixed before anything else joins.

## Batch 4 (in the integration branch since 2026-12-26)
- R2 (ADR-342, vault step 0324): Save As of a vault part, unchanged, with a new part number and description, Save to vault: the vault names
  the part that has this model. Change a hole: it goes in. Unchanged model under change: no new letter.
- V1 (vault step 0325): a new part's first Save to vault goes as before; a second engineer sees it at once, checked out to its author.
- V2: before approval the strip in Fusion and Open from vault show no rev letter; after approval the letter; under change the approved letter.
- X1 (ADR-348): an assembly with two sub-assemblies and a loose part: the exploded page moves each sub-assembly as one block, one balloon per BOM row.
- X2: the sub-assembly's own drawing takes its own parts apart.
- X3: in the 3D explode window a click on a part of a sub-assembly picks the whole sub-assembly.
- X5: change the model, Rebuild, wait for the exploded view: one Undo brings the whole old drawing back, Redo the new one.
- N1 to N4 (ADR-352): REV is blank on the screen, the check print and the vault's PDF until approval; the revision table and the triangles show the letter;
  the Save to vault window says "Rev once approved".
- F1 to F4 (ADR-347): a screw SR Fastener has, brought in from elsewhere, is named in Checks, stops Save to vault and shows in SR BOM's checks; one line only.
  With a material SR Fastener lacks in its Description the stop goes and a warning stays.
- F5 (by hand): a screw placed with SR Fastener's own button gets no line.
- F6 (ADR-169): the names window keeps a number typed in a Description ("Side plate 3" proposes "PLATE, SIDE, 3").
- L1 (ADR-354): hole, slot, diameter, radius, chamfer, note and balloon leaders leave at an angle and end in a level line at the text or balloon.
- L2: a hole's leader starts on the circle and points at its middle.
- L3: a leader dragged level or upright is drawn as it is, Checks names it, Save to vault still goes.
- L4 (ADR-358): a crowded view with crossing balloon leaders still saves; Checks lists the crossing.

## Batch 5 (open pull requests on 2026-12-27)
- S1 to S5 (ADR-357): a typed scale (3:4, 1:12.5) prints exactly as typed for a sheet and for one view; "12", "1:0" and a word are refused;
  a view keeps its typed scale through Rebuild; an assembly longer than 50 m gets a drawing at 1:500 or smaller; balloons stand clear after a new scale.
- P1 to P5 (ADR-370): the parts list can be dragged anywhere, a dashed box shows where it lands, it lines up within about 4 mm of the title block
  and the borders (Alt: stays where let go), grows upward after a Rebuild, and a cut-off piece keeps its height.
- T1 (ADR-355): a plate with a bold text cut in, of its own color: the callout gives words, font, size and depth, a line runs under it with its places,
  Checks names the color. Turn the text 30 degrees, Rebuild: the line turns with it.
- T2 (ADR-360): a U-bracket: both wings `THRU ALL`, one wing `THRU NEAR SIDE ONLY`; a counterbore from below is called out from below with no `FAR SIDE`;
  two blind holes that face each other each have their own callout.
- T3 (ADR-360): a tapped through hole whose bore ends a hair short of the face: Checks says so, the callout gives the depth.
- T4 (ADR-362): only a mesh body, or a mesh made a solid: no drawing, and the reason. A mesh beside a real body: the drawing is made.
- T5 (ADR-359): a slot reads width X distance `CENTER TO CENTER` on a flat pattern; end radius and both centers on a milled part.
- T6 (ADR-365): a weldment's `Cut list reads down` tick turns the list around on that drawing only. T7 (ADR-351): the parts list stands a little above the title block.
- T8 (ADR-377): two holes in line: the location line stops at the first one and reads `2X HOLE 15`; on a flat pattern `2X 10`.
- K1 to K3 (ADR-371): four bends in a row on a 1/8 in steel part give one Checks line about the K factor and the tolerance block; one bend gives none;
  an own tolerance row wide enough takes the line away. Save to vault is never stopped by it.
- M (ADR-368): a part's material counts only once an engineer confirmed it. Passed in work Fusion on 2026-12-26 (the names window, Save to
  vault, a linked part, Save As, two materials in one part, a changed SR Fastener). Left to see, on what was fixed after that run:
  - M1: a part named "PLATE, SIDE, STEEL" set to aluminum: the names window still asks "says steel", though it offers "PLATE, SIDE".
  - M2: in Save to vault a printed part whose material does not fit shows its warning line, with the new Material box above it.
  - M3: Checks on an assembly with an unconfirmed linked part says to open that part's own design and click SR Drawing.
  - M4: the names window says from the start that nobody confirmed the materials shown, also while one is still missing.
  - M5: a single part: the note on the Save to vault page names the window's own Material box, and that save confirms it.
  - M6 (by hand): pick a material in the names window with the mouse, then the button. Never by script: that crashed Fusion.

## Owed from earlier (features Daniel asked for)
- Required Fusion settings are put back at a connection, read live (ADR-211).
- The split of inside parts on an import with a turned part and one placed more than once (ADR-214).
- A Data Card change offered and written at the save; "Not now", then a save that replaces the card (ADR-260).
- The names window and the material window are wide enough to read (2026-12-23).
