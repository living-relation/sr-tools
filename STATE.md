# STATE (max 30 lines, overwrite only)
Repo: sr-tools (was sr-drawing-pack)
Branch: main (integration branch feat/claude/drawing-pack, ADR-113)
Last_Verified_SHA: 1e199cb
Updated: 2026-12-27 -- Claude Code: the goal and the finish list are in the repo (ADR-375); one test version, no formal release until Daniel's test; confirmed materials (ADR-368) are in and seen in work Fusion. Session-start scan: 2026-12-26 11:58 PM ET (coordinator). Question IDs: no whole letter is free, the coordinator hands them out

## Current Goal
- Objective: design in Fusion, draw in SR Drawing, save to the vault, submit, approve, working on the live system (ADR-375).
- Everything Daniel asked for is built and on the test server before Daniel's one test; then the test server's state is pushed to production.
- The one to-do list is the finish list: BACKLOG.md "Finish list" (this repo's part), the platform repo's GO-LIVE.md (all of it). Add no work that is not on it.
- Order: the workflow from Fusion to the vault in the real screens first, drawing standards second. Say "test version", never "release N".
- Spec_Ref: docs/DECISIONS.md (short list and the entries in full; full texts: docs/DECISIONS-ARCHIVE.md, one entry at a time); docs/SPEC.md

## Active Blocker
- Status: NONE
- Detail: none

## Next Single Step
- [NEXT] Finish list line 1: one run of the whole workflow in work Fusion and on the test server with the current test version (docs/TEST-VERSION-CHECKS.md, "The workflow run"); fix what breaks first.

## Pointers
- Backlog: BACKLOG.md (the finish list on top; the queue below it holds later ideas, not planned work)
- Checks in work Fusion: docs/TEST-VERSION-CHECKS.md
- Branch_States: generated
- Latest_ADR: ADR-375 (one test version and the finish list), ADR-368 (a material counts once an engineer confirmed it), ADR-366 (workstation files, which rule check to follow)
- Last_Cleanup: 2026-12-27 @ 27ad01c (STATE, BACKLOG, README, branches; before it 2026-12-26 @ 0074822: AGENTS, rules, SPEC, DECISIONS); workstation-core template_id 7342b5837348
- Kept_Branches: feat/claude/drawing-pack (integration branch, ADR-113).
- Question_Counter: Y8
