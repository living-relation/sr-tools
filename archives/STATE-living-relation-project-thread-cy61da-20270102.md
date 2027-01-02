# STATE (max 30 lines, overwrite only)
Repo: sr-tools
Branch: living-relation/project-thread-cy61da
Last_Verified_SHA: c4fdbd9e
Updated: 2027-01-02 -- Claude Code (thread "Copy HB's new view and hole rules")

## Current Goal
- Objective: handbuilt-cad's drawing template 06f84019a8b7 (its PRs 305 to 307) is copied into SR Drawing (finish list line 2), before Daniel's own test.
- Spec_Ref: docs/DECISIONS.md ADR-391, ADR-394 to ADR-396

## Built
- Sizes without names, small radii on the larger view with a center mark, the tolerance line of a press brake punch or die (391).
- Outside diameters on their full circle or in a section along them, end chamfers (394).
- Corrected tolerance rows, an assembly never tighter than its parts, a small radius that follows a scale changed by hand (395).
- The flat pattern from one corner, blind holes and pockets in the face they are cut from, a view of the other face (396).

## Not built
- Waits for handbuilt-cad: explode lines hidden behind a part; "not shown" (363).

## Active Blocker
- Status: NONE
- Detail: none

## Next Single Step
- [NEXT] Copy handbuilt-cad's PR 322 (template 7842b314720b); look points T26, T27 and T29 in work Fusion go through the go-live thread.

## Pointers
- Branch_States: none
- Backlog: BACKLOG.md
- Latest_ADR: ADR-396, ADR-395, ADR-394
