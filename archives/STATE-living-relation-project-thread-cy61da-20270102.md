# STATE (max 30 lines, overwrite only)
Repo: sr-tools
Branch: living-relation/project-thread-cy61da
Last_Verified_SHA: 1619841b
Updated: 2027-01-02 -- Claude Code (thread "Copy HB's new view and hole rules")

## Current Goal
- Objective: handbuilt-cad's drawing template d2956cdf2cb8 (its PRs 305 to 307, 321, 322, 326 and 327) is copied into SR Drawing (finish list line 2), before Daniel's own test.
- Spec_Ref: docs/DECISIONS.md ADR-391, ADR-394 to ADR-398

## Built
- Sizes without names, small radii on the larger view with a center mark, the tolerance line of a press brake punch or die (391).
- Outside diameters on their full circle or in a section along them, end chamfers (394).
- Corrected tolerance rows, an assembly never tighter than its parts, a small radius that follows a scale changed by hand (395).
- The flat pattern from one corner, blind holes and pockets in the face they are cut from, a view of the other face (396).
- Sheet metal judges nothing, no K, text on the flat pattern, the weld table on the cut list, leaders off holes and parts (397).
- Text in an angled face, round-bottom grooves, what a typed note gives (398).

## Not built
- Waits for handbuilt-cad: explode lines hidden behind a part; "not shown" (363).

## Active Blocker
- Status: NONE
- Detail: none

## Next Single Step
- [NEXT] Copy the next change of handbuilt-cad's drawing template when it merges; look point T31 in work Fusion goes through the go-live thread.

## Pointers
- Branch_States: none
- Backlog: BACKLOG.md
- Latest_ADR: ADR-398, ADR-397, ADR-396
