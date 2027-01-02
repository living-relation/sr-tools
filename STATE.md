# STATE (max 30 lines, overwrite only)
Repo: sr-tools (was sr-drawing-pack)
Branch: main (integration branch feat/claude/drawing-pack, ADR-113)
Last_Verified_SHA: a8b5c1cf
Updated: 2027-01-02 -- Claude Code: all points of docs/TEST-VERSION-CHECKS.md were tried in work Fusion; last fixes: the split with long file names (214), a wider names window (169), hatch beside a whole screw (382), all three to look at once more; T28 waits for sparkCAD's side (393); M6 and F5 are by hand in Daniel's test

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
- [NEXT] Daniel's own test (docs/DANIEL-TEST-STEPS.md) on main a8b5c1cf or newer; what breaks is fixed first.

## Pointers
- Backlog: BACKLOG.md (the finish list on top; the queue below it holds later ideas, not planned work)
- Checks in work Fusion: docs/TEST-VERSION-CHECKS.md
- Branch_States: generated
- Latest_ADR: ADR-398 (round-bottom grooves, text in an angled face), ADR-397 (the drawing shows the model and judges nothing), ADR-393 (the vault owns values and templates)
- Last_Cleanup: 2026-12-27 @ 27ad01c (STATE, BACKLOG, README, branches; before it 2026-12-26 @ 0074822: AGENTS, rules, SPEC, DECISIONS); workstation-core template_id 7342b5837348
- Kept_Branches: feat/claude/drawing-pack (integration branch, ADR-113).
- Question_Counter: Y8
