# STATE (max 30 lines, overwrite only)
Repo: sr-tools
Branch: living-relation/project-thread-cy61da
Last_Verified_SHA: 8662bc0c
Updated: 2026-12-28 -- Claude Code (thread "Copy HB's new view and hole rules")

## Current Goal
- Objective: handbuilt-cad's drawing template f0bafe5b2f70 is copied into SR Drawing (finish list line 2), before Daniel's own test.
- Spec_Ref: docs/DECISIONS.md ADR-351, ADR-355, ADR-357, ADR-359, ADR-360, ADR-362, ADR-365, ADR-367, ADR-370, ADR-377, ADR-378, ADR-364, ADR-379, ADR-361, ADR-369, ADR-372, ADR-373, ADR-384, ADR-385

## Built in pull request 466 and the two after it
- Scales (357), a dragged parts list (370), threads, faceted edges, labels, words and the gap above the title block (351), engraved text (355), slots (359), holes (360), scans (362), cut list order (365), MATERIAL box (367), location lines that stop at the first feature with a count (377), new tolerance blocks and the kind of a weldment (378), groove angle and root gap on the weld symbol (364), no thread lines on assembly drawings (379), one triangle for a view or list (361), dates and the ECR column (369, 372), bend radii from inside the bend (373), explode lines moved, stretched and bent by hand (380), tolerance frames, datum and surface finish symbols (381), cropped, broken and broken-out views (382), plain circuit boards on assemblies (383), leaders that touch count as crossed (358).
- Then the drawing faults of the full run in work Fusion (points L1 to L9 in docs/TEST-VERSION-CHECKS.md): notes added to ADR-295, 357, 358, 359, 370, 379, 380, 381.
- Then one slot callout for every part with the depth of a slot with a floor (rest of 359), the engineer's choice of another way (Sheet tab), and callout words off the part, no leader through a corner (384).
- Then 3D print tolerance blocks per print method, XY and Z, with the engineer's build direction (385).
- Then a circuit board as one item: one number, one file, one row (386, Daniel's answer of 2026-12-28).
- Then handbuilt-cad's rules of 2026-12-28: counts per view, hidden holes with their place, FAR SIDE from the face shown (387).
- Then the fault found in T18: a very small part lost its left and lower sides in every view.

## Not built
- Waits for handbuilt-cad: explode lines hidden behind a part (sent there); "not shown" (363).

## Active Blocker
- Status: NONE. The go-live thread says when merging into the integration branch is open.

## Next Single Step
- [NEXT] When handbuilt-cad merges its next drawing rule: copy it (compare its drawing/TEMPLATE-LOG.md with docs/engine/hb-drawing-template.json).

## Pointers
- Branch_States: none
- Backlog: BACKLOG.md
- Latest_ADR: ADR-387, ADR-386, ADR-385
