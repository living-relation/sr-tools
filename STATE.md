# STATE (max 30 lines, overwrite only)
Repo: sr-tools (was sr-drawing-pack)
Branch: main (integration branch feat/claude/drawing-pack, ADR-113)
Last_Verified_SHA: 058ce924
Updated: 2027-01-02 -- Claude Code: the block's numbers can change for one drawing (392); the vault will own tolerance values and sheet templates (393); handbuilt-cad PR 306's rules are copied (391, 394), its PR 307 comes next; Question IDs: the coordinator hands them out

## Current Goal
- Objective: design in Fusion, draw in SR Drawing, save to the vault, submit, approve, working on the live system (ADR-375).
- Everything Daniel asked for is built and on the test server before Daniel's one test; then the test server's state is pushed to production.
- The one to-do list is the finish list: BACKLOG.md "Finish list" (this repo's part), the platform repo's FINISH-LIST.md (all of it). Add no work that is not on it.
- Order: the workflow from Fusion to the vault in the real screens first, drawing standards second. Say "test version", never "release N".
- Spec_Ref: docs/DECISIONS.md (short list and the entries in full; full texts: docs/DECISIONS-ARCHIVE.md, one entry at a time); docs/SPEC.md

## Active Blocker
- Status: BLOCKED
- Detail: since 2026-12-28 9:16 AM ET the test server takes no saves and no uploads (a storage move there stopped halfway; no files missing; still off 2027-01-01 10:25 PM). Nobody starts anything there before Daniel's yes in the vault rules thread. Daniel's own test is on hold until then.

## Next Single Step
- [NEXT] Once the test server saves again: one Save to vault from work Fusion on main f11d2e2a or newer, then Daniel's own test (docs/DANIEL-TEST-STEPS.md); what breaks is fixed first.

## Pointers
- Backlog: BACKLOG.md (the finish list on top; the queue below it holds later ideas, not planned work)
- Checks in work Fusion: docs/TEST-VERSION-CHECKS.md
- Branch_States: generated
- Latest_ADR: ADR-394 (outside diameters on their circle), ADR-393 (the vault owns values and templates), ADR-392 (numbers changed for one drawing)
- Last_Cleanup: 2026-12-27 @ 27ad01c (STATE, BACKLOG, README, branches; before it 2026-12-26 @ 0074822: AGENTS, rules, SPEC, DECISIONS); workstation-core template_id 7342b5837348
- Kept_Branches: feat/claude/drawing-pack (integration branch, ADR-113).
- Question_Counter: Y8
