# STATE (max 30 lines, overwrite only)
Repo: sr-tools (was sr-drawing-pack)
Branch: main (integration branch feat/claude/drawing-pack, ADR-113)
Last_Verified_SHA: ea4baecd
Updated: 2027-01-02 -- Claude Code: handbuilt-cad PR 306's rules are copied (ADR-391, 392); its PR 307, tolerance rows, comes next; main is at f11d2e2a (pull request 501, 2026-12-29), ADR-388 to 392 wait on the integration branch; Question IDs: the coordinator hands them out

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
- Latest_ADR: ADR-392 (outside diameters on their circle), ADR-391 (no dimension names its feature), ADR-390 (tolerance rows match other shops)
- Last_Cleanup: 2026-12-27 @ 27ad01c (STATE, BACKLOG, README, branches; before it 2026-12-26 @ 0074822: AGENTS, rules, SPEC, DECISIONS); workstation-core template_id 7342b5837348
- Kept_Branches: feat/claude/drawing-pack (integration branch, ADR-113).
- Question_Counter: Y8
