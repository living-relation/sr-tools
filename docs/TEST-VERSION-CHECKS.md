# Test version: what to check in work Fusion

One test version is built up in batches; there is no formal SR Tools release until Daniel has tested it (ADR-375). After a batch,
check only what that batch changed. When everything on the finish list is in, do ONE full run from Fusion to an approved part.
New made-up parts or copies only. Keep an empty design open during a scripted check (BACKLOG, Fusion crashes).
Cross a point off here when it passed; a fault goes to its thread and stays here until fixed.

## The workflow run (done 2026-12-27 on the test server, all 14 steps tried; Daniel 2026-12-26: the workflow comes before drawing standards)
Seen: a part and an assembly with sub-assemblies from Fusion to approved, view only, start change, reject, Rev B, roll back, a copied part, cancel, a second
engineer and a read-only login. No crash. Faults:
- Revision table said "(NO REV LOG)" before the first save: fixed, seen in tests only.
- Two holes that became one size kept two "2X" notes after Rebuild: fixed, seen in tests only.
- RB: after a roll back a new change opened the newer model under the older drawing: fixed (ADR-303), NOT tried in Fusion yet. Try it with Open from vault and
  with Start change in the strip: the model that opens is the approved one, the old versions stay in Fusion's history, work saved in this check-out stays.
- Vault's side (platform repo): the "Released after this assembly" notice after a roll back, and Delete offered to an engineer who may not delete.
- F2: a screw from elsewhere gave a warning in one test assembly where a stop was expected. Read its Description first: a material SR Fastener lacks makes it a warning.

## Batch 4 (in the integration branch since 2026-12-26; what the workflow run passed is crossed off)
- R2 (rest, ADR-342): an unchanged model under change gets no new letter.
- X1 (rest, ADR-348): one balloon per BOM row on the exploded page of an assembly with two sub-assemblies and a loose part.
- X2: the sub-assembly's own drawing takes its own parts apart.
- X3: in the 3D explode window a click on a part of a sub-assembly picks the whole sub-assembly.
- F5 (by hand): a screw placed with SR Fastener's own button gets no line.
- F6 (ADR-169): the names window keeps a number typed in a Description ("Side plate 3" proposes "PLATE, SIDE, 3").
- L2 (ADR-354): a hole's leader starts on the circle and points at its middle.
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
- T9 (ADR-378): mark an assembly as welded: the editor asks which kind, the tolerance block is empty until it is said; `WELDED SHEET METAL` prints `.XXX ±.030`, `LARGE WELDMENT` `±.063`.
  A milled part prints `.XXX ±.005`, a laser cut plate 1/4 in thick `±.010`.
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
