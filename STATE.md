# STATE (max 30 lines, overwrite only)
Repo: sr-tools (was sr-drawing-pack)
Branch: main (integration branch feat/claude/drawing-pack, ADR-113)
Last_Verified_SHA: 6857a9f
Updated: 2026-12-27 -- Claude Code: handbuilt-cad's drawing rules are copied (ADR-351, 355, 357, 359 to 362, 364, 365, 367, 369, 370, 372, 373, 377 to 379); explode lines can be moved and bent by hand (ADR-380). Session-start scan: 2026-12-26 11:58 PM ET (coordinator). Question IDs: no whole letter is free, the coordinator hands them out

## Current Goal
- Objective: design in Fusion, draw in SR Drawing, save to the vault, submit, approve, working on the live system (ADR-375).
- Everything Daniel asked for is built and on the test server before Daniel's one test; then the test server's state is pushed to production.
- The one to-do list is the finish list: BACKLOG.md "Finish list" (this repo's part), the platform repo's FINISH-LIST.md (all of it). Add no work that is not on it.
- Order: the workflow from Fusion to the vault in the real screens first, drawing standards second. Say "test version", never "release N".
- Spec_Ref: docs/DECISIONS.md (short list and the entries in full; full texts: docs/DECISIONS-ARCHIVE.md, one entry at a time); docs/SPEC.md

## Active Blocker
- Status: NONE
- Detail: none

## Next Single Step
- [NEXT] Finish list line 1: the workflow run is done (2026-12-27); try RB1 to RB3 (the roll-back fix from the strip) in work Fusion, then join the other finished updates and send one pull request to main. In: the bend line in Checks (371).

## Pointers
- Backlog: BACKLOG.md (the finish list on top; the queue below it holds later ideas, not planned work)
- Checks in work Fusion: docs/TEST-VERSION-CHECKS.md
- Branch_States: generated
- Latest_ADR: ADR-380 (explode lines by hand), ADR-379 (no thread lines on assembly drawings), ADR-375 (one test version and the finish list)
- Last_Cleanup: 2026-12-27 @ 27ad01c (STATE, BACKLOG, README, branches; before it 2026-12-26 @ 0074822: AGENTS, rules, SPEC, DECISIONS); workstation-core template_id 7342b5837348
- Kept_Branches: feat/claude/drawing-pack (integration branch, ADR-113).
- Question_Counter: Y8
