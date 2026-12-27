# STATE (max 30 lines, overwrite only)
Repo: sr-tools
Branch: living-relation/project-thread-cy61da
Last_Verified_SHA: fe45b68
Updated: 2026-12-26 -- Claude Code (thread "Copy HB's new view and hole rules"); PAUSED 11:43 PM ET by the coordinator

## Current Goal
- Objective: copy handbuilt-cad's new drawing rules into SR Drawing. On hold until Daniel says whether new drawing rules come before or after go-live.
- Spec_Ref: docs/DECISIONS.md ADR-357, ADR-370; handbuilt-cad drawing/TEMPLATE-LOG.md (our copy matches e921ecd1da68, HB is at d3a3a6fcc2f9)

## Built
- In the integration branch: bent leaders (ADR-354) and crossed leaders never stop a save (ADR-358), PR 462.
- In this pull request (466), open, not merged: typed scales and scales past 1:200 (ADR-357); a dragged parts list lines up, shows its ghost and grows (ADR-370).
- Not on GitHub, in project file scratch/rel/copy-thread/unpushed-359-355.bundle: branch local/slots (ADR-359, flat pattern only, not for merge) and local/hb-copy-wip (engraved text, ADR-355, started).

## Not built (each waits for handbuilt-cad's merged rule and the coordinator's go)
- Slots on every part (359), engraved text (355), decimals (356), holes and counts (360), rev triangles (361), mesh flag (362), "not shown" (363).
- Weld symbol (364), cut list order (365), MATERIAL box (367), rev table dates (369), the 3 mm room above the title block (102a), the template stamp (351).
- A balloon leader across another part: a proposal with handbuilt-cad; nothing built. Made-up cases for 360 to 363: project file scratch/rel/hb-copy-cases-360-363.md.

## Active Blocker
- Status: ON HOLD by the coordinator's word; do not merge 466 when release 4 is out, wait for the coordinator.

## Next Single Step
- [NEXT] On the coordinator's go: merge the base into this branch, get it green, merge 466, tell thread "Make shop files from the model" (its 468 follows); look points S1-S5, P1-P5 in project file scratch/rel/look22-points.md.

## Pointers
- Branch_States: none
- Backlog: BACKLOG.md
- Latest_ADR: ADR-370, ADR-357
