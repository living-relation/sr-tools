# STATE (max 30 lines, overwrite only)
Repo: sr-tools (was sr-drawing-pack)
Branch: living-relation/project-thread-xe664s
Last_Verified_SHA: none
Updated: 2026-12-27 -- Claude Code: SR Tools sets Timeless and two more preferences by Fusion text command (ADR-374); not tried in Fusion yet

## Current Goal
- Objective: finish list B7: editing a part never changes the assembly's file, and every engineer has the same required Fusion settings without a hand step (ADR-374, Daniel 2026-12-27).
- Spec_Ref: docs/DECISIONS.md ADR-374; docs/SPEC.md row 1a

## Active Blocker
- Status: NONE
- Detail: none

## Next Single Step
- [NEXT] In the work PC turn (the go-live thread messages when the Fusion lock is free), before merge: run Options.Get / Options.Set for the three ids in work Fusion, restart, read again; then a made-up assembly with two parts: edit a checked-out part in place, the assembly's file must not change. Time the settings check too (Daniel asked if it slows the click). Result into ADR-374.

## Pointers
- Branch_States: none
- Backlog: BACKLOG.md
- Latest_ADR: ADR-374 (Timeless assembly references, set by SR Tools)
