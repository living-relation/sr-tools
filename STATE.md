# STATE (max 30 lines, overwrite only)
Repo: sr-tools (was sr-drawing-pack)
Branch: main (integration branch feat/claude/drawing-pack, ADR-113)
Last_Verified_SHA: 90a4aa4
Updated: 2026-12-27 -- Claude Code: clean-up of STATE, BACKLOG and README; vault rules (334); copies (337); every save confirms (339); exploded balloons (343, 345); duplicates (342); typed number of another file (344); parts list reads bottom to top (353, replaces 346); LUG 01, 02 keep numbers; made another way is said early (350)

## Current Goal
- Objective: SparkCAD Phase 1 "drawings look right": SR Drawing makes the first package (ADR-085) on exact lines (ADR-083),
  BOM per ADR-088, proven on the ADR-080 set. One engine, add-in and editor here (ADR-104); the IAP vault is the only vault
  (ADR-102, ADR-107) and runs a pinned engine release (ADR-103), v0.2.2 on staging since 2026-12-23 (a server refuses v0.2.1, ADR-242).
- On main: sheet metal, part Dimensions and weldment drawings from the HB template (ADR-158, 160, 161), SR Tools updates itself
  when Fusion closes (ADR-159), Save to vault browses for files (ADR-162), the new editor screen (ADR-163), one template with HB (ADR-164).
- Also on main: sharp details, one universal Part, approval (ADR-165 to 169); a click opens the existing drawing (ADR-173);
  arranging to made parts inside a file (ADR-177 to 185); own text, drawing-only revs (ADR-190, 191); a full first assembly sheet, check-out first (ADR-201 to 203); logo lock, balloons, numbers, tolerances (ADR-204 to 208); every decision in the file up to ADR-317 but ADR-311.
- Spec_Ref: docs/DECISIONS.md (short list and the entries in full; full texts of the list: docs/DECISIONS-ARCHIVE.md, one entry at a time); newest: ADR-353 (the parts list reads bottom to top)

## Active Blocker
- Status: NONE
- Detail: Released on staging with real saves from Fusion: fuel hanger ASY-0007 (Rev B), its flange PRT-0036 and strut PRT-0037, sheet metal PRT-0040, weldment ASY-0008 (A.01), printed part PRT-0047 (A.02).

## Next Single Step
- [NEXT] ADR-353 is on main (90a4aa4). Now pull requests 458 (exploded views by BOM row), 457 (outside fasteners) and 456 (rules held by checks), one after another; then a look in work Fusion. The copy of HB's template waits for HB's corrected one.

## Pointers
- Backlog: BACKLOG.md (SR Fastener's hole reading passed in work Fusion, ADR-299, 300, 312; the split makes one file per imported part, passed in work Fusion, and saves the design after it, ADR-214)
- Branch_States: generated
- Latest_ADR: ADR-353 (the parts list reads bottom to top, replaces 346), ADR-350 (made another way = another part, said early), ADR-345 (balloons make room)
- Last_Cleanup: 2026-12-27 @ 27ad01c (STATE, BACKLOG, README, branches; before it 2026-12-26 @ 0074822: AGENTS, rules, SPEC, DECISIONS); workstation-core template_id 7b63200b7814
- Kept_Branches: feat/claude/drawing-pack (integration branch, ADR-113); living-relation/flat-hole-words-1224 (replaced by ADR-304, its commit is kept in closed pull request 464; Daniel said delete it, W8a 2026-12-26; GitHub refuses the delete from the cloud); claude/project-thread-suylj3 (in use).
- Question_Counter: Y8
