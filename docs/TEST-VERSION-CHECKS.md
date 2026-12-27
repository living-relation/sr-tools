# Test version: what to check in work Fusion

One test version is built up in batches; there is no formal SR Tools release until Daniel has tested it (ADR-375). After a batch,
check only what that batch changed. When everything on the finish list is in, do ONE full run from Fusion to an approved part.
New made-up parts or copies only. Keep an empty design open during a scripted check (BACKLOG, Fusion crashes).
Cross a point off here when it passed; a fault goes to its thread and stays here until fixed.

## The workflow run (done 2026-12-27 on the test server, all 14 steps tried; Daniel 2026-12-26: the workflow comes before drawing standards)
Seen: a part and an assembly with sub-assemblies from Fusion to approved, view only, start change, reject, Rev B, roll back, a copied part, cancel, a second
engineer and a read-only login. No crash. Faults:
- Revision table said "(NO REV LOG)" before the first save, and two holes that became one size kept two "2X" notes: fixed, seen in work Fusion.
- RB: after a roll back a new change opened the newer model under the older drawing: fixed (ADR-303). Seen in work Fusion: Open from vault brings the approved
  model back in about 5 seconds, the old versions stay in the history, an own save in this check-out stays. Left, fixed after that try:
  - RB1: Start change in the strip with the newer model open and unchanged: that window closes and the approved model opens by itself.
  - RB2: the same with an unsaved change: the message says Save As or close, and a save over the file is refused.
  - RB3: a window with an older version: the strip says it cannot be saved, and the refused save has no "check it out" button.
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
- T10 (ADR-364): a V weld with a groove angle and a root gap: the gap prints inside the V, the angle beyond it, and no weld table appears by itself.
- T11 (ADR-379): an assembly with screws and tapped holes: no thread lines in any view, detail or exploded view; `Cosmetic threads` in a view's properties shows them there. A part drawing still has them.
- T12 (ADR-369, 372): New Rev has an ECR box; type 12 and the revision table prints ECR-12 in its first column; blank is fine. Dates print like 12/27/2026, also after approval.
- T13 (ADR-361): with Rev marker on, click a view twice: one triangle, just off its upper right corner; click a parts-list row: one triangle beside or right above the list.
- T14 (ADR-373): a bent part with two different bend radii: each `R INSIDE` on the Dimensions sheet stands inside its bend, not across the metal.
- G1 (ADR-381): on a part's drawing, place a Tolerance on an edge and one under a hole callout, a Datum on an edge, a Surface finish on an edge and with a leader; drag, double-click, Delete; Save, open again: all stand as placed.
- X1 (ADR-380): on an exploded view, Edit lines, then drag a piece of a line, an end, the whole line with Shift; double-click for a bend; Delete.
- K1 to K3 (ADR-371): four bends in a row on a 1/8 in steel part give one Checks line about the K factor and the tolerance block; one bend gives none;
  an own tolerance row wide enough takes the line away. Save to vault is never stopped by it.
- M6 (ADR-368, by hand, in Daniel's own test): pick a material in the names window with the mouse, then the button. Never by script: that
  crashed Fusion. The rest of ADR-368 passed in work Fusion on 2026-12-26 and 2026-12-27.
- M7: Save to vault on a part nobody said how it is made: type the process note in that window; the red line about it goes at once.

## Owed from earlier (features Daniel asked for)
- Required Fusion settings are put back at a connection, read live (ADR-211).
- The split of inside parts on an import with a turned part and one placed more than once (ADR-214).
- A Data Card change offered and written at the save; "Not now", then a save that replaces the card (ADR-260).
- The names window and the material window are wide enough to read (2026-12-23).
