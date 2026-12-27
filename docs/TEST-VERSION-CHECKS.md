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

## The full run (done 2026-12-27 on the test server, batches 4 and 5 in)
All 14 steps of `docs/DANIEL-TEST-STEPS.md` pass, no crash. Done by script: picking the material and placing the screws, so M6 and F5 are still for a hand.
Crossed off: R2 (ADR-342), F6 (ADR-169), L2 (ADR-354), T12 (ADR-369, 372), H3 (ADR-298), the Data Card offer both ways (ADR-260), L1 to L9, H1, H2.
- Fault: a part not saved in Fusion before its approval stopped its assembly: fixed (H4 below).
- The hole note's line through the plate's corner: fixed (T15 below). On the exploded page a dotted line runs over its own part's face: handbuilt-cad draws it so too, so it changes there first.

## Batch 4 (in the integration branch since 2026-12-26; what the workflow run passed is crossed off)
- X1 (rest, ADR-348): one balloon per BOM row on the exploded page of an assembly with two sub-assemblies and a loose part.
- X2: the sub-assembly's own drawing takes its own parts apart.
- X3: in the 3D explode window a click on a part of a sub-assembly picks the whole sub-assembly.
- F5 (by hand): a screw placed with SR Fastener's own button gets no line.
- L3: a leader dragged level or upright is drawn as it is, Checks names it, Save to vault still goes.
- L4 (ADR-358): a crowded view with crossing balloon leaders still saves; Checks lists the crossing, also two lines that only touch, of balloons or callouts. On a new crowded assembly, items whose line would cross are called out in another view, each item once.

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
- T5 (ADR-359): a slot reads `2X R3` with a place for each radius center, on a flat pattern and on a milled part; one with a floor `2X R5 ↧ 6`.
- T16 (ADR-359): Sheet tab, `Slots`: pick each of the four ways; the Dimensions sheet and the flat pattern both follow, Undo takes it back; `Slot crosses` shows for the last three.
- T15 (ADR-384): no hole, slot or radius words on the part, flat pattern too; a plain plate with two holes at 2:1: the hole note's leader stays clear of the plate's corners.
- T17 (ADR-385): a 3D printed part: `MJF` prints `.XXX ±.030`; Sheet tab, `Build direction`, pick the axis that points up in Fusion: columns `XY` and `Z` and one arrow beside a view, pointing the way the
  part stands in Fusion; drag it, move its view, Undo. A milled part has no such list.
- T6 (ADR-365): a weldment's `Cut list reads down` tick turns the list around on that drawing only. T7 (ADR-351): the parts list stands a little above the title block.
- T8 (ADR-377): two holes in line: the location line stops at the first one and reads `2X HOLE 15`; on a flat pattern `2X 10`.
- T9 (ADR-378): mark an assembly as welded: the editor asks which kind, the tolerance block is empty until it is said; `WELDED SHEET METAL` prints `.XXX ±.030`, `LARGE WELDMENT` `±.063`.
  A milled part prints `.XXX ±.005`, a laser cut plate 1/4 in thick `±.010`.
- T10 (ADR-364): a V weld with a groove angle and a root gap: the gap prints inside the V, the angle beyond it, and no weld table appears by itself.
- T11 (ADR-379): an assembly with screws and tapped holes: no thread lines in any view, detail or exploded view; `Cosmetic threads` in a view's properties shows them there. A part drawing still has them.
- T13 (ADR-361): with Rev marker on, click a view twice: one triangle, just off its upper right corner; click a parts-list row: one triangle beside or right above the list.
- T14 (ADR-373): a bent part with two different bend radii: each `R INSIDE` on the Dimensions sheet stands inside its bend, not across the metal.
- G1 (ADR-381): on a part's drawing, place a Tolerance on an edge and one under a hole callout, a Datum on an edge, a Surface finish on an edge and with a leader; drag, double-click, Delete; Save, open again: all stand as placed.
- G2 (ADR-382): on a long part, Break a view and drag a break line: the view in line breaks too and the sizes do not change. Crop a view with a circle, drag it, Delete, Undo. Rebuild, Save, open again: all stand as made.
- G3 (ADR-382): on a part with an inside feature, draw a Broken-out section round it and click its depth in another view; type another depth, drag it, Undo. Same on an assembly. Rebuild after a model change: cut again.
- X1 (ADR-380): on an exploded view, Edit lines, then drag a piece of a line, an end, the whole line with Shift; double-click for a bend; Delete.
- K1 to K3 (ADR-371): four bends in a row on a 1/8 in steel part give one Checks line about the K factor and the tolerance block; one bend gives none;
  Save to vault is never stopped by it. (The rows of the block come from how the part is made; the editor has no place to type one.)
- C1 (ADR-383): an assembly with a circuit board (its name, number or Description says PCB or circuit board): a plain board with screw holes, connectors and tallest parts in every view, also
  exploded; its balloon stays. Click its row: `Board parts`, type a name, `all`, blank, Undo. The board's own drawing shows every part.
- M6 (ADR-368, by hand, in Daniel's own test): pick a material in the names window with the mouse, then the button. Never by script: that
  crashed Fusion. The rest of ADR-368 passed in work Fusion on 2026-12-26 and 2026-12-27.
- H4 (ADR-298): a new part, never saved by hand after SR Drawing named it: Save to vault saves it in Fusion too (no star at its tab, one new version). Approve it, put it in an assembly: nothing says its
  material is not confirmed. Then Open from vault: the vault's version is Fusion's newest one.

## Owed from earlier (features Daniel asked for)
- Required Fusion settings are put back at a connection, read live (ADR-211).
- The split of inside parts on an import with a turned part and one placed more than once (ADR-214).
- The names window and the material window are wide enough to read (2026-12-23).
