# STATE (max 30 lines, overwrite only)
Repo: sr-tools
Branch: living-relation/project-thread-cy61da
Last_Verified_SHA: 6e95b9b5
Updated: 2027-01-02 -- Claude Code (thread "Copy HB's new view and hole rules")

## Current Goal
- Objective: handbuilt-cad's drawing template d6c249dc6ee7 (its PRs 305 to 307, 321, 322, 326, 327 and 329 to 332) is copied into SR Drawing (finish list line 2), before Daniel's own test.
- Spec_Ref: docs/DECISIONS.md ADR-391, ADR-394 to ADR-401

## Built
- Sizes without names, small radii on the larger view with a center mark, the tolerance line of a press brake punch or die (391).
- Outside diameters on their full circle or in a section along them, end chamfers (394).
- Corrected tolerance rows, an assembly never tighter than its parts, a small radius that follows a scale changed by hand (395).
- The flat pattern from one corner, blind holes and pockets in the face they are cut from, a view of the other face (396).
- Sheet metal judges nothing, no K, text on the flat pattern, the weld table on the cut list, leaders off holes and parts (397).
- Text in an angled face, round-bottom grooves, what a typed note gives (398).
- The whole part in an auxiliary view, no tolerances on an assembly, two-letter triangles, no check of what the model owns (399).
- Every tag of a hole table at its own hole, or led to it (400).
- The flat pattern the Fusion model holds is the one drawn; Checks asks for a missing one (401).

## Not built
- Waits for handbuilt-cad: explode lines hidden behind a part; "not shown" (363).

## Active Blocker
- Status: NONE
- Detail: none

## Next Single Step
- [NEXT] Copy the next change of handbuilt-cad's drawing template when it merges; look points T34 and T35 in work Fusion goes through the go-live thread.

## Pointers
- Branch_States: none
- Backlog: BACKLOG.md
- Latest_ADR: ADR-401, ADR-400, ADR-399
