# STATE (max 30 lines, overwrite only)
Repo: sr-tools (was sr-drawing-pack)
Branch: main (integration branch feat/claude/drawing-pack, ADR-113)
Last_Verified_SHA: 300c691c
Updated: 2026-12-27 -- Claude Code: handbuilt-cad's drawing rules are copied (ADR-351 to 379, 384, 385: slots, callouts off the part, 3D print blocks); boards (383); the editor's last tools (ADR-380 to ADR-382); the full run passed, all 14 steps. Question IDs: the coordinator hands them out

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
- [NEXT] Second look at H4, L4 and C1 in work Fusion (docs/TEST-VERSION-CHECKS.md), then one pull request to main, then Daniel's own test (docs/DANIEL-TEST-STEPS.md).

## Pointers
- Backlog: BACKLOG.md (the finish list on top; the queue below it holds later ideas, not planned work)
- Checks in work Fusion: docs/TEST-VERSION-CHECKS.md
- Branch_States: generated
- Latest_ADR: ADR-385 (3D print tolerance blocks), ADR-384 (callout words never on the part), ADR-375 (one test version and the finish list)
- Last_Cleanup: 2026-12-27 @ 27ad01c (STATE, BACKLOG, README, branches; before it 2026-12-26 @ 0074822: AGENTS, rules, SPEC, DECISIONS); workstation-core template_id 7342b5837348
- Kept_Branches: feat/claude/drawing-pack (integration branch, ADR-113).
- Question_Counter: Y8
