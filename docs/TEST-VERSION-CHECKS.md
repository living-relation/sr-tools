# Test version: what to check in work Fusion

One test version is built up in batches; there is no formal SR Tools release until Daniel has tested it (ADR-375). After a batch,
check only what that batch changed. When everything on the finish list is in, do ONE full run from Fusion to an approved part.
New made-up parts or copies only. Keep an empty design open during a scripted check (BACKLOG, Fusion crashes).
Cross a point off here when it passed; a fault goes to its thread and stays here until fixed.

## The workflow run (done 2026-12-27 on the test server, all 14 steps tried; Daniel 2026-12-26: the workflow comes before drawing standards)
Seen: a part and an assembly with sub-assemblies from Fusion to approved, view only, start change, reject, Rev B, roll back, a copied part, cancel, a second
engineer and a read-only login. No crash. Faults:
- Revision table said "(NO REV LOG)" before the first save, and two holes that became one size kept two "2X" notes: fixed, seen in work Fusion.
- RB: after a roll back a new change opened the newer model under the older drawing: fixed (ADR-303), seen in work Fusion on 2026-12-27, from the vault window and
  from Start change in the strip (3.5 to 5 seconds), with a changed window (kept, its save refused) and with an older window (its save refused).
- The save stop for assemblies with Fusion's "Assembly reference type" on Timeless (ADR-219, 374): seen in work Fusion, both files keep their version when they must.
- Vault's side (platform repo): the "Released after this assembly" notice after a roll back, and Delete offered to an engineer who may not delete: fixed, seen.
- F2: no fault. The screw's Description says 316 stainless, which SR Fastener lacks, so it is a warning by rule (ADR-347).

## The full run (done 2026-12-27 on the test server, batches 4 and 5 in)
All 14 steps of `docs/DANIEL-TEST-STEPS.md` pass, no crash. Done by script: picking the material and placing the screws, so M6 and F5 are still for a hand.
Crossed off: R2 (ADR-342), F6 (ADR-169), L2 (ADR-354), T12 (ADR-369, 372), H3 (ADR-298), the Data Card offer both ways (ADR-260), L1 to L9, H1, H2.
- Fault: a part not saved in Fusion before its approval stopped its assembly: fixed, and seen in work Fusion the same evening (H4), with L4, C1, T5, T15 and T16.
- Small: on the exploded page a dotted line runs over its own part's face, as handbuilt-cad draws it.

## Batch 4 (in the integration branch since 2026-12-26; what the workflow run passed is crossed off)
- F5 (by hand): a screw placed with SR Fastener's own button gets no line.

## Batch 5 (in the integration branch since 2026-12-27)
Crossed off: T17 (ADR-385, on 5aaa20cc), T18 (ADR-386) and T19 (ADR-387), both on 8662bc0c; T20 (tiny board parts with all four sides, on main, 2027-01-01). T25 to T27 (ADR-392, 394, 395), T29 (ADR-396), T30 (ADR-397) and a
save, open and save again of a plate: on 2027-01-02.
The same day: T31 (ADR-398), S1 to S4 (ADR-357), P1 to P5 (ADR-370), L3, T1 (ADR-355), T2 and T3 (ADR-360), T8 (ADR-377), T14 (ADR-373), K1 to K3 (ADR-371; the line is gone since ADR-399), S5 (after the fix of PR 522), T6 (ADR-365), T7 (ADR-351),
T9 (ADR-378), T10 (ADR-364), T11 (ADR-379), T13 (ADR-361), X1 to X3 (ADR-348), Edit lines on an exploded view (ADR-380), G1 (ADR-381), T4 (ADR-362), G2 and G3 (ADR-382).
- T28 (ADR-393): on the Sheet tab `Shared blocks and templates…`: change one number of a block as an engineer and Save: a new drawing prints it, an older one only after Rebuild, and the Sheet tab said so before. Someone who only reads sees no Save.
- T32 (ADR-399): a part with holes in an angled face: `VIEW A` shows the whole part, no text on it, its name clear of the other views; change the angle and Rebuild: the view follows. An assembly: the block says `REFER TO COMPONENT DRAWINGS` and the Sheet tab has nothing to pick there. Checks of an assembly with a zinc nut: no line about it.
- T33 (ADR-400): a sheet metal part with more than 12 holes, some close together: on the FLAT PATTERN sheet each tag stands at its own hole or has a leader to it, no tag on another hole. The same on a Dimensions sheet with a hole table.
- T34 (ADR-401): a bent part with a flat pattern in Fusion: the FLAT PATTERN sheet has its size, also after the sheet metal rule's K is changed. Delete the flat pattern and Rebuild: the sheet is still there and Checks asks for one.
- M6 (ADR-368, by hand, in Daniel's own test): pick a material in the names window with the mouse, then the button. Never by script: that
  crashed Fusion. The rest of ADR-368 passed in work Fusion on 2026-12-26 and 2026-12-27.

## Owed from earlier (features Daniel asked for)
Passed 2027-01-02: required Fusion settings are put back (ADR-211); the split of an import with a turned part and one placed twice, with short and with long file names (ADR-214, five of five tries); the names window is wide enough to read (ADR-169).
