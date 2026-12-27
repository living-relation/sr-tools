# STATE (max 30 lines, overwrite only)
Repo: sr-tools
Branch: living-relation/project-thread-cy61da
Last_Verified_SHA: 6857a9f
Updated: 2026-12-27 -- Claude Code (thread "Copy HB's new view and hole rules")

## Current Goal
- Objective: handbuilt-cad's drawing template 3592af86a76e is copied into SR Drawing, before Daniel's own test.
- Spec_Ref: docs/DECISIONS.md ADR-351, ADR-355, ADR-357, ADR-359, ADR-360, ADR-362, ADR-365, ADR-367, ADR-370, ADR-377, ADR-378, ADR-364, ADR-379

## Built in pull request 466
- Scales (357), a dragged parts list (370), threads, faceted edges, labels, words and the gap above the title block (351), engraved text (355), slots (359), holes (360), scans (362), cut list order (365), MATERIAL box (367), location lines that stop at the first feature with a count (377), new tolerance blocks and the kind of a weldment (378), groove angle and root gap on the weld symbol (364), no thread lines on assembly drawings (379).

## Not built (each waits for handbuilt-cad's merged rule)
- One slot callout for every part, also with no flat pattern (rest of 359); rev triangles (361); "not shown" (363); dates and the rev table with its ECR column (369, 372); radius leaders inside the bend, with the drag in the editor (373); 3D print tolerance rows; callouts off the part with FAR SIDE.
- Rule 27a, a crossed balloon leader made longer or moved to another view: BACKLOG.md.

## Active Blocker
- Status: merge only on the coordinator's word (workflow run, assembly item, upload checks first).

## Next Single Step
- [NEXT] Merge 466 on that word, tell thread "Make shop files from the model" (468 follows), then copy handbuilt-cad's next merged rules.

## Pointers
- Branch_States: none
- Backlog: BACKLOG.md
- Latest_ADR: ADR-379, ADR-378, ADR-377
