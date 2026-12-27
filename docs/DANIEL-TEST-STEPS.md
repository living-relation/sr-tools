# Daniel's own test: the steps

DRAFT until our own full run with everything in has passed (finish list line 6). Test server only. About one hour.
You need: Fusion with SR Tools on the work PC, sparkCAD's test page in Chrome as an engineer, and a second engineer's login to approve.
Use new made-up parts. Write down the step number when something is not as it says here.

## One part, new to approved
1. In Fusion make a small plate with two holes. Click **SR Drawing**. A window asks for the names: pick the material with the mouse, type a
   description, go on. The drawing opens, sizes on it, REV box empty, "A Initial" in the revision table.
2. Change something on the drawing by hand (move a size, add a note). Undo and Redo work.
3. **Save to vault**. The window shows the part number, the description and "Rev once approved: A". The part is in sparkCAD, checked out to you.
4. In sparkCAD: check in, then submit. As the second engineer: approve. The PDF now has REV A, initials and the date.

## An assembly
5. In Fusion put that plate, a second new plate and two screws (placed with **SR Fastener's** button) in a small assembly. Click **SR Drawing**.
   The parts list reads from the bottom up, one balloon per row, and the exploded page takes it apart. The screws give no complaint in Checks.
6. Drag the parts list to another place: a dashed box shows where it lands.
7. Save to vault, check in, submit. Approve is held until the second plate is approved. Approve the plate, then the assembly.

## A change
8. Open the first plate from the vault without checking it out: view only, and a save is refused.
9. In sparkCAD or in the strip on the right in Fusion: **Start change**. Change a hole size, click **Rebuild** in the drawing. The new size is there and
   your own changes from step 2 are still there. The table and the triangle show B, the REV box is empty.
10. Save to vault, check in, submit. As the second engineer: reject with a reason. Fix it, submit again, approve: REV B.
11. Look at the assembly in sparkCAD: it says the plate was released after it.

## Going back and copies
12. Roll the plate back to Rev A. Start a change: Fusion opens the Rev A model, not the Rev B one. Cancel the change.
13. In Fusion **Save As** of the plate, change nothing, Save to vault: it is refused, because it is the same model. Change a hole: it goes in.
14. Bring in a screw from somewhere else that SR Fastener has too: Save to vault stops and names it.

## The end
All fine: say so. The test version then gets its first formal number, and the test server's state goes to production (the platform's GO-LIVE.md).
