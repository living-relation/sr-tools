# STATE (max 30 lines, overwrite only)
Repo: sr-tools (was sr-drawing-pack)
Branch: living-relation/project-thread-xe664s
Last_Verified_SHA: none
Updated: 2026-12-27 -- Claude Code: ADR-374 written (Timeless is required, set by hand); the look in work Fusion is still owed

## Current Goal
- Objective: finish list B7: editing a part never changes the assembly's file. Timeless is the required "Assembly reference type" (ADR-374, Daniel 2026-12-27); the save rule stays ADR-219. Nothing is built for two people in one assembly.
- Spec_Ref: docs/DECISIONS.md ADR-374; docs/SPEC.md row 1a; docs/engine/install.md step 3

## Active Blocker
- Status: NONE
- Detail: none

## Next Single Step
- [NEXT] In the work PC turn (third in line 2026-12-27, the go-live thread messages when the Fusion lock is free): set Timeless in work Fusion, make a made-up assembly with two linked parts, edit a checked-out part in place and in its own window, and note whether the assembly's file changes and what the save says. Add the result to ADR-374.

## Pointers
- Branch_States: none
- Backlog: BACKLOG.md
- Latest_ADR: ADR-374 (Timeless assembly references, by hand)
