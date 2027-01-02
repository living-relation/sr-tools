# STATE (max 30 lines, overwrite only)
Repo: sr-tools (was sr-drawing-pack)
Branch: main (integration branch feat/claude/drawing-pack, ADR-113)
Last_Verified_SHA: b27d24b8
Updated: 2027-01-02 -- Claude Code: every tag of a hole table stands at its own hole or has a leader to it, on the flat pattern too (400); a bent part shows the flat pattern its model holds (401). Left of docs/TEST-VERSION-CHECKS.md in work Fusion: T32 to T34, T28 (waits for sparkCAD, 393), and M6 and F5 by hand in Daniel's own test

## Current Goal
- Objective: design in Fusion, draw in SR Drawing, save to the vault, submit, approve, working on the live system (ADR-375).
- Everything Daniel asked for is built and on the test server before Daniel's one test; then the test server's state is pushed to production.
- The one to-do list is the finish list: BACKLOG.md "Finish list" (this repo's part), the platform repo's FINISH-LIST.md (all of it). Add no work that is not on it.
- Order: the workflow from Fusion to the vault in the real screens first, drawing standards second. Say "test version", never "release N".
- Spec_Ref: docs/DECISIONS.md (short list and the entries in full; full texts: docs/DECISIONS-ARCHIVE.md, one entry at a time); docs/SPEC.md

## Active Blocker
- Status: NONE
- Detail: saving on the test server works again since 2027-01-01 11:50 PM ET.

## Next Single Step
- [NEXT] Daniel's own test (docs/DANIEL-TEST-STEPS.md) on main f0d54ab9 or newer; what breaks is fixed first.

## Pointers
- Backlog: BACKLOG.md (the finish list on top; the queue below it holds later ideas, not planned work)
- Checks in work Fusion: docs/TEST-VERSION-CHECKS.md
- Branch_States: generated
- Latest_ADR: ADR-401 (a bent part shows the flat pattern its model holds), ADR-400 (a hole table tag stands at its own hole), ADR-399 (whole part in an auxiliary view and no tolerances on an assembly)
- Last_Cleanup: 2026-12-27 @ 27ad01c (STATE, BACKLOG, README, branches; before it 2026-12-26 @ 0074822: AGENTS, rules, SPEC, DECISIONS); workstation-core template_id 7342b5837348
- Kept_Branches: feat/claude/drawing-pack (integration branch, ADR-113).
- Question_Counter: Y8
