# STATE (max 30 lines, overwrite only)
Repo: sr-tools
Branch: living-relation/project-thread-cy61da
Last_Verified_SHA: ea4baecd
Updated: 2027-01-02 -- Claude Code (thread "Copy HB's new view and hole rules")

## Current Goal
- Objective: handbuilt-cad's drawing template 9cd367455f1a (its PR 306) is copied into SR Drawing (finish list line 2), before Daniel's own test.
- Spec_Ref: docs/DECISIONS.md ADR-391, ADR-394

## Built
- Sizes without names, small radii on the larger view with a center mark, the tolerance line of a press brake punch or die (391).
- Outside diameters on their full circle or in a section along them, end chamfers (394).

## Not built
- handbuilt-cad PR 307 (corrected tolerance rows): the next pull request on this branch.
- Waits for handbuilt-cad: explode lines hidden behind a part; "not shown" (363).

## Active Blocker
- Status: NONE

## Next Single Step
- [NEXT] Copy handbuilt-cad PR 307's tolerance rows and its rule 58e, then stamp docs/engine/hb-drawing-template.json to 5462eef36b23.

## Pointers
- Branch_States: none
- Backlog: BACKLOG.md
- Latest_ADR: ADR-394, ADR-391, ADR-390
