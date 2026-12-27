# Test version: what to check in work Fusion

One test version is built up in batches; there is no formal SR Tools release until Daniel has tested it (ADR-375). After a batch,
check only what that batch changed. When everything on the finish list is in, do ONE full run from Fusion to an approved part.
New made-up parts or copies only. Keep an empty design open during a scripted check (BACKLOG, Fusion crashes).
Cross a point off here when it passed; a fault goes to its thread and stays here until fixed.

## The workflow run (done 2026-12-27 on the test server, all 14 steps tried; Daniel 2026-12-26: the workflow comes before drawing standards)
Seen: a part and an assembly with sub-assemblies from Fusion to approved, view only, start change, reject, Rev B, roll back, a copied part, cancel, a second
engineer and a read-only login. No crash. Faults:
- Revision table said "(NO REV LOG)" before the first save, and two holes that became one size kept two "2X" notes: fixed, seen in work Fusion.
- RB: after a roll back a new change opened the newer model under the older drawing: fixed (ADR-303), seen in work Fusion on 2026-12-27, from the vault window and
  from Start change in the strip (3.5 to 5 seconds), with a changed window (kept, its save refused) and with an older window (its save refused).
- The save stop for assemblies with Fusion's "Assembly reference type" on Timeless (ADR-219, 374): seen in work Fusion, both files keep their version when they must.
- Vault's side (platform repo): the "Released after this assembly" notice after a roll back, and Delete offered to an engineer who may not delete: fixed, seen.
- F2: no fault. The screw's Description says 316 stainless, which SR Fastener lacks, so it is a warning by rule (ADR-347).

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

## Batch 5 (in the integration branch since 2026-12-27)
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
- T10 (ADR-364): a V weld with a groove angle and a root gap: the gap prints inside the V, the angle beyond it, and no weld table appears by itself.
- T11 (ADR-379): an assembly with screws and tapped holes: no thread lines in any view, detail or exploded view; `Cosmetic threads` in a view's properties shows them there. A part drawing still has them.
- T12 (ADR-369, 372): New Rev has an ECR box; type 12 and the revision table prints ECR-12 in its first column; blank is fine. Dates print like 12/27/2026, also after approval.
- T13 (ADR-361): with Rev marker on, click a view twice: one triangle, just off its upper right corner; click a parts-list row: one triangle beside or right above the list.
- T14 (ADR-373): a bent part with two different bend radii: each `R INSIDE` on the Dimensions sheet stands inside its bend, not across the metal.
- G1 (ADR-381): on a part's drawing, place a Tolerance on an edge and one under a hole callout, a Datum on an edge, a Surface finish on an edge and with a leader; drag, double-click, Delete; Save, open again: all stand as placed.
- G2 (ADR-382): on a long part, Break a view and drag a break line: the view in line breaks too and the sizes do not change. Crop a view with a circle, drag it, Delete, Undo. Rebuild, Save, open again: all stand as made.
- G3 (ADR-382): on a part with an inside feature, draw a Broken-out section round it and click its depth in another view; type another depth, drag it, Undo. Same on an assembly. Rebuild after a model change: cut again.
- X1 (ADR-380): on an exploded view, Edit lines, then drag a piece of a line, an end, the whole line with Shift; double-click for a bend; Delete.
- K1 to K3 (ADR-371): four bends in a row on a 1/8 in steel part give one Checks line about the K factor and the tolerance block; one bend gives none;
  Save to vault is never stopped by it. (The rows of the block come from how the part is made; the editor has no place to type one.)
- L1 to L9, the full run's drawing faults of 2026-12-27, fixed; look at each once on the same parts:
  - L1 (ADR-358): the exploded view of each made-up assembly has no balloon line across it, also with another sheet scale.
  - L2 (ADR-357): type 1:12.5 for one view, then give the sheet another scale: the view keeps 1:12.5.
  - L3 (ADR-359): the long plate: BOTTOM gives the slot no size, and the counterbored hole beside it still has its 25.
  - L4 (ADR-381): a finish symbol dragged along its edge takes its arrow along; a tolerance frame under a hole callout goes with the callout, also after a break in the view.
  - L5 (ADR-380): Edit lines on a view with a line round a corner: drag one piece, the corner stays closed.
  - L6 (ADR-370): split a parts list: the piece lands on free paper; with the row beside the cut picked the button says Join and puts it together.
  - L7 (ADR-379): turn Cosmetic threads on at 1:2: the status line says how many threads are too small for an arc; the grey tick in TOP says it is set on FRONT.
  - L8 (ADR-295): the bent part's width reads the same on sheet 1, on the flat pattern and in BLANK.
  - L9: the made-up stand: no size on the parts list.
- M6 (ADR-368, by hand, in Daniel's own test): pick a material in the names window with the mouse, then the button. Never by script: that
  crashed Fusion. The rest of ADR-368 passed in work Fusion on 2026-12-26 and 2026-12-27.
- H1 (ADR-213, 214): import a STEP with two parts, answer Yes to the split: the design is an Assembly design afterwards and Save to vault goes without a change by hand.
- H2 (ADR-213): an assembly that holds an older version of a part: Checks warns and names the part; after Get Latest and Rebuild the warning is gone. The save is not stopped by it.

## Owed from earlier (features Daniel asked for)
- Required Fusion settings are put back at a connection, read live (ADR-211).
- The split of inside parts on an import with a turned part and one placed more than once (ADR-214).
- A Data Card change offered and written at the save; "Not now", then a save that replaces the card (ADR-260).
- The names window and the material window are wide enough to read (2026-12-23).
