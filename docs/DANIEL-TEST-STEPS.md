# Daniel's own test: the steps

Our own full run passed on 2026-12-27: all 14 steps, from a new part to approved. Test server only. About one hour.
You need: Fusion with SR Tools on the work PC (it asks you to sign in once), sparkCAD's test page in Chrome as an engineer, and a second
engineer's login to approve. Use new made-up parts. Write down the step number when something is not as it says here.

## One part, new to approved
1. In Fusion make a small plate with two holes and save it once. Click **SR Drawing**. A window asks for the names: pick the material with the
   mouse, type a description, click **Rename**. The drawing opens and asks how the part is made: **Use these**. Sizes are on it, the REV box is empty,
   the revision table says "A Initial".
2. Change something on the drawing by hand (move a size, add a note). Undo and Redo work.
3. **Save to vault**. The window shows the part number, the description and "Rev once approved: A". The part is in sparkCAD, checked out to you.
   The plate is saved in Fusion too.
4. In sparkCAD: **Check in**, then **Submit for approval** and choose the second engineer. As that engineer: **Approve**. The PDF now has REV A,
   initials and the date.

## An assembly
5. In Fusion put that plate, a second new plate and two screws (placed with **SR Fastener's** button) in a small assembly. Click **SR Drawing**.
   The parts list reads from the bottom up, one balloon per row, and the exploded page takes it apart. The screws give no complaint in Checks.
6. Drag the parts list to another place: a dashed box shows where it lands. Undo.
7. Save to vault, check in, submit. Approve is held and names the second plate, which has no approved rev yet. Approve that plate, then the assembly.

## A change
8. Open the first plate with **From vault**, without starting a change: view only, and a save in Fusion is refused.
9. In the strip on the right in Fusion click **Start change**, then click it again to confirm. Change a hole size. Click **SR Drawing**: your drawing
   comes back with your own changes from step 2. Click **Rebuild** if it says the model changed: the new size is there.
   Click **New rev**, say what changed (type 12 as the ECR and the table says ECR-12), then click each view that changed to give it a triangle.
   The table and the triangles show B; the REV box is empty.
10. Save to vault, check in, submit. As the second engineer: reject with a reason. As the first: **Check out**, fix it, save to the vault, check in,
    submit again. Approve: REV B.
11. Look at the assembly in sparkCAD: "Review needed", because the plate was released after it.

## Going back and copies
12. On the plate's page in sparkCAD, under Actions: **Roll back to Rev A**, with a reason. Start a change: Fusion opens the Rev A model, not the
    Rev B one. Close it in Fusion and close its drawing, then click **Undo start change**.
13. In Fusion **Save As** of the plate, change nothing, click SR Drawing, **Make new part**, Save to vault: refused, because it is the same model.
    Change a hole, **Rebuild**, save again: it goes in.
14. Bring in a screw from somewhere else that SR Fastener has too: Save to vault stops, names it, and says which one to place instead.

## The end
All fine: say so. The test version then gets its first formal number, and the test server's state goes to production (the platform's GO-LIVE.md).
