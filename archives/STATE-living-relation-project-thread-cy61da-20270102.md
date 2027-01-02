# STATE (max 30 lines, overwrite only)
Repo: sr-tools
Branch: living-relation/project-thread-cy61da
Last_Verified_SHA: f4d9abbf
Updated: 2027-01-02 -- Claude Code (thread "Copy HB's new view and hole rules")

## Current Goal
- Objective: handbuilt-cad's drawing template 9cd367455f1a (its PR 306) is copied into SR Drawing (finish list line 2), before Daniel's own test.
- Spec_Ref: docs/DECISIONS.md ADR-391

## Built
- Sizes without names, small radii on the larger view with a center mark, the tolerance line of a press brake punch or die (391).

## Not built
- Rules 49a and 50b (round posts, necks, end chamfers): the next pull request on this branch.
- On hold: two values of handbuilt-cad PR 304 (sawn bar row; assembly never tighter than its parts) until it merges the correction.
- Waits for handbuilt-cad: explode lines hidden behind a part; "not shown" (363).

## Active Blocker
- Status: NONE

## Next Single Step
- [NEXT] Copy rules 49a and 50b from handbuilt-cad's drawing/posts.py, then stamp docs/engine/hb-drawing-template.json to 9cd367455f1a.

## Pointers
- Branch_States: none
- Backlog: BACKLOG.md
- Latest_ADR: ADR-391, ADR-390, ADR-389
