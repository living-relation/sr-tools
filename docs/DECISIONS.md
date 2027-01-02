# Decisions

Append only. A change is a new entry that names the one it supersedes.
Entry format: ID, Status, Context, Decision, Rejected, Supersedes, Reopen if.

<!-- short list: written by tools/decisions/decisions.py, never by hand -->
## Short list

One line per decision whose full text is in [DECISIONS-ARCHIVE.md](DECISIONS-ARCHIVE.md). Every line binds; where it names a
later decision, the later one wins. Before you change what a line says, read that entry there (search for `## ADR-<number>:`).
The decisions below this list are in full because no test holds them yet, or because they are new.

### Rules that code and a test hold

- ADR-006: A part gets full making sizes, an assembly gets overall sizes only, and the engineer can add any size by hand.
- ADR-011: Revs are A, B, C ... skipping I, L, O and Q; a clerical rev adds .01, .02; a draft has no rev; the app never gives one
  out. Changed in part by ADR-152.
- ADR-013: Every released file opens without Fusion; a Fusion drawing (.f2d) is never made.
- ADR-017: AGENTS.md is the only agent rules file.
- ADR-018: No DWG is made. Changed in part by ADR-127.
- ADR-019: The vault gives every part number; the app never makes one up. Changed in part by ADR-058.
- ADR-021: Views come from the standard views and the design's own Named Views; the model never turns on the sheet. Changed in
  part by ADR-028.
- ADR-022: The part number is the identity; Fusion's hidden ID is only a trace. Changed in part by ADR-032.
- ADR-026: A view at the sheet scale and a default view carry no label; details and sections keep their letter, and their scale
  when it differs.
- ADR-027: The title block tolerance counts unless the engineer types one on the dimension or hole. Changed in part by ADR-038.
- ADR-028: The STEP and the data file are exported in one step; the engine draws from the STEP and never reads the F3D. Changed in
  part by ADR-029.
- ADR-029: The drawing carries its own BOM, and every row links to its part in the views. Changed in part by ADR-156.
- ADR-034: A finished sub-assembly is one item and one balloon in its parent; a tapped hole is called out with its thread, THRU or
  its real depths. Changed in part by ADR-086, ADR-295, ADR-348.
- ADR-035: The sheet scale is the largest standard scale that fits; sections keep their `SECTION A-A` label.
- ADR-037: The editor is its own window opened from Fusion; a new sheet scale keeps the views in place; deleting a parent view
  frees its children. Changed in part by ADR-209.
- ADR-038: The decimals a size prints with pick its row of the tolerance block; any one size can carry its own.
- ADR-039: Views never look like a mesh, whatever the model is made of; BOM thumbnails come from F3D. Changed in part by ADR-040.
- ADR-044: Line endings are LF everywhere, CRLF only in Windows scripts.
- ADR-052: Two qualities: Exact Lines for released files, Quick Look for previews.
- ADR-053: A STEP is read once; its content, not its name or date, decides whether the saved read is used.
- ADR-058: Part numbers come from the vault counter and are written into Fusion first; nobody types a number on a drawing. Changed
  in part by ADR-064.
- ADR-059: A drawing is saved as its own editable file (`.srdrawing`); the PDF is an export of it.
- ADR-064: Only made items get a vault number; bought and customer parts are BOM rows with their own number. Changed in part by
  ADR-202, ADR-232.
- ADR-069: Third angle is the default; first angle is a choice per drawing.
- ADR-071: SR buttons only on the SR Tools tab, each with its own icon.
- ADR-072: One SR Drawing button; every step automatic; Save to vault in the editor. Changed in part by ADR-083, ADR-207, ADR-298.
- ADR-074: Each view has its own display mode and quality, as in SOLIDWORKS; hidden lines removed is the default. Changed in part
  by ADR-078, ADR-164.
- ADR-075: A drawing with no part number saves as `DRAFT-<title>` and is renamed once numbered; sheet 2 and later show a SCALE
  box.
- ADR-076: The hand-over holds Fusion's AP214 STEP and an AP242 copy made from it. Changed in part by ADR-163, ADR-259, ADR-276.
- ADR-077: The drawing's view quality is the default of every new view; a view's own quality wins. Changed in part by ADR-092,
  ADR-127, ADR-209.
- ADR-082: Initials come from the user's IAP login; the vault stamps them at release.
- ADR-083: SR Drawing draws exact lines from the STEP; the mesh view path is deleted.
- ADR-084: Every option a view offers before it is placed can still be changed on the placed view. Changed in part by ADR-164.
- ADR-088: BOM columns are ITEM, QTY, PART NUMBER, DESCRIPTION, MFR P/N, MATERIAL / FINISH; only a bought part gets a MFR P/N.
  Changed in part by ADR-134, ADR-201.
- ADR-089: BOM continues on added sheets; balloons only on parts that show. Changed in part by ADR-121.
- ADR-090: Fusion file names carry the part number and description, never a revision.
- ADR-092: The engineer picks the part type in Save to vault; SR Drawing sets up its own Python for each Windows user. Changed in
  part by ADR-109, ADR-166.
- ADR-093: A Fusion drawing is only a test answer key, never a step of our tools.
- ADR-095: Round edges print round: circles, arcs and ellipses stay within 0.005 mm of the true curve on paper.
- ADR-096: Drawings come from solid bodies; mesh-made bodies draw as outlines, modeled threads as the symbol.
- ADR-097: Title block signs DRAWN and APPROVED BY, carries the company logo, and uses the company's saved formats. Changed in
  part by ADR-204, ADR-209.
- ADR-098: New Rev starts the rev log row and the rev marker tool; a note flag points at something on its own sheet; a note
  belongs to a sheet. Changed in part by ADR-099, ADR-100, ADR-361, ADR-369, ADR-372.
- ADR-099: Plain text callouts, with or without a leader; every leader snaps to any edge or vertex. Changed in part by ADR-100,
  ADR-141, ADR-180.
- ADR-100: Every leader is linked to the thing it points at and follows it; rev markers have no leader. Changed in part by
  ADR-154.
- ADR-107: Save to vault talks to sparkCAD through one new call that takes the hand-over record as is. Changed in part by ADR-112,
  ADR-202, ADR-213.
- ADR-108: The IAP planner is the one explode planner; explodes are saved as orthogonal step lists in an explode file. Changed in
  part by ADR-123, ADR-136.
- ADR-109: Save to vault's Part type list is sparkCAD's own list, and the pick is set on the item. Changed in part by ADR-166.
- ADR-110: SR Drawing writes Fusion's F3D archive with the STEP and sends it with every Save to vault. Changed in part by ADR-260.
- ADR-111: Explode lines are simplified by default, big assemblies explode in groups, and the auto explode keeps installed order.
- ADR-112: "Open from vault" in the drawing editor checks a sparkCAD drawing out back into the desktop editor. Changed in part by
  ADR-202, ADR-303.
- ADR-114: Small parts are simplified by size; threads draw as the ISO 6410 / ASME Y14.6 symbol, real threads per detail view;
  detail and section views stay linked. Changed in part by ADR-117, ADR-165, ADR-379.
- ADR-115: The engine release follows IAP's "Engine release contract": version file, version check, pinned release, one hardware
  name rule.
- ADR-116: Arcs turn the way their chain goes. Changed in part by ADR-311.
- ADR-117: Section views are cut from the model and hatched; a hidden feature gets a section, not a detail.
- ADR-118: Long outline chains are judged in numpy and thinned where they are made.
- ADR-119: No stray lines: true fits, smooth-body outlines, a cleanup pass, S-bend sampling; views reuse one build and run in
  parallel. Changed in part by ADR-122, ADR-124, ADR-125.
- ADR-120: Model views panel: every standard view and the design's Named Views, drawn in the background, dragged onto the sheet.
  Changed in part by ADR-163.
- ADR-121: The first draft is laid out the handbuilt-cad way: overall sizes, hole callouts, center marks, balloons on their part's
  line with no crossing leaders. Changed in part by ADR-160, ADR-167, ADR-218, ADR-221, ADR-280, ADR-288, ADR-306.
- ADR-122: Line tidy before drawing: one line per edge, ends that meet, loops that close.
- ADR-123: Exploded views on the sheet from sparkCAD's planner, with smart and hand-drawn explode lines. Changed in part by
  ADR-222, ADR-236, ADR-348.
- ADR-124: Views reuse finished work and run faster with the same math.
- ADR-125: Doubtful line bits are checked again on the true faces; contact lines and fillet curves are kept. Changed in part by
  ADR-165.
- ADR-126: The engine says where the vault stamps REV, APPROVED BY and its date. Changed in part by ADR-306, ADR-369.
- ADR-127: The engine writes no DXF; the shop DXF is Fusion's own export. Changed in part by ADR-151, ADR-311.
- ADR-128: Only sparkCAD Engineers use the drawing editor; sign in once, kept in memory for 12 hours. Changed in part by ADR-130,
  ADR-132, ADR-212.
- ADR-129: The 3D explode window edits an exploded view's steps in the drawing editor. Changed in part by ADR-136, ADR-348.
- ADR-131: Hide/show and named explode states live in the editor first; every part in every view links to its BOM row. Changed in
  part by ADR-188, ADR-340, ADR-343.
- ADR-132: Read-only users get nothing in the drawing editor; they view and download drawings in sparkCAD.
- ADR-134: Every BOM cell is locked to the part files except MFR P/N; a model change refreshes the BOM. Changed in part by
  ADR-227.
- ADR-135: Dimensions and notes are tied to the model; smart dimension tool; units from the model; views updated in place on a
  model change. Changed in part by ADR-137, ADR-167, ADR-172, ADR-221, ADR-288, ADR-295, ADR-298, ADR-302, ADR-326.
- ADR-136: Save to vault sends the drawing's named explode states with their 3D copy; sparkCAD's viewer plays them. Changed in
  part by ADR-147.
- ADR-137: Smart dimension picks like SOLIDWORKS: one pick shows only a feature's own dimension, two picks a distance or angle, a
  live preview, Esc undoes a pick. Changed in part by ADR-319.
- ADR-138: One SR Tools package: SR Export, SR BOM and SR Fastener join this repo; one install switches on all four. Changed in
  part by ADR-225, ADR-317.
- ADR-139: The vault's PDF carries no "DRAFT n, NOT RELEASED" mark.
- ADR-140: The editor draws section views like SOLIDWORKS: cut line tool with live preview, stepped cuts, each cut line's own
  look.
- ADR-141: Rich-text notes with symbols and a model-tied leader, drawn the same on screen and in the PDF.
- ADR-142: The 3D explode window's "Use this angle" and a move-and-rotate handle on parts. Changed in part by ADR-147.
- ADR-143: Title block defaults: units follow the model; DESCRIPTION; one value size; no surface-finish line. Changed in part by
  ADR-150, ADR-155, ADR-218.
- ADR-144: Agent helpers in the drawing editor, and a small MCP server over them.
- ADR-145: Bolt circle centerline, right-click menus on the sheet, and screen-size pick dots.
- ADR-146: A dimension's own tolerance in the editor, including ISO 286 fits. Changed in part by ADR-190, ADR-295, ADR-326.
- ADR-147: Parts never turn in an exploded view.
- ADR-148: Rev markers are never missing, stay on the sheet, follow what they mark; the rev-log date is the approval date. Changed
  in part by ADR-153, ADR-306, ADR-361.
- ADR-149: Title block top row is the company: a logo picture or plain text; no PROJECT box. Changed in part by ADR-204.
- ADR-150: Block tolerance is one industry standard: ISO 2768-1 on metric drawings, the common inch rows on inch drawings. Changed
  in part by ADR-155, ADR-168, ADR-218, ADR-222.
- ADR-153: Rev type decides the rev tools: clerical revs get no row and no markers; the marker tool works only during a letter
  rev; drawing and model letters must match. Changed in part by ADR-318.
- ADR-154: Every annotation type has its own shape; note flags are a flag pentagon.
- ADR-155: Sheets 2 and on carry one thin strip; metric drawings print the ISO 2768 rows. Changed in part by ADR-218, ADR-258.
- ADR-156: SR Export writes a BOM file only for assemblies.
- ADR-158: Sheet metal drawings follow the handbuilt-cad template. Changed in part by ADR-218, ADR-266, ADR-268, ADR-269, ADR-271,
  ADR-273, ADR-281, ADR-282, ADR-295, ADR-304, ADR-308, ADR-313, ADR-319, ADR-324, ADR-331, ADR-397.
- ADR-159: SR Tools updates itself when Fusion closes, the same on every PC. Changed in part by ADR-223.
- ADR-160: Part drawings get a Dimensions sheet with named ordinates. Changed in part by ADR-221, ADR-285, ADR-295, ADR-304,
  ADR-324, ADR-359, ADR-391, ADR-394.
- ADR-161: Weldment drawings follow the handbuilt-cad template. Changed in part by ADR-218, ADR-222, ADR-279, ADR-313, ADR-319.
- ADR-162: Save to vault guesses the part type, browses for files, and shows its answer in the window. Changed in part by ADR-166.
- ADR-163: The editor screen stays put, with icons instead of paragraphs.
- ADR-164: One drawing template with handbuilt-cad: tangent edges always dashed, a plain Shaded mode, rev letters skip Q. Changed
  in part by ADR-351, ADR-393.
- ADR-165: Detail views are drawn again from the model at their own scale.
- ADR-166: One universal Part; the process is a drawing note. Changed in part by ADR-208, ADR-261, ADR-301, ADR-311, ADR-314.
- ADR-167: Centre marks are a small cross inside the circle.
- ADR-168: Inch drawings of 3D-printed parts print ISO 2768-c in inches. Changed in part by ADR-208, ADR-218.
- ADR-169: SR Drawing renames the Fusion design, the engineer approves. Changed in part by ADR-174, ADR-207, ADR-216.
- ADR-170: Save to vault opens sparkCAD on the item. Changed in part by ADR-202, ADR-259.
- ADR-172: Tapped holes take their thread from Fusion; hidden parts stay in the BOM. Changed in part by ADR-285, ADR-295.
- ADR-173: Clicking SR Drawing opens the drawing a design already has. Changed in part by ADR-259, ADR-298, ADR-338.
- ADR-174: Imported parts count once, every made part gets a vault number, Fusion stays awake. Changed in part by ADR-291.
- ADR-175: Hole reading and detail views may get faster, but no line may change.
- ADR-176: Slow views are drawn in the background; the editor has a Detail view tool. Changed in part by ADR-298.
- ADR-177: Views are arranged as in SOLIDWORKS: snap, line up, pick several, move to another sheet.
- ADR-178: New rev asks sparkCAD whether the last rev was approved.
- ADR-179: The first save starts the rev log and signs it with the sparkCAD user's initials. Changed in part by ADR-275, ADR-306.
- ADR-180: Numbered notes belong to a sheet; a flag and its note are on the same one.
- ADR-181: A tangent edge on the outline is drawn as outline.
- ADR-182: The first views share out the free width; every part gets a balloon where it shows. Changed in part by ADR-218,
  ADR-221, ADR-227, ADR-345.
- ADR-183: The automatic overall sizes follow a changed model.
- ADR-185: The editor: pick from the vault, short prompts, one look.
- ADR-186: Views of a big model are drawn only as many at once as the free memory holds.
- ADR-187: One install guide, and a new PC says at once what is missing. Changed in part by ADR-225.
- ADR-188: Balloons on section and detail views; leaders stay off other views.
- ADR-189: Detail views read a big part's edges in one pass.
- ADR-190: One selection, own text on dimensions, and checks that see the sheet. Changed in part by ADR-289, ADR-295.
- ADR-191: A drawing-only change keeps its rev letter, and every refusal says what to do. Changed in part by ADR-318, ADR-319.
- ADR-192: A double-clicked view goes where there is room.
- ADR-193: A round side keeps its whole outline on every graphics card.
- ADR-194: The edge around a round boss has no breaks, long material names stay readable, a welded name is pointed out. Changed in
  part by ADR-222.
- ADR-195: The window opens at once, and one line fixes every file name.
- ADR-196: A screw behind a part never hides its outline, and a lost part number comes back from the name.
- ADR-197: Fusion asks to save after SR Drawing writes a number.
- ADR-198: An outline of a near part is never pulled back to a far one.
- ADR-199: Tools end cleanly, and Undo shows what it changed.
- ADR-200: Save to vault sends a print of the model's geometry.
- ADR-201: A complete first assembly sheet: exploded view, hardware rows, materials. Changed in part by ADR-205, ADR-218, ADR-368.
- ADR-202: Save to vault needs the part checked out first. Changed in part by ADR-303.
- ADR-203: SR Tools guards a vault model that is not checked out; Save As always works; what is stopped is in ADR-219. Changed in
  part by ADR-219, ADR-337.
- ADR-204: The Spark logo is locked on Spark's own drawings.
- ADR-205: A big assembly gets as many exploded views as it takes for a balloon on every item. Changed in part by ADR-332,
  ADR-397.
- ADR-206: A dimension goes where its feature can clearly be seen. Changed in part by ADR-302.
- ADR-207: A design keeps the part numbers it was given, saved or not.
- ADR-208: A tolerance block for every process. Changed in part by ADR-218, ADR-378, ADR-388, ADR-390, ADR-393, ADR-399.
- ADR-209: A parent view drives its children; each sheet has its own scale; the title block has a DATE box. Changed in part by
  ADR-289, ADR-306, ADR-332, ADR-357.
- ADR-210: A part number Fusion shares between files never changes a vault part's own number.
- ADR-212: The PC remembers the sparkCAD sign-in, so the password is typed once.
- ADR-213: Save to vault takes only a file built the vault's way; the preferences are put back silently. Changed in part by
  ADR-374.
- ADR-214: One question turns the parts inside a file into linked files of their own.
- ADR-215: A "Work in sparkCAD" strip in Fusion shows the vault's card for the part in front. Changed in part by ADR-338.
- ADR-216: sparkCAD's description drives the Fusion file. Changed in part by ADR-260.
- ADR-217: A part's old number goes to sparkCAD when it takes its vault number.
- ADR-218: handbuilt-cad's new drawing style: value in a broken dimension line, the projection box under the tolerances, one
  simple tolerance block, no balloons on the assembled view. Changed in part by ADR-227, ADR-378, ADR-390, ADR-392, ADR-393.
- ADR-219: Fusion stops only the save over a vault model that is not checked out. Changed in part by ADR-337, ADR-374.
- ADR-220: The sparkCAD strip starts a change or checks out, by sparkCAD's own rules.
- ADR-221: More of handbuilt-cad's template: inches to 2 places, the parts list on top of the title block, overall sizes as
  ordinates, SIZE in hole tables, asking how a part is made, the weld table, a sheet size list. Changed in part by ADR-222,
  ADR-229, ADR-279, ADR-281, ADR-282, ADR-295, ADR-301, ADR-314, ADR-346, ADR-364.
- ADR-222: handbuilt-cad 0104 to 0108 and the next editor items: tolerance block values from ISO tables, no caption under an
  exploded view, a check for a face with no size, labels that name a wire, a long MATERIAL on two lines, views laid out again
  after a sheet size change. Changed in part by ADR-228, ADR-333, ADR-378.
- ADR-223: An SR Tools update no longer waits half a day for a drawing editor nobody is looking at.
- ADR-224: A material changed on sparkCAD's Data Card is set in the Fusion part. Changed in part by ADR-260.
- ADR-225: One setup file for an engineer's PC instead of 14 typed steps.
- ADR-226: No part goes to the vault without a part number.
- ADR-227: No BOM row without a number; one automatic balloon per item; Checks lists a rounded corner no view draws. Changed in
  part by ADR-269.
- ADR-228: After a sheet size change, what the layout does not place keeps its corner. Changed in part by ADR-231.
- ADR-229: The flat pattern's hole table carries SIZE when it fits in one piece.
- ADR-230: The add-in asks for sparkCAD's own file service first.
- ADR-231: After a sheet size change, a lone view too large for the sheet steps its scale down and is centred.
- ADR-232: Made or bought is read from the part number alone, and every save lists the parts counted as purchased.
- ADR-233: Notes and the company row follow handbuilt-cad's template.
- ADR-234: Checks says where a missing size goes, a new detail moves balloons out of its way, and a project's own naming words.
  Changed in part by ADR-398.
- ADR-235: A tapped hole always shows the thread symbol. Changed in part by ADR-379.
- ADR-236: A detail of an exploded view shows its explode lines.
- ADR-237: A graphics window that does not open is an error, never a wrong view.
- ADR-238: Checks keeps many missing part numbers on one line and names balloons that touch.
- ADR-239: Every leader has the same arrowhead; parts bent from flat bar are drawn as sheet metal. Changed in part by ADR-313,
  ADR-354, ADR-397.
- ADR-240: Checks names a step too small to read, and the detail it needs.
- ADR-241: Title block text stays inside its own box. Changed in part by ADR-258.
- ADR-242: No engine release that a server would refuse.
- ADR-243: Real tapped and bent parts: Fusion's default sheet metal rule name does not name the metal, a thread shows on the side
  it starts, a cut-open hole draws its whole circle.
- ADR-244: A hole that opens only at the bottom, back or left gets that view. Changed in part by ADR-247.
- ADR-245: Thread symbols know the cut plane, and a thread on a plain bore knows its side. Changed in part by ADR-247.
- ADR-246: Checks says a missing part number once.
- ADR-247: A view from behind measures from its partner's edges.
- ADR-248: One click adds the detail a small step needs.
- ADR-249: Sizes come from the model's own faces, and Add size in Checks.
- ADR-251: Views from behind get their own sheet when they crowd the first.
- ADR-252: Room for the 3D view, no false crossing, no counterbore 0.0 deep.
- ADR-253: A bore open on one side gets its center. Changed in part by ADR-257.
- ADR-254: Holes that print the same note share it.
- ADR-256: The overall size of a view is the model's, also when a round edge shows as an ellipse in it.
- ADR-257: A bore that a face cuts far open gets its center too.
- ADR-258: Title block text has one size and changes only when it is too long.
- ADR-259: One drawing has one window. Changed in part by ADR-276.
- ADR-260: The file's own description and material win, and the F3D always goes with the STEP.
- ADR-261: One shop file of a kind per item. Changed in part by ADR-311.
- ADR-262: The program that wrote a STEP file is not a maker's number.
- ADR-263: Checks looks at drafting practice, callouts stand beside the part, stainless by default. Changed in part by ADR-302,
  ADR-340, ADR-399.
- ADR-264: A drawing made by an older version says so and offers Update views. Changed in part by ADR-298.
- ADR-265: Round edges at a slant are smooth, closed and at their true size.
- ADR-266: A slanted bend line on sheet metal is placed by both of its ends. Changed in part by ADR-268, ADR-270, ADR-272,
  ADR-315.
- ADR-267: Checks lists text over text and lines through a text.
- ADR-268: The blank is worked out from the bent model when Fusion has no flat pattern, and compared with it when there is one.
  Changed in part by ADR-269, ADR-270, ADR-273, ADR-397, ADR-401.
- ADR-269: A sheet's printed thickness always holds the model; Checks shows the sheet metal checks. Changed in part by ADR-397.
- ADR-270: A flat pattern deleted in Fusion counts as none; a sheet metal read that fails is a line in Checks and stops Save to
  vault. Changed in part by ADR-271, ADR-272, ADR-315.
- ADR-271: The flat pattern sheet says which side it shows, and a click works while Fusion shows the flat pattern. Changed in part
  by ADR-273, ADR-396.
- ADR-273: The flat pattern sheet: 0,0 stays at the bottom-left corner of the blank, every bend location carries its bend name,
  note 1 names the sheets with the formed sizes. Changed in part by ADR-274, ADR-281, ADR-282, ADR-295, ADR-396.
- ADR-275: Rev A starts only when nothing stops the save; the old form for typing press-in sizes is gone.
- ADR-276: The editor has its own window, with no browser.
- ADR-277: A corner the line tracing cut off by a pixel is drawn sharp.
- ADR-278: The blank from Fusion's flat pattern keeps the most metal.
- ADR-279: Inch weldments print two decimals, weld sizes and stock sizes three.
- ADR-280: Counterbores and countersinks name the face they are cut from, and none is left out. Changed in part by ADR-285,
  ADR-360.
- ADR-281: Metric drawings print every size with its zeros, one decimal at least; a size with its own tolerance gets the decimals
  that needs. Changed in part by ADR-282, ADR-295, ADR-331.
- ADR-282: Sheet metal prints 2 decimals in inches and 1 in mm, rounded once from the model's own value, a half going up. Changed
  in part by ADR-295, ADR-331.
- ADR-283: Views move off a cut list that is taller than the BOM.
- ADR-285: A hole in an angled face is read like any other and never left out; what no view can size is a line in Checks. Changed
  in part by ADR-302, ADR-304, ADR-305.
- ADR-288: THRU only on a hole that goes through. Changed in part by ADR-360.
- ADR-289: Nothing on the title block goes to the vault; the sign-off boxes hold initials only. Changed in part by ADR-306,
  ADR-336.
- ADR-290: Update views leaves no second callout and no lost centre mark.
- ADR-291: Bought parts are read as they come: a file named by its maker's number, stand-ins, and parts of many pieces.
- ADR-292: A big assembly's first sheet stays readable, and a part goes by its number. Changed in part by ADR-336, ADR-345.
- ADR-293: The BOM's CSV holds text in every column but ITEM and QTY.
- ADR-295: A size prints as it was modeled, with the decimals typed in Fusion. Changed in part by ADR-326, ADR-331.
- ADR-296: File name, part number and description are three separate properties; a blank Description stops Save to vault.
- ADR-297: The part number tells a drawing's BOM rows apart; the name counts only where a part has no number. Changed in part by
  ADR-296.
- ADR-298: Rebuild (Ctrl+B) in the editor brings the drawing up to date with the open model, and never by itself; Save to vault
  stops when the model changed since it was read. Changed in part by ADR-357.
- ADR-299: A picked screw gives its thread's size, and the washer goes in first.
- ADR-300: A press-in part takes the closest PEM size; a hole outside the maker's tolerance gets a warning, never a stop.
- ADR-302: Sizes go only where the feature is parallel to the screen, and drawing practice is looked up first.
- ADR-303: Open from vault opens the drawing, the Fusion model, or both; view only unless it is checked out first. Changed in part
  by ADR-334, ADR-338.
- ADR-304: A bent part's holes are on the flat pattern sheet only, and every bent size is on the formed views. Changed in part by
  ADR-320, ADR-327, ADR-387, ADR-396.
- ADR-305: A hole in an angled face is sized in a view square to that face. Changed in part by ADR-399.
- ADR-306: DATE in the title block is the approval date, and nothing goes out blank.
- ADR-307: A maker's number typed on the drawing goes in the hand-over record too.
- ADR-308: On the flat pattern a slot is one callout placed by its centre; another shape is sized by its corners and arc centres;
  no word says what a cut-out is for. Changed in part by ADR-324, ADR-359, ADR-396.
- ADR-309: Each hole is called out once, where its open end shows; a section for one that no view can show. Changed in part by
  ADR-360, ADR-387, ADR-391, ADR-394.
- ADR-310: One of our numbers on two parts stops Save to vault.
- ADR-311: A shop file is made from the model in the same save; nothing sliced or nested goes to the vault. Changed in part by
  ADR-334, ADR-335.
- ADR-312: SR Fastener reads the whole hole, wherever it is picked.
- ADR-313: Sheet metal and weldment lines say only what the model or the engineer says. Changed in part by ADR-319, ADR-397.
- ADR-314: A part can be made in several steps, each saved on its own; the tolerance block stays one set of rows with the looser
  value on each. Changed in part by ADR-335.
- ADR-315: A part drawing says nothing about what goes into a hole.
- ADR-316: A part with a solid of its own that also holds parts stops Save to vault.
- ADR-317: One place decides what a BOM row is, and SR BOM reads by it; a sub-assembly that is its own file is one row and one
  balloon. Changed in part by ADR-348.
- ADR-318: A changed material, BOM part number or quantity takes a new rev letter, and sparkCAD says which.
- ADR-319: The model and its drawing never have different rev letters (a decimal is for layout and spelling only), and nothing
  that comes from the model can be changed on the drawing; a save that breaks this stops, never only warns.
- ADR-320: An angled flange gets the sizes that fix its length and place, and none twice. Changed in part by ADR-391.
- ADR-321: This file is the short list plus the entries in full below; a new entry goes at the end in full, and `python
  tools/decisions/decisions.py move` writes the list again.
- ADR-322: An SR tool never writes to a record that another file uses. Changed in part by ADR-337.
- ADR-323: Two extension lines may cross; an overall size over another dimension line is listed.
- ADR-324: Every location line runs to its feature; a rectangle cut-out is its four sides and one radius. Changed in part by
  ADR-377, ADR-391, ADR-396.
- ADR-325: A part number this vault never gave out counts as none; every vault needs step 0312 before the add-in is used with it.
  Changed in part by ADR-337.
- ADR-326: The engineer can add zeros to any one size, and only zeros. Changed in part by ADR-331.
- ADR-327: A bend's inside radius prints once, in the note.
- ADR-328: A view square to an angled face stays whole and readable after a change. Changed in part by ADR-340.
- ADR-329: On the flat pattern, leaders keep off bend lines and each bend has its own radius.
- ADR-330: A saved drawing keeps its words when SR Tools is updated.
- ADR-331: A size prints with the decimals the model shows, and no zero is added.
- ADR-332: The SCALE box prints the scale of its sheet, never words.
- ADR-333: The tolerance block starts with CAD program numbers on machined metal and assemblies. Changed in part by ADR-378.
- ADR-335: How a part is made sets its shop files for good; there is no 3MF and no "Not needed".
- ADR-336: Nothing is drawn over a table.
- ADR-337: A part number that is in the vault makes a drawing only for whoever has it checked out; a copy is a new part.
- ADR-338: sparkCAD says which version an engineer sees; SR Tools only opens it.
- ADR-339: Every Save to vault starts with what is being saved, and every file says the same part number and description.
- ADR-340: What the look after release 2 found: holes on the edge of an angled face, a placed balloon after a Rebuild, text over
  text on assemblies. Changed in part by ADR-343.
- ADR-341: Letters of a text get no sizes.
- ADR-342: A model is compared by its measured shape: an unchanged copy is no new part, and a color alone takes no letter.
- ADR-343: A balloon of an exploded view goes along with its part, and a hole past the edge of an angled face has its place.
- ADR-344: A part number typed on a part inside the assembly that another Fusion file has is taken off again.
- ADR-345: A balloon makes room for another one. Changed in part by ADR-354, ADR-397.
- ADR-347: A fastener SR Fastener has must come from SR Fastener, in every model: one from another source is known by its measured
  solid and stops Save to vault; the model is never changed by the program.
- ADR-348: An exploded view moves the rows of the parts list, and nothing inside one.
- ADR-349: A rule is done only when a check holds it. Changed in part by ADR-366.
- ADR-350: SR Drawing says early that a released part made another way is another part.
- ADR-351: handbuilt-cad's template of 2026-12-26 copied: threads, faceted edges, labels, words, the gap above the title block.
- ADR-353: The parts list always reads bottom to top, on every sheet: header at the bottom, item 1 just above it; only Daniel's
  own words change it.
- ADR-354: Every leader is bent and ends level at the side of its text.
- ADR-355: A text cut in a part is called out with its font, size, depth and color, and a line under it gives its place. Changed
  in part by ADR-397, ADR-398.
- ADR-357: Any typed scale, and standard scales for an assembly of any size.
- ADR-358: A leader that crosses another annotation never stops a save. Changed in part by ADR-397.
- ADR-359: A slot is its end radius and a place for each of its two radius centers, never its overall length. Changed in part by
  ADR-391.
- ADR-360: THRU means all the way through, and a hole is called out only where it is seen. Changed in part by ADR-387.
- ADR-361: One revision triangle near each view that changed and one beside the parts list, however much changed there.
- ADR-362: A scan or a mesh gets no part drawing.
- ADR-364: Groove angle and root gap print on the weld symbol, and leave the weld table.
- ADR-365: A weldment's cut list reads bottom to top, and the engineer can turn it around.
- ADR-367: The MATERIAL box prints the model's material.
- ADR-368: A made part's material counts only once an engineer confirmed it in SR Tools, in the window in Fusion or at Save to
  vault; one part has one material; an SR Fastener keeps its own; SR Tools never sets one by itself.
- ADR-369: The revision table prints its dates as month, day and year: MM/DD/YYYY.
- ADR-370: A dragged parts list lines up near the border and the title block, and grows where it was put.
- ADR-372: The revision table starts with the ECR number, and its short columns are as wide as their longest text.
- ADR-373: A bend's own radius is called out from inside the bend, never across the sheet. Changed in part by ADR-391.
- ADR-376: GitHub shares the main tests out over several machines; the required job `checks` waits for all of them and fails when
  one failed or a test ran nowhere.
- ADR-377: A location line stops at the first feature it places, and its number counts the ones that share the place. Changed in
  part by ADR-391.
- ADR-378: The tolerance block starts from the numbers people normally use, and a weldment says which kind it is. Changed in part
  by ADR-385, ADR-390, ADR-391.
- ADR-379: An assembly drawing shows no thread lines until the engineer turns them on for a view.
- ADR-380: Explode lines drawn by hand are moved, stretched and bent on the sheet with the mouse.
- ADR-381: Tolerance frames, datum symbols and surface finish symbols are placed in the drawing editor.
- ADR-382: A view can be cropped, broken and cut open in the drawing editor, and its sizes stay the true ones.
- ADR-383: A circuit board on an assembly drawing is a plain board with its main parts.
- ADR-384: The words of a callout never stand on the part.
- ADR-385: A 3D print has one tolerance block per print method, with width and length apart from height. Changed in part by
  ADR-390, ADR-395.
- ADR-386: A circuit board is one item: one part number, one file, one row.
- ADR-387: A count covers what its view shows, corners too; a hidden hole gets its place; FAR SIDE from the face shown; every
  process is dimensioned alike. Changed in part by ADR-391, ADR-394, ADR-398.
- ADR-388: The engineer picks the drawing's tolerance block in the editor and sees a sample first. Changed in part by ADR-391,
  ADR-392, ADR-395, ADR-399.
- ADR-389: The engineer picks the finish in the editor, worded after the standards, and fills in the details.
- ADR-390: The tolerance block matches what other shops publish, and an assembled board takes the assembly block. Changed in part
  by ADR-393, ADR-395, ADR-399.
- ADR-391: No dimension names its feature, a small radius goes to a larger view with a center mark, and a press brake tool has its
  own tolerance line. Changed in part by ADR-394, ADR-395.
- ADR-392: The engineer changes the numbers of the tolerance block for one drawing. Changed in part by ADR-399.
- ADR-394: An outside diameter goes on its full circle only, or on its profile in a section along it; end chamfers are called out.
- ADR-395: Tolerance rows as handbuilt-cad corrected them, and an assembly is never tighter than a part in it. Changed in part by
  ADR-398, ADR-399.
- ADR-396: The flat pattern reads from one corner, and a blind hole or pocket is sized in the face it is cut from.
- ADR-397: The drawing shows the model and judges nothing about it; leaders, tables and scales get HB's new places. Changed in
  part by ADR-399, ADR-401.
- ADR-398: Engraved text in an angled face, round-bottom grooves no view shows, and what a typed note gives.
- ADR-399: An auxiliary view shows the whole part, an assembly gets no tolerances, and no check looks at what the model owns.
- ADR-400: Every tag of a hole table stands at its own hole, or a leader runs to it.
- ADR-401: A bent part's drawing shows the flat pattern its Fusion model holds.

### Replaced or finished: kept as history

- ADR-001: Architecture. Replaced by ADR-024.
- ADR-002: BOM source. Replaced by ADR-029, ADR-134.
- ADR-004: Export formats. Replaced by ADR-018, ADR-127.
- ADR-005: Name. Replaced by ADR-070, ADR-157.
- ADR-008: Source files. Replaced by ADR-028, ADR-041.
- ADR-014: Release package and data card. Replaced by ADR-022, ADR-032.
- ADR-015: Users and profile. Replaced by ADR-082, ADR-128, ADR-212.
- ADR-016: Decide the editing surface by spikes. Finished.
- ADR-025: Visible edges only. Replaced by ADR-074.
- ADR-030: View quality, fast by default. Replaced by ADR-040, ADR-052.
- ADR-031: Real test design. Replaced by ADR-080.
- ADR-033: Hidden lines never drawn, no per-view switch. Replaced by ADR-074.
- ADR-040: Render modes per view. Replaced by ADR-048, ADR-052, ADR-074.
- ADR-041: ADR-028 supersedes ADR-008. Finished.
- ADR-045: Render mode chosen from results, per model. Replaced by ADR-048, ADR-052.
- ADR-046: More render-test models. Finished.
- ADR-047: Test models from the OneDrive models folder only, for now. Finished.
- ADR-048: Two render modes, named by what they give. Replaced by ADR-052.
- ADR-049: Every method must make working views before the pick. Finished.
- ADR-050: PDM shell STEP skipped for now. Finished.
- ADR-062: Build order. Finished.
- ADR-063: The vault plan lives in the EasyPDM fork. Replaced by ADR-079.
- ADR-066: 3D model viewer for vault items. Replaced by ADR-105.
- ADR-067: Viewer selects, explodes and drags parts. Replaced by ADR-105.
- ADR-068: Lifecycle approved; parallel streams; one coordinator. Finished.
- ADR-073: Numbers taken before a refusal are listed, not hidden. Replaced by ADR-207.
- ADR-078: Tangent edges hidden by default. Replaced by ADR-084.
- ADR-081: Revision marks are placed automatically and stay editable. Replaced by ADR-098.
- ADR-087: Which machine file each made part gets. Replaced by ADR-335.
- ADR-091: How the assembly-plan finder works (ADR-085 step 2). Replaced by ADR-108, ADR-123.
- ADR-101: One explode planner for drawings and the 3D viewer, picked by a side-by-side test. Finished.
- ADR-105: Retire viewer/ and vieweng/glb.py once sparkCAD's 3D viewer covers every use. Finished.
- ADR-130: Read-only users can export the drawing PDF to download or print it. Replaced by ADR-132.
- ADR-152: Rev letters skip I, L and O, matching the vault and the doc control SOP. Replaced by ADR-164.
- ADR-184: Save to vault on an assembly also saves the made parts inside its file. Replaced by ADR-213.
- ADR-255: A sheet metal limit can be accepted as designed, by name. Replaced by ADR-397.
- ADR-272: The side a press-in part goes in is asked, never guessed. Replaced by ADR-315.
- ADR-274: A flat pattern side nobody can tell is never printed as known. Replaced by ADR-397.
- ADR-346: The parts list reads down on every sheet. Replaced by ADR-353.
- ADR-371: Checks says when the bends between two edges could use up the tolerance block; the K factor stays in Fusion's sheet
  metal rule. Replaced by ADR-399.

### In full below, but changed in part by a later one

ADR-003 by ADR-036; ADR-012 by ADR-020; ADR-020 by ADR-065; ADR-024 by ADR-037, ADR-072; ADR-032 by ADR-043, ADR-056; ADR-042 by
ADR-046, ADR-047; ADR-054 by ADR-133; ADR-056 by ADR-109, ADR-311; ADR-060 by ADR-311; ADR-065 by ADR-070; ADR-085 by ADR-108;
ADR-086 by ADR-311; ADR-094 by ADR-103; ADR-103 by ADR-115; ADR-151 by ADR-311; ADR-211 by ADR-213, ADR-374; ADR-284 by ADR-366;
ADR-301 by ADR-378.

<!-- end of the short list -->

## ADR-003: Thumbnails (2026-11-19)
- Status: Accepted
- Context: BOMs and lists show a picture per row.
- Decision: Shaded isometric view. Clicking a thumbnail in a list or BOM expands it.
- Rejected: line-art thumbnails.
- Supersedes: none
- Reopen if: where "click to expand" happens (Q4) rules this out.

## ADR-007: Output style (2026-11-19)
- Status: Accepted
- Context: Existing drawings set the house style.
- Decision: Match the existing handbuilt-cad drawings in the models folder.
- Rejected: Fusion's default templates.
- Supersedes: none
- Reopen if: Spark Robotic adopts a different template.

## ADR-009: handbuilt-cad is read-only (2026-11-19)
- Status: Accepted
- Context: handbuilt-cad is a separate working toolkit.
- Decision: Never change it. Copy and modify its tools into this repo instead.
- Rejected: editing it in place; importing it as a dependency.
- Supersedes: none
- Reopen if: Daniel asks for a shared library.

## ADR-010: Target Fusion account (2026-11-19)
- Status: Accepted
- Context: The tool is for Spark Robotic engineers.
- Decision: Target the Spark Robotic team account on the work PC. Access is granted later. Personal repo now, handed to Spark Robotic later.
- Rejected: none.
- Supersedes: none
- Reopen if: the hand-over plan changes.

## ADR-012: Scope boundary with the PDM (2026-11-19)
- Status: Accepted
- Context: Daniel's PDM handles file states (Initial, Awaiting approval, Rejected, Production, Under change), approval, visibility, check-in/out and document history. Fusion's cloud is what is being worked around.
- Decision: This app only makes drawings that follow the drawing rules and template, gives the editing features, and exports the needed file types. It does not approve, assign revs, track states, hide files or lock them.
- Rejected: building PDM features into the drawing app.
- Supersedes: none
- Reopen if: Daniel asks the app to take over a PDM job.

## ADR-020: Repo scope and split with sr-drawing-pdf (2026-11-19)
- Status: Accepted
- Context: Planning had started to reach into PDM work, and two repos were at risk of doing the same spike.
- Decision: This repo is only the drawing generator. Vault, numbering, approval workflow, check-in/out, rev stamping and fab-floor viewing belong to the separate sparkCAD / PDM app; this repo only exposes clean hooks for it. This repo owns requirements, rules, decisions and the plan. sr-drawing-pdf proves out the editor core (sheet engine, template, title block, BOM table, subset-font PDF output); its results are evidence and that spike is not repeated here.
- Rejected: PDM features here; a second editor-core spike.
- Supersedes: narrows ADR-012 and the spike B wording of ADR-016
- Reopen if: Daniel changes the split.

## ADR-023: License, skills, thumbnail expand (2026-11-19)
- Status: Accepted
- Context: Plan questions Q2, Q3 and Q4.
- Decision: MIT license. Skills are declared in `AGENTS.md`, not committed. "Click a thumbnail to expand" happens in the editor.
- Rejected: committed skill copies; expand in a Fusion palette or in the PDF.
- Supersedes: none
- Reopen if: Spark Robotic needs a different license at hand-over.

## ADR-024: Editing surface is a custom editor, worked as a hybrid (2026-11-22)
- Status: Accepted. Where the editor runs and how views are made are open.
- Context: Spike A showed a native Fusion drawing cannot carry the house style through the API. Spike B showed the handbuilt-cad engine can make the views and sheet from STEP (docs/RESEARCH.md). Daniel chose a custom editor on 2026-11-20 and set how it works on 2026-11-22.
- Decision: Build our own editor, using Fusion's API as a toolbox where it helps. At creation the user picks the style, sheets, sheet size, default views and an auto-dimension scheme, and the app generates most of the drawing: default views placed, automatic dimensions and automatic annotation. The engineer then has full control over everything already on the sheet, and adds sheets and detail views as needed. The editor has built-in agent help or automation for when the engineer wants help while editing.
- Rejected: a native Fusion drawing as the editing surface; fully automatic output with no editing.
- Supersedes: the "Under review" status of ADR-001. Closes spikes A and B of ADR-016; spike C has not been run.
- Reopen if: the editor slice shows the editor screen cannot be built at a reasonable cost. Open: a panel inside Fusion or a separate window; views from STEP with the engine (spike B evidence) or another route.

## ADR-032: Data card and output formats (2026-11-23, Daniel's answers of 2026-11-20)
- Status: Accepted. DXF is open.
- Context: Daniel's 2026-11-20 answers were not recorded (workstation-core coordinator-kit: record every answer in its home the same turn).
- Decision: The data card is not the app's job: the PDM makes and keeps it, pulls most data from the imported files, and the user fills in the rest; its history is the PDM's too. File control and locking are the PDM's. The app's lane is the STEP and the drawing, ready for a PDM, with a hand-off modelled on Fusion Manage and SOLIDWORKS PDM. Output: PDF for sure, no DWG. DXF is undecided; Daniel expects it for CNC laser and router cutting.
- Rejected: the app writing the data card (ADR-014, ADR-022).
- Supersedes: the data-card parts of ADR-014 and ADR-022; the "PDF and DXF" export of ADR-018 becomes "PDF; DXF open".
- Reopen if: the PDM needs the app to write a card.

## ADR-036: Thumbnails may live outside the drawing (2026-11-23, Daniel's answer of 2026-11-22)
- Status: Accepted. Thumbnail source is open (H25).
- Context: Daniel: thumbnails can live in a separate external BOM file; they are not required on the drawing sheet.
- Decision: BOM thumbnails go in an external BOM file; the drawing's own BOM (ADR-029) does not need them. F3D tested at 45 of 45 parts, about 0.5 s each, on the reference assembly.
- Rejected: thumbnails required on the drawing sheet.
- Supersedes: the "on the drawing" reading of ADR-003.
- Reopen if: Daniel wants thumbnails on the sheet.

## ADR-042: Render-test inputs, Fusion host, tangent "partial", anti-aliasing (2026-11-23, Daniel)
- Status: Accepted
- Context: Render tests (ADR-040) needed models, a Fusion host, and the meaning of "partial" tangent edges (H35-H38, H40).
- Decision: Test models come from Daniel's Spark hub: filament cabinet, RTR, AOI, PDM, fuse boxes and the fuel hanger (H35c). Tests and exports run in local desktop Fusion, the way engineers will use the app (H36a). "Partial" tangent edges hide the start and end segments of each tangent edge, as SOLIDWORKS "Hide ends" does (H37, from SOLIDWORKS help "Tangent Edge Display Overview"). FAST DRAFT is row 5: mesh creases plus silhouettes (H38a). The render tests include the anti-aliasing fixes: mesh made finer as the view scale grows, true arcs and circles, and supersampled PNG and thumbnail output (H40a).
- Rejected: Fusion Compute for tests (the workstation root guide prefers it in general; this repo's use is desktop); a thin phantom-font style as "partial" (that is SOLIDWORKS "Use font").
- Supersedes: refines ADR-040 (what "partial" draws).
- Reopen if: engineers use the app with no window, or "Hide ends" looks wrong in tests.

## ADR-043: Keep the data card draft as reference (2026-11-23, Daniel, H39)
- Status: Accepted
- Context: ADR-032 moved the data card to the PDM, so this repo no longer uses `docs/DATA-CARD.md`. Where it should go was open (H39).
- Decision: Keep `docs/DATA-CARD.md` in this repo with its superseded banner, as reference for any repo that wants it. Nothing in this repo writes or reads it.
- Rejected: deleting it; moving it to another repo now.
- Supersedes: none; refines ADR-032.
- Reopen if: another repo takes ownership of the data card.

## ADR-051: A drawing that takes over 2 minutes fails (2026-11-24, Daniel)
- Status: Accepted
- Context: UHQ timed out or ran 6-20 minutes on large assemblies (docs/RESEARCH.md, "All render tests compared"). Daniel: any size model must become an engineering drawing; size is never the reason, the method or the code is.
- Decision: Any render mode that takes longer than 2 minutes from the STEP file to finished views on any test model is an automatic fail. Speed work uses the whole PC (all CPU cores, the GPU), not one core. The XQ method (exact B-rep edges, visibility from a GPU depth buffer, `research/render-tests/xq_render.py`) is the first method that meets this on all 16 models.
- Rejected: per-view timeouts that leave views empty; judging speed with the STEP read left out.
- Supersedes: the 600 s per-view UHQ timeout of ADR-049, as a pass mark.
- Reopen if: none.

## ADR-054: Fusion Desktop app lock is back (2026-11-25, Daniel, B3a)
- Status: Accepted
- Context: AGENTS.md said the Fusion lock was retired (2026-11-22), but the workstation session hook now adds a
  `fusion-desktop` app lock, separate from the harness.design lock.
- Decision: Use the workstation `fusion-desktop` lock before a script run in the Fusion app or driving the app
  (acquire, check in every 10 min, release). Fusion Compute and Fusion Data MCP need no lock.
- Rejected: keeping the lock retired in this repo (B3b).
- Supersedes: the 2026-11-22 "Fusion lock retired" line in AGENTS.md.
- Reopen if: the workstation drops the lock.

## ADR-055: Act on the one real choice (2026-11-25, Daniel)
- Status: Accepted
- Context: Daniel: no reason to ask everything.
- Decision: When only one choice really moves the project forward, the agent takes its recommendation and reports it.
  Questions are asked only for real trade-offs, listed by ID only (never numbered).
- Rejected: asking every decision.
- Supersedes: none; works with the question-ID rule in AGENTS.md.
- Reopen if: none.

## ADR-056: Drawings and maker files (2026-11-25, Daniel)
- Status: Accepted
- Context: Spark Robotic cuts DXF on CNC laser, plasma and router tables, runs .nc files (CNC machine G-code) and prints from sliced G-code files. ADR-032 left DXF open.
- Decision:
  - Every item we make gets a drawing by default, for reference and to check the made part against.
  - "Maker files" are any files used to make or fabricate a part: DXF, .nc, G-code, sliced files, and so on.
  - Not every item needs every file: the user picks the outputs for each item when generating.
  - DXF is an output (closes ADR-032's open DXF point).
  - Only drawings are editable. Maker files made by other software (sliced G-code, most .nc) are brought into sparkCAD paired with their item and controlled the same as drawings, because they make parts. An ID or fingerprint binds each maker file to its item and rev, so they always match and always change together.
  - A drawing can be reopened and edited after export; the user never has to remake it from scratch (Daniel's main concern; how is open, C7).
- Rejected: maker files kept outside the vault; every item forced to carry every file type.
- Supersedes: the open DXF point of ADR-032.
- Reopen if: none.

## ADR-057: Assemblies link their parts in the vault (2026-11-25, Daniel)
- Status: Accepted
- Context: Daniel wants to find every part inside an assembly, and every assembly a part is used in.
- Decision:
  - The hand-over JSON carries the assembly's BOM items, so every custom part and sub-assembly we make is linked to each assembly that uses it.
  - Every custom part and sub-assembly in an assembly, and the custom parts inside those sub-assemblies, has its own drawing and paired maker files in the vault.
  - The vault answers two queries: "contains" (what is in this assembly) and "where used" (which assemblies use this part).
- Rejected: links kept only on the drawing's parts list.
- Supersedes: none; works with ADR-029 (BOM from sr-export's bom.json) and ADR-032 (the vault keeps the record).
- Reopen if: none.

## ADR-060: Maker-file pairing and binding (2026-11-25, Daniel, C9a, C4a)
- Status: Accepted
- Context: Maker files must always match their item's rev (ADR-056).
- Decision: Outside maker files are paired in the drawing tool's "Save to vault" window or later in the vault, same rules. Every drawing and maker file records the sha256 fingerprint of the STEP it was made from; G-code and .nc get a stamp comment line (number, rev, fingerprint), DXF a text note.
- Rejected: fingerprint in the JSON only; vault-only pairing.
- Supersedes: none.
- Reopen if: a machine controller rejects the stamp line.

## ADR-061: Child revs and the release check (2026-11-25, Daniel, C5a, C6a)
- Status: Accepted
- Context: Assemblies must not release with stale or missing child documents (ADR-057).
- Decision: A new child rev flags each parent "review needed", never an automatic parent rev. An assembly cannot release until every custom child, all the way down, has its drawing and needed maker files with matching fingerprints.
- Rejected: parent follows the latest child; warn only.
- Supersedes: none.
- Reopen if: none.

## ADR-065: One repo; sr-drawing-pdf joined here; Claude owns the engine (2026-11-27, Daniel, E1a)
- Status: Accepted
- Context: Rules lived in sr-drawing-pack and code in sr-drawing-pdf, and the split kept drifting. Daniel handed both repos to Claude.
- Decision: sr-drawing-pdf is merged into this repo with its full git history (main at 780ea75): `SRDrawing/`, `tests/`, `tools/`, `dev/`, `pull.cmd` at the root; its docs under `docs/engine/`; its agent rules folded into AGENTS.md and `.claude/rules/drawing-engine.md`. sr-drawing-pdf is archived, read-only. Claude owns engine and editor work (was Grok). The work-PC Fusion add-in junction is re-pointed at this repo's `SRDrawing/` folder (later renamed from `SRDrawingPDF/`, ADR-070).
- Rejected: moving these docs into sr-drawing-pdf (E1b); keeping two repos (E1c).
- Supersedes: the "who owns what" split in ADR-020 (sr-drawing-pdf as evidence-only spike).
- Reopen if: none.

## ADR-070: Add-in named SR Drawing (2026-11-30, Daniel)
- Status: Accepted
- Context: Daniel wanted a better name than SR Drawing PDF after the engine moved into this repo.
- Decision: The Fusion add-in is named **SR Drawing**. The add-in folder, module and AddIns junction are `SRDrawing`. The main toolbar command is `srDrawingCmd`, shown as "SR Drawing". Settings live in `%APPDATA%\SRDrawing`. The GitHub repo stays `sr-drawing-pack`.
- Rejected: keeping the SR Drawing PDF / SRDrawingPDF name.
- Supersedes: the `SRDrawingPDF` junction and display name in ADR-065.
- Reopen if: none.

## ADR-079: The vault is built into the IAP SparkCAD module (2026-12-02, Daniel, K5, N3a, N1a)
- Status: Accepted
- Context: The vault was planned as a hard fork of EasyPDM (ADR-063, EasyPDM V-019). Daniel wants the part users reach
  from the Internal Apps Platform dashboard to live in the SparkCAD module he started, next to SparkPDM.
- Decision:
  - The vault (storage, part-number counter, states, check-out and check-in, approvals, PDF stamp, history) is built in
    the IAP SparkCAD module, reusing SparkPDM's workflow. EasyPDM and its SPEC V1 to V8 are reference designs only.
  - It runs on the IAP staging server (the clone's deploy steps), then production (K5).
  - The SR Drawing add-in stays in this repo, installed on each PC, and Save to vault posts to SparkCAD.
  - Two working repos (N1a): this repo for the add-in, engine and editor; the IAP repo for SparkCAD (`dev` is its trunk; work lands through its integration branch
    `feat/claude/sparkcad`, ADR-113 note).
    Until Daniel has push access to the IAP repo, that work is committed on a local branch in a separate git worktree
    of the work PC clone, cut from origin/dev, never pushed; pushed and PR'd into dev when access arrives.
- Rejected: the EasyPDM fork as the vault (ADR-063); a separate server for the vault.
- Supersedes: ADR-063. The vault client (`srdp_lifecycle/vault_client.py`) is re-pointed when SparkCAD has its API.
- Reopen if: none.

## ADR-080: Test set and render log for every engine change (2026-12-02, Daniel)
- Status: Accepted
- Context: Daniel judges drawings by eye and wants proof, not claims, on large real models, with every method written
  down so mistakes are caught and not repeated.
- Decision: Every engine or editor change is tested on three models from the SparkleBots hub: one part, one small
  assembly (FH-200 fuel hanger) and one large assembly of 3 or more sheets (the AOI enclosure, Daniel's pick). Each run
  shows every display mode side by side, and checks BOM links to every component, balloons, note flags (leader on the right thing, number
  matching a note on the same sheet, ADR-098), the rev table and rev marks, and the title block fields. Each run is written into `docs/RENDER-LOG.md` (model,
  engine path, every setting, code version, machine, time, result, defects).
- Rejected: one small test model; renders without a written record.
- Supersedes: none.
- Reopen if: none.

## ADR-085: First generation makes the whole assembly package, exploded install steps included (2026-12-02, Daniel, N6)
- Status: Accepted. The first generation adds an exploded view by itself since ADR-201; the numbered install steps are not built.
  Spec below; the engine work is in BACKLOG.
- Context: Daniel: the handbuilt-cad drawing engine's output as a whole (its rules and packages such as
  CPDM-ENC-100-F1, ST185-FB-100L, CPDM-JIG-100) is about 95% of the final product he wants. In handbuilt-cad the install steps (which parts move, how far, the step titles) were written by hand, by the
  agent, in each job spec (`asm.exploded_shapes`, `add_stage_sheets`); the engine only draws them. Daniel (N6): use that
  approach, but SR Drawing must find a likely assembly order itself and offer the whole package when the drawing is made,
  everything editable after.
- Decision: At drawing creation the engineer can tick "Exploded install steps" (on by default for assemblies). The engine
  then builds, with no AI needed, in this order:
  1. Sheet 1: an assembled trimetric (or isometric) view, plus the BOM (split onto sheet 2 when it runs out of room),
     plus front, top and right views in third angle when they fit there at a readable sheet scale; else they go on
     sheet 2. Sheet 1 balloons only the primary (large, outside) parts; no balloon-every-item.
  2. An assembly plan found from the STEP: a base part (the largest one most others touch), a contact graph, and a
     removal direction per part (the first of the six axis directions, or a screw's own axis, that slides it out without
     hitting anything). Installing is the reverse of taking apart. A finished sub-assembly is one unit (ADR-034).
     Screws, washers and nuts install in the step of the part they hold. Fusion joint axes, when the add-in can read
     them, override the guessed directions.
  3. Install steps, as few as possible so that every BOM item is ballooned at least once and shows where it goes:
     parts not yet installed are hidden, new parts are pulled out along their removal direction with dotted trail
     lines back to their place, up to 4 steps per sheet (2 x 2, as handbuilt-cad), each at a readable scale, in
     assembly order, with a step title and a one-line note made from the plan ("Install 4 x M3 x 8 into the standoffs").
  4. Balloons only on visible parts, leader tip on that part's own visible line (handbuilt-cad DRAWING-RULES 24). A
     small part (screw, washer, nut, o-ring, gasket) gets one balloon per sheet, mostly on the exploded steps.
  5. A section or detail view where a fit is hidden inside (an o-ring groove, a press fit), cut through that feature.
- The plan is saved in the drawing file as data (steps, parts, directions, distances, titles, notes). The engineer can
  edit it in the editor (move a part to another step, change a direction or distance, retitle, delete or add a step),
  move views between sheets, and regenerate one step. An engineer's Claude can edit the same plan through a repo skill
  and regenerate it; the result is the same every time for the same plan, so it is repeatable and goes to the vault
  like any other drawing.
- Rejected: steps written by hand only (slow, the handbuilt-cad way); an AI-only step finder (not repeatable, not
  available to every user offline); one exploded view for the whole assembly (hidden parts get no balloon).
- Supersedes: the drawing-engine rule "Never add a detail view on its own; only suggest one" for the first generation
  (the engineer can still delete it). ADR-062's single explode stays the editor's manual tool.
- Reopen if: the plan finder gets the order wrong on more than a few parts of AOI or RTR V2.

## ADR-086: Every part we make gets its own drawing (2026-12-02, Daniel, N7)
- Status: Accepted.
- Context: Daniel's N6 note: in-house parts "will also have a pdf drawing and step file saved in the vault, with
  additional paired files linked as needed: nc files (for cnc parts), dxf (for laser cut, cnc router, or plasma table
  cut parts), gcode/sliced file for 3d printed parts". K2 (Dec 1) and handbuilt-cad DRAWING-RULES 40 said assembly
  drawings only. This repo's SPEC already said "Every assembly and machined part gets a drawing".
- Decision: Every made part (machined, cut, printed, modified bought part) gets a part drawing: views, dimensions,
  hole and thread callouts, title block, rev table; plus its STEP and maker files, all under one part number and rev
  (J5). Bought (off-the-shelf) parts get no drawing (J7).
- Rejected: assembly drawings only (K2, handbuilt-cad rule 40, which stays as written for Daniel's personal models).
- Supersedes: K2 for SparkCAD.
- Reopen if: none.

## ADR-094: The IAP server may call Claude for drawing help, locked down, staging first (2026-12-06, Daniel, P19a)
- Status: Accepted
- Context: Dan wants Claude in the drawing process: a server job makes most of each drawing, then chat edits for what
  the editor cannot do yet (project REQ 2026-12-06). The IAP already runs Claude for Electrical Inventory quotes in
  locked containers on the IAP server, with a company key set by a Platform Admin and drafts a person promotes.
- Decision: the SparkCAD drawing job and the editor's chat edits may call Claude from the IAP server, using that same
  locked setup (company key in the app, egress gateway, no direct client calls, a person accepts every change). Chat
  edits go through a fixed list of edit commands and the drawing rules checker. Staging first; production only after
  staging testing is finished (P5a). The key is its own admin setting for SparkCAD, swappable without code changes.
  - Until the company has an Anthropic API account, the key is Daniel's own Console API key, on staging only.
  - Release gate (Daniel, 2026-12-06): no drawing-AI release to main or production while the key is Daniel's
    personal one; it is removed from the setting (and revoked in his Console) and replaced by a company key first.
- Rejected: calls from the engineer's PC or browser with a personal key; free-form edits outside the command list.
- Supersedes: none (answers P19).
- Reopen if: the company changes its AI or data policy, or the Electrical Inventory setup changes.

## ADR-102: The IAP sparkCAD vault stays the one vault; EasyPDM's tests and code are reused where they help (2026-12-08, Daniel, S6a)
- Status: Accepted
- Context: ADR-079 (N3a) put the vault in IAP sparkCAD. EasyPDM V-021 (2026-12-04) then said the fork "is not
  reference only" and left open how it joins the IAP (merge plan P1 and P2, docs/RESEARCH.md 2026-12-04). Since then
  the IAP built the workflow, approvals and part types on staging (migrations 0204 to 0207).
- Decision: the IAP sparkCAD vault is the one vault, with one part-number counter (J2a). EasyPDM is not run as a
  second service. Its code is used where it helps: the `EasyPDM.Api.Tests` cases become the checklist for the IAP's
  SQL and unit tests, and pieces are ported to the IAP stack as needed. The fork is archived once nothing more is
  taken from it. This repo's vault client talks only to sparkCAD (ADR-079).
- Rejected: EasyPDM as its own service behind the IAP (S6b); EasyPDM's code moved into the IAP repo as a reference
  folder (S6c).
- Supersedes: answers merge plan P1 (route B) and P2 (docs/RESEARCH.md 2026-12-04). EasyPDM records the same answer
  as V-022, closing V-021's open question.
- Reopen if: none.

## ADR-103: The drawing editor stays a desktop app on each PC; the IAP server runs the same engine only for unattended jobs (2026-12-08, Daniel, S3a)
- Status: Accepted. Not built: the server's engine jobs (IAP's worker). Built since: the version check and pinned
  release (ADR-115), check-out as Open from vault (ADR-112).
- Context: The merge report (2026-12-08) first proposed moving the editor to the IAP server as a sparkCAD page.
  Daniel asked whether a desktop app would be faster and more powerful. Evidence (docs/RESEARCH.md, project render
  log): making views is mostly processor work (STEP read, mesh, edge tracing); the graphics card speeds only the
  hidden-line pictures, about 20% on the AOI view step; editing redraws flat 2D lines, which any window does at once.
  The editor already opens as its own window (ADR-076), runs the engine on the PC and works offline. Claude chat
  edits and the release re-export must run on the server (ADR-094, ADR-082).
- Decision:
  - The drawing editor stays a desktop app on each engineer PC, on the PC's own processor and graphics card, with
    SR Drawing's own Python (ADR-092).
  - The vault links it: check-out sends the `.srdrawing` to the PC editor; check-in stores the new version through
    Save to vault (SPEC steps 6 and 9, vault V7).
  - The IAP server runs a pinned release of the same engine only for jobs nobody sits at: the release re-export
    with rev and initials filled (ADR-082, Q5a), Claude chat edits through the fixed command list (ADR-094), and
    redraws when a model changes. Their results come back to the engineer as a new version to review.
  - One engine, two hosts: the server and every PC run the same engine release. The add-in checks its version
    against the server's before Save to vault and asks for an update (`pull.cmd`) when they differ.
  - How a checked-out drawing reaches the editor (an "Open from vault" action, a file association or another way) is
    a new user-facing control: it needs Daniel's OK by name before it is built (ADR-072, SPEC step 9).
- Rejected: every editing session on the server with a sparkCAD editor page (S3b: slower to build, network-bound,
  shared processor); PC only with no engine on the server (S3c: no Claude chat edits or release re-export there).
- Supersedes: none. Narrows ADR-094's "server drawing job" to the unattended jobs above.
- Reopen if: engineers need to edit drawings from a PC without Fusion and SR Drawing, or the server's processor
  proves faster than the PCs for view making.

## ADR-104: sr-drawing-pack stays its own repo and moves to the Spark-Robotic organization as private at the release gate (2026-12-08, Daniel, S5a)
- Status: Accepted. Not done: the transfer (waits for the release gate).
- Context: The drawing engine is company work kept in a public repo under Daniel's personal GitHub account
  (living-relation; LICENSE holder until hand-over, J1b). The add-in must stay a light clone each PC can load
  (ADR-103), so folding it into the IAP monorepo does not fit. The release gate already holds the API key swap
  (ADR-094).
- Decision: this repo stays its own repo (N1a). At the release gate (before anything SparkCAD goes to production),
  it is transferred from living-relation to the Spark-Robotic GitHub organization and made private, and the
  LICENSE holder is updated. Until then the public-repo rules in AGENTS.md stand (no secrets, machine paths, vendor
  CAD files or the company logo).
- Rejected: staying public under living-relation (S5b); folding the code into the IAP repo (S5c).
- Supersedes: none.
- Reopen if: the transfer would cut cloud agent access that the work still needs; then set up that access first.

## ADR-106: Every repo in the SparkCAD system becomes Spark-Robotic owned at release (2026-12-08, Daniel)
- Status: Accepted (rule). Not done: transfers wait for the release gate.
- Context: Daniel, 2026-12-08: "each will have to be spark robotic owned repos when it's time."
- Decision: at the release gate every repo this system ships from is owned by the Spark-Robotic GitHub organization:
  this repo (ADR-104), the IAP (already there) and the EasyPDM fork if any part of it is still kept (V-022 plans to
  archive it). Checked on the release checklist with the API key swap (ADR-094).
- Rejected: leaving any shipping repo under a personal account.
- Supersedes: none; widens ADR-104 to every repo.
- Reopen if: a repo is only a public upstream the system reads from and never ships.

## ADR-113: This repo uses integration-branch mode (2026-12-08, Daniel, T5a)
- Status: Accepted. Daniel's card answer T5a, 2026-12-08, after more merge conflicts between parallel PRs: "Can we
  do less merges, more commits into a single PR to reduce the number of merge and branches i have to delete?".
  The two modes are workstation-core decision D-2026-12-08-branch-modes.
- Decision: one long-lived integration branch, `feat/claude/drawing-pack` (named like IAP's `feat/claude/sparkcad`),
  holds all work. One batched PR from it into `main` stays open; workers add commits to it instead of opening their
  own branches. It merges when a batch is ready and CI is green, with a merge commit; the branch is never deleted
  and is refreshed from `main` right after each merge. Saved in `repo-profile.json` (`branch_mode`).
- First use: the first worker after this merges creates the branch from `main` and opens the batched PR. A PR
  already open on its own branch when this merges finishes as it is.
- Not chosen: short-lived branches (one PR per change), which kept conflicting when several threads worked at once.
- Reopen if: a batch gets too big to review, or two lines of work need separate releases.

## ADR-133: The Fusion Desktop app lock now lives in handbuilt-cad (2026-12-12, Daniel; first written 2026-12-10 in an unpushed workstation-core 7759ae2 refresh)
- Status: Accepted
- Context: ADR-054 points at the workstation `fusion-desktop` lock and AGENTS.md at workstation
  `instructions/projects-AGENTS.md` section 5. Workstation D-2026-12-09-app-locks-moved-out moved both app locks
  (Fusion Desktop, harness.design) to the handbuilt-cad plugin and dropped that section. The 12-10 refresh that
  recorded this (then numbered ADR-118) was never pushed; the work-PC cleanup on 2026-12-12 found it (Daniel's pick:
  keep what newer workstation-core installs do not cover, drop the rest).
- Decision: The ADR-054 rule is unchanged (take `fusion-desktop` before a script run in the Fusion app or driving the
  app, check in every 10 min, release when done). Only its home moves: handbuilt-cad `CAD-RULES.md` "App locks",
  tool `tools/app-lock/app-lock.ps1`. AGENTS.md also gets the two question rules from that refresh (the ⭐ marker,
  clear-winner picks), which the later 6da010d install did not carry into AGENTS.md.
- Rejected: keeping the dead workstation pointer.
- Supersedes: the lock location in ADR-054 (its rule stays).
- Reopen if: the lock moves again or handbuilt-cad drops it.

## ADR-151: Daniel's 2026-12-18 document-control decisions, as they touch this repo (2026-12-18, Daniel)
- Status: Accepted (recorded from Daniel's "iap" channel account of 2026-12-17/18; the full list and the IAP side
  live in the IAP repo's sparkCAD DECISIONS). Nothing in the engine changes with this ADR; it records what binds us.
- Context: Daniel settled how Spark PDM and SparkCAD control documents (doc control + change SOP, the PDM file-control
  SOP merged into it). Most of it is vault work in the IAP. These points touch the drawing engine, the add-ins or how
  we test them.
- Decision:
  - **Engine on engineers' PCs only.** The drawing engine and editor install on engineers' PCs; the IAP server runs
    the pinned engine only for unattended jobs. Confirms ADR-103; no change.
  - **Who approves.** Only engineers and app admins approve; there is no operator role. In SparkCAD the Engineer
    approves, and engineer self-approval (small shop) is planned but not built: today only a platform admin
    self-approves, so the Fusion-button test approves with Daniel's own (admin) login. Spark PDM keeps its as-built
    roles (Write access never approves its own files; Document Controller and admin may; Daniel's correction later on
    2026-12-18). Approval stays a vault job (ADR-012).
  - **Nests and NC are outside the vault.** Nests and NC programs are made at the machine from approved DXFs
    (LightBurn or the batch's own nesting program) and are never vaulted or approved. Fits ADR-127 (our engine writes
    no DXF; shop DXF is Fusion's own export).
  - **Doc numbers.** The vault gives every document a Spark number at upload; a customer number is kept only as a
    second number. Fits ADR-019 (the PDM issues numbers).
  - **Customer drawings and models go to SparkCAD**, customer documents to Spark PDM. The SparkCAD customer path
    (part-number alias P8a, title-block scan, new-rev detection, drawing-only release) is backlog, not started.
  - **Changes may start without an ECR** (one should usually follow).
  - **Files leave only to customers**, never vendors; vault files are never edited and re-uploaded as they are; control
    ends when a file leaves the vault.
- C3 rev letters, open when this was written, was decided the same day: ADR-152.
- Supersedes: none.
- Reopen if: Daniel's IAP decision record for customer provided documents changes any point above.

## ADR-157: This repo is renamed from sr-drawing-pack to sr-tools (2026-12-21, Daniel)
- Status: Accepted. GitHub renamed 2026-12-21; the old address redirects. Work PC folder and notes folder renamed the same day.
- Context: the repo holds the whole SR Tools package (ADR-138), not only drawings. Daniel, 2026-12-21: "I would rather
  change the repo name sooner because it helps me remember what we have changed."
- Decision: the GitHub repo, its clone folder on each PC and its notes-store folder are named `sr-tools`.
- Kept: older ADRs, archives and research keep the old name as history. The engine release files
  (`sr-drawing-engine-*`), the STEP cache folder, `SRDP_ROOT` and the integration branch `feat/claude/drawing-pack`
  keep their names; renaming them would break pins or open work for no gain.
- Never create a new repo named `sr-drawing-pack` under the same owner: that ends GitHub's redirect from the old name.
- Rejected: waiting for the move to the Spark-Robotic organization (ADR-104). That move still stands, under the new name.
- Supersedes: only the repo name in earlier ADRs.

## ADR-171: GitHub blocks a merge into main until the checks pass (2026-12-22, Daniel, Y8a)
- Status: Accepted. Set on GitHub as the ruleset `main needs green checks`; the scan is `.github/workflows/secret-scan.yml`.
- Context: the checks ran on every pull request, but GitHub still allowed a merge with a failed one, and nothing scanned for
  leaked passwords or keys.
- Decision:
  - `main` takes a change only through a pull request with these jobs green: `checks`, `windows-depth-window`, `gate`,
    `fresh`, `scan`. Nobody is exempt, admins included.
  - Not on `feat/claude/drawing-pack`: agents push merges of `main` straight to it (ADR-113).
  - Renaming or removing one of these jobs needs the ruleset changed first, or every pull request into `main` stays blocked.
  - `check` is not required: two workflows use that job name, so GitHub cannot tell them apart.
- Rejected: requiring a branch to be up to date with `main` (the agents' merge guard already does that).
- Reopen if: a required job is renamed, or a needed merge gets stuck.

## ADR-211: SR Tools keeps the Fusion preferences sparkCAD needs, on every connection (2026-12-22, Daniel in words; cards K7a, K8a)
- Context: Daniel: the add-in must apply the required settings "no matter what", for a new user or another PC, "only overwrite
  those settings", and "double check every time it connects to SR tools", because "fusion randomly loses settings all the time,
  like after an update". "You have to allow modification of fusion settings for everything else unrelated." The required values are
  his own: "auto save on close" disabled, "default type is set to part or assembly, and i do not use hybrid by default", "all
  internal parts are saved as external files", and his reference and timeline settings. Fusion already carries a user's preferences
  to every PC they sign in to (Autodesk help, "Work with Fusion preferences"), so no copy of anyone's file is kept (no backups).
- Decision:
  - One required set lives in the add-in (`srdp_lifecycle/fusion_settings.py`). At Fusion start, at every SR Drawing click and each
    time a model comes to the front, SR Tools sets each one that is wrong, reads it back from Fusion, and counts it as done only when
    Fusion returns an accepted value.
  - The set: Default design type is never Hybrid (Hybrid becomes Part; Part, Assembly and the electronics types are left alone);
    Automatic save on close = off; Default Edit-in-Place behavior = Associative (Fusion's default and Daniel's value).
  - A put-back is said once per Fusion session, with the note that nothing else was touched. A preference Fusion does not take, or
    an older Fusion that does not have it, is said once per session with where to set it by hand; it is tried again on every connection.
    (Changed by ADR-213: nothing is said; a preference that is not in place stops Save to vault instead.)
  - No other preference is ever written, the Preferences window is never locked, and no preferences file is restored.
- Not yet enforced (Daniel's values, read from his preferences file on the work PC, written 2026-12-22 16:20 ET): "Assembly
  reference type" = `Legacy` (read as Timeline-based context), "In Hybrid designs create new components as" = `1` (External by his
  words), "New in-place component relationship behavior" = `CreateAutomatically`. Autodesk's API lists none of them. Fusion keeps
  that file in memory, rewrites it and syncs it to the Autodesk account with a checksum; a write under a running Fusion is lost and
  a bad write can reset every preference, so writing it was not built. Default Modeling Mode (the timeline) has an API property, but
  his file does not record it (Fusion's default), so its value waits for a read in Fusion.
- Open conflict, told to Daniel, not changed: with Associative edits and the Timeline-based context, an in-place edit that
  references a neighbor adds a feature to the assembly and reserves it, so a part's own check-out is not enough for it (H4a).
- Limit: built from Autodesk's API help and tested with stand-ins, not yet in Fusion. That `isAllowReferencesDuringEditInPlace` is the
  "Default Edit-in-Place behavior" preference is read from its description, not tried.
- Why the preferences get lost (found 2026-12-23 in Fusion's logs on the work PC): a Fusion session in the cloud, started for an
  agent, puts a nearly empty preferences file (1,956 bytes) in the engineer's Autodesk account. The next Fusion start on a PC takes
  the account's file when it is newer than the last one that PC recorded, and the full one (155 KB) is gone. Proven for one file, the other
  losses fit. No Fusion update and nothing in SR Tools did it. So: no cloud Fusion session under an engineer's account. The
  full file, written back with Fusion closed, held over two starts and was uploaded; SR Tools' three preferences were right after it.
- Tests: `tests/test_fusion_settings.py`.
- Reopen if: the live test shows a preference does not hold, or Autodesk opens the missing preferences to add-ins.

## ADR-250: Publish engine v0.2.2 (2026-12-23, Daniel; answers O9, continues ADR-242)
- Context: a server's install check refused v0.2.1, so it can't draw sheets like the editor yet. A tag makes a public GitHub release, which
  is hard to take back, and each one needs Daniel's yes. The yes for v0.2.1 did not cover v0.2.2.
- Decision: Daniel chose "a) Yes, publish it" on card O9. The annotated tag `v0.2.2` goes on `e310b72`, the release commit in main.
- Limits: on an assembly drawing a small hole with a cut thread (M6 at 1:2.5 or smaller) prints without its solid circle and center
  mark; v0.2.1 is worse there. The fix is in the next version. It still ships the old 3D explode window.
- Rule: every later engine release asks Daniel again, by its version.

## ADR-284: The workstation and CAD tools keep themselves up to date here (2026-12-24, Daniel, A6a)
- Context: both plugins got an on/off switch per repo, off until the owner chooses. Asked once for this repo, the owner picked "On for both".
- Decision: `auto_update` is `on` for workstation-core (`repo-profile.json`) and for handbuilt-cad (`.handbuilt-cad.json`).
  Their files in this repo, including our copy of the drawing template, are brought up to date without a question, always by pull request with every check passed.
- Covers this repo's own files only. A PC's setup has its own switch in both plugins, off by default and asked once per PC; this answer is not a yes for it, and nothing was changed on a PC.
  (Corrected 2026-12-24: the question had mixed the two, and both plugins now keep them apart, handbuilt-cad PR 221 and workstation PR 276.)
- Rejected: off for one or both (the owner's pick).
- Reopen if: the owner says "turn automatic updates off", for either one.

## ADR-301: SR Drawing shows what is in the model and assumes nothing (2026-12-24, Daniel in words; changes ADR-166, ADR-221; the wording rule is his of the same day)
- Context, the owner's words: "Everything should come from the model if it's not in the model don't draw it don't annotate it don't guess." and "Always keep an eye out for these assumptions." On words:
  "let's not call it name we should refer to it as description. The only time name should be mentioned [...] is when talking about a file name".
- Decision:
  - The standing rule: SR Drawing shows what is in the model. It never assumes a tolerance, a size, a hole's use or anything else the engineer decides. What isn't in the model isn't drawn, or the engineer types it.
  - The process stays a suggestion in the picker, marked as one (E8a), but nothing prints until the engineer presses Use these. Until then the tolerance block has no rows: it prints
    TOLERANCES: NOT SET, PROCESS NOT PICKED, on a PDF too. Checks says so, and Save to vault stops. The general rows would be a tolerance nobody chose.
    This is about a part. An assembly is made by no one process, so it keeps handbuilt-cad's general block (DRAWING-RULES 58, ADR-208). A process written in the part's description counts as chosen: the engineer wrote it.
  - SR Export's hole callout for a tapped hole gives the size the hole is modeled at, not the thread table's drill. The table's drill stays in the data file under its own field, with its source.
  - Words on screen: a part has a part number and a description; "name" only for a file name. Code names and saved data keep theirs.
- Rejected: dropping the suggestion (the owner chose it, E8a); treating a process in the file name or the material as chosen.
- Tests: `tests/test_part_guess_and_browse.py`, `tests/addins/srexport/test_sidecar.py`.
- Reopen if: the owner asks for it. handbuilt-cad's own rules of the same day are copied by ADR-313.

## ADR-334: The owner's rules for the vault that the add-in has to fit (2026-12-26, Daniel in words, 2026-12-22 to 2026-12-25; changes ADR-303, ADR-311)
- Context: these rules shape what SR Tools may offer. Most of the work is in the vault (the platform repo); they stand here so nobody builds or asks against them. Until now they were only in the project's notes and chat.
- Decision:
  - **Spark PDM is the model for sparkCAD.** "The visibility is the same the approval visibility is the same obsoletting and rollbacks are the same prior revisions are the same", and "If anything in sparkcad works differently than that it's
    wrong". When something about them is unclear, look at how Spark PDM does it; don't ask.
  - **Who sees which version** (2026-12-25). Anyone with access can always open a file; nobody is kept out. Which version they get goes by their rights:
    - Not under change: there is one version, the approved one, for everybody.
    - Under change, read only access: the last approved version, and no sign that it is under change or checked out.
    - Under change, write access (every engineer): the last checked-in version and no other, so they can work together before approval and approve what they see. They also see that it is under change and who has it checked out.
    - Checked out: only the person who has it sees their edits since the check-out; these are on their PC until they check in. Quick check-in puts them in the vault and keeps the check-out.
    - Nothing is "waiting" before it is submitted.
  - **sparkCAD is the viewer, SR Tools the editor.** "Sr tools shouldn't allow any avenues for viewing files outside of what the vault already allows." sparkCAD decides which version opens; SR Tools offers no choice of its own.
  - **No change without the check-out.** The file, the data card, a tag, anything about the item: only the person who has it checked out can change it. Opened without it, or opened and not edited, nothing is offered for the vault.
  - **Submit.** Only the person who submitted can cancel the request; every other approver approves or rejects.
  - **Delete before the first approval.** A new listing or file can be deleted by the person who created it or a dev admin, checked in or out. After one approval never again: then it is only marked obsolete.
  - **Old revs are out of reach.** "old revs shouldn't be reached by anybody unless it gets roll back". Open from vault never offers one.
  - **Every file of a part has the same rev.** When the model changes, all of its files are made again; a part whose files have different revs can't be approved.
  - **A part's list of required files is fixed**, and nothing is approved while one is missing. A part that is to be made another way (printed, then machined) is a new part with a new number, not a new rev. So "it needed a DXF and now it doesn't"
    never happens; build nothing for it.
  - **No 3MF is made from the model:** one 3MF holds all parts of a batch and changes with every batch, so it can't be controlled.
  - **A copy that still has a vault part number can't be saved to the vault** ("simply because it's the same part number"), unless that person has the item checked out: then it is a normal save. A new part made from an old one has a
    changed model, a new number and a new description. An unchanged model never gets a second number.
  - **Every Save to vault shows the number and description to confirm.** Model, drawing and every required file carry the same number and description, or nothing is saved.
  - **A file keeps its type.** What the vault hands out is the file that went in, in its own type. A converted copy is only for looking at in the vault. A file name holds the number, the description and maybe the rev, no other words.
  - **"everything requires a model and a drawing at the very least".** The only exception is a customer's drawing added with Add new design in sparkCAD.
  - **Every part starts at Rev A.** A new part with an old drawing at Rev C never happens, so there is no setting for a first rev.
  - **A bought part** needs its own model in the Fusion hub, not in the vault. An SR Fastener needs neither: it is a parts-list row.
  - **Words:** "There's no such thing as slanted holes": it is the face that is angled (ADR-305). Older entries still say slanted; new text and screens don't.
- How SR Tools does it: shop files ADR-335, copies ADR-337, the version Open from vault opens ADR-338, the confirmation at every save ADR-339.
- Shop files: where ADR-056, ADR-060, ADR-086, ADR-087, ADR-116, ADR-127 or ADR-151 names sliced, nested, G-code or NC files as something the vault takes, ADR-311 counts.
- Rejected: leaving them in the notes (the repo is where rules live).
- Reopen if: the owner changes one of them.

## ADR-352: REV in the title block is blank until approval, everywhere; the revision table and the triangles show the next letter (2026-12-26, Daniel; adds to ADR-126, ADR-148)
- Context: Daniel, 5:38 PM ET: "A file which hasn't been approved may not have a revision letter stamped on it. Period." And at 8:25 PM ET, in handbuilt-cad's project: "no rev should appear until after it is approved or at the
  moment of approval. The revlog is allowed to show the next approved Rev because that's also tied to the rav markers that are being put down which you do not want to appear blank because the person editing the drawing in
  Sr drawing needs to keep track of their rev markers."
  The PDF of Save to vault was right already. The editor's check print and the sheet on the screen had the letter in REV before approval.
- Decision:
  - REV is blank on every PDF and on the screen while the drawing is a draft or its rev is not approved, a decimal rev too. sparkCAD stamps it at approval, as before (ADR-126).
  - The row in the revision table and the triangles show the letter all the time; a new drawing says A, Initial before its first save too, BY and DATE blank (seen missing in work Fusion 2026-12-27).
  - The Save to vault window calls its letter "Rev once approved". The sparkCAD strip, the list of Open from vault and the view only words name the approved rev only, none for a part never approved.
- Rejected: leaving the letter out of the row and the triangles too, for sparkCAD to write in at approval. It was built, and taken out before it was used, on Daniel's second message.
- HB: not a drawing rule of handbuilt-cad's: it is about approval in the Spark vault. Daniel said it in that project, for the vault.
- Tests: `tests/test_no_letter_before_approval.py`.
- Reopen if: Daniel says so in words.

## ADR-374: SR Tools sets Fusion's "Assembly reference type" to Timeless on every engineer's PC, and the two other preferences the API does not have (2026-12-27, Daniel in words; changes ADR-211, ADR-213, adds to ADR-219)
- Context: an assembly is saved only by the person who has it checked out, and a part only by the person who has that part checked out (ADR-219, card H4a). "Assembly reference type" decides whether editing a part in place also
  writes into the assembly. Autodesk's help, read 2026-12-26 ("Edit In Place", "Edit In Place preferences", "Edit a design"): a Timeline-based context adds a feature to the assembly's timeline; a Timeless reference does not change
  the assembly. Daniel's own value was Timeline-based (ADR-211, "Open conflict"). Daniel, 2026-12-27: "I don't want edits in referenced files to change external or referenced files so I think the correct choice is timeless" and
  "I require everyone to have these same settings so that it works properly".
- Decision:
  - Timeless joins the preferences SR Tools puts back on every connection and reads back (ADR-211). One that does not hold stops Save to vault and is named there (ADR-213). Nobody has to set it by hand.
  - So do the two other values of ADR-211's "Not yet enforced" list: "In Hybrid designs create new components as" = External, "New in-place component relationship behavior" = Create As-Built Joint Automatically. That list is now empty.
  - Autodesk's API has none of the three. They go through Fusion's own text commands `Options.Get` and `Options.Set` with Fusion's ids and values, read from Daniel's preferences file and Fusion's program files on the work PC
    (2707.1.38, 2026-12-27): `EIPContextType2` = `Virtual` (Timeless; `Legacy` is Timeline-based), `DefaultNewComponentType` = `1`, `NewComponentRelationshipBehavior` = `CreateAutomatically`.
  - The save rule stays ADR-219. Nothing is built for two people working in one assembly: only one person can have it checked out.
- Tried in work Fusion 2707.1.38 with a made-up assembly of two parts, 2026-12-27:
  - Timeline-based became Timeless, was read back, was still there after a restart and shows in the Preferences window; the other two were right already. The first check took 1.2 ms, one that finds all six right about 0.2 ms.
  - A part edited in place, with a sketch tied to the part beside it: the assembly's timeline did not grow and Fusion did not mark the assembly as changed.
  - Save with the assembly in front still writes a new version of both the part and the assembly, as with Timeline-based (ADR-219). Timeless does not change that. What keeps the assembly's file as it was is ADR-219: the
    save is stopped unless the assembly is checked out too, and the message offers to save the part on its own.
- Tried with Timeless the same night (made-up assembly, test server): that stop and that offer work as with Timeline-based. Part checked out, assembly not: only the part gets a new version. Assembly checked out, part not:
  neither does. An assembly opened after its part got a newer version still showed the older part until "get latest", and its file stayed as it was. Not tried: a real, large assembly, and two people at once.
- Limits: the text commands are not documented by Autodesk and can change with an update; then the value cannot be read and Save to vault says so. Autodesk's help: the preference counts for references made after it is set, and
  the Timeless choice is still being rolled out, so a hub without it would be stopped at Save to vault.
- Rejected: a step by hand in the setup (Daniel wants it the same for everyone); writing Fusion's preferences file (Fusion keeps a checksum of it in a second file and syncs it to the account).
- Tests: `tests/test_fusion_settings.py`.
- HB: not a drawing rule.
- Reopen if: Autodesk gives the preferences an API, or a Timeless edit is seen marking an assembly as changed or adding to its timeline.

## ADR-375: One test version, everything built before Daniel's one test, the workflow first (2026-12-26, Daniel in words)
- Status: accepted
- Context: Daniel, 2026-12-26, in the project chat. 11:41 PM ET: "you don't need to be editing the RTR files to this degree this is way out of scope and has
  nothing to do with actually completing the project of PDM". 11:42 PM: "Focus on the goals on the to-do list and see if there's any old stuff you can get off
  of the list so we stop drifting farther away from the goal". 11:49 PM, on whether new drawing rules come after go-live: "We're trying to get this ready to go
  live I haven't even tested it yet that's why we're making these rules so that I can test them and push it live". 11:50 PM: "I want everything to get built
  ... so I can test it once it's built and it's tested on the staging server all that's required for it to go live is for staging to get pushed to production",
  and "I don't even think we're at a formal release number it's still in development". 11:52 PM: the list must be in the repo, as the workstation rules say.
  11:54 PM: "Rather than getting bogged down and mired in the drawing standards themselves how about we focus on the functionality in the workflow overall
  from Fusion to the vault and finishing up the other app module changes I asked for that is priority number one testing it on the staging server in the UI".
  8:44 PM: everything in the vault on the test server is only for testing.
- Decision:
  - The goal: design in Fusion, draw in SR Drawing, save to the vault, submit, approve, working on the live system.
  - The project has one to-do list, the finish list. Its home is the platform repo's GO-LIVE.md; this repo's part is in BACKLOG.md, "Finish list". Work that
    is not on it is not started; a line's state is kept current there. Nothing the project relies on lives only in a chat, a card or a project file.
  - Everything Daniel asked for is built and on the test server before Daniel's one test. New drawing rules are part of that; never plan them for after go-live.
  - Order of work: the workflow from Fusion to the vault and the app changes Daniel asked for, tried in the real screens, come first; drawing standards second.
  - There is no formal SR Tools release until Daniel has tested it and says it is good. Until then it is one test version, joined in batches. Say "test
    version" in everything Daniel reads, never "release N". After a batch check what it changed; one full run from Fusion to approved when everything is in.
  - Nothing on the test server is real: plan nothing to keep, carry over or rebuild what is saved there.
  - No edits to the RTR V2 files. They take their numbers at their first real save.
- Rejected: a full look in work Fusion and a numbered release for every batch (it was done for four batches; it reads as releases Daniel never tested);
  parking the new drawing rules until after go-live.
- HB: not a drawing rule; nothing to copy from or to handbuilt-cad.
- No test: this is how the work is ordered and worded, not what the program does. The checks that hold it are the state lint (a next step in STATE.md) and
  the read of BACKLOG.md's finish list at session start.
- Reopen if: Daniel says so in words.

## ADR-366: Daniel's yes of ADR-284 is the answer each time the workstation files are behind, and this repo's own rule check is the one to follow (2026-12-26, Claude Code, coordinator; changes ADR-284, adds to ADR-349)
- Context: ADR-284 turned `auto_update` on. Both plugins dropped that switch the same day: nothing read the line, and each new version asked one question
  instead. So the files here fell behind and nobody brought them in. Since 2026-12-27 both plugins update without a question again, on Daniel's words "All the updates are supposed to be automatic." The update that came with this entry also brings a general check of the kind ADR-349 already has here.
- Decision:
  - Daniel's answer in ADR-284 is the answer to that question every time, for both plugins: yes. No thread asks him again. The thread that sees the notice tells the coordinator, who starts one
    update, in a small pull request of its own with every check passed.
  - The `auto_update` line is out of `repo-profile.json`; `template_id` there says which version the files match.
  - Two checks now look at new decisions and at the rule files: `.github/pr-closeout-check.py` (shipped, the same in every repo) and `tools/rules/rules_check.py` (ours, ADR-349). Follow ours:
    it asks for more on every point (a test file that is there, the HB line, rules that are alike and not only word for word, smaller files). Run `python tools/rules/rules_check.py` before a push;
    read the shipped one only when the `closeout` check on GitHub names something.
  - The shipped copies are never edited here: the next update would stop on them.
- Rejected: cutting our check down to what only this repo has (the rule would then stand in two places); asking Daniel at every version.
- HB: not a drawing rule.
- No test: an update is a step an agent takes when the notice comes, and no test here can see a notice. `tests/test_rules_check.py` holds our check; workstation-core tests its own.
- Reopen if: Daniel says "turn automatic updates off", or the shipped check asks for something ours lets through.

## ADR-393: One shared copy of the tolerance blocks and sheet templates, edited freely in the drawing editor (2027-01-02, Daniel in words, question H7; changes ADR-164, ADR-208, ADR-218, ADR-390)
- Context, the owner's words, asked who owns the values once people can edit them: "in the vault in a template file of some sort that i can edit in the drawing editor". Then, before any server had it: "Change: not controlled by vault. No revisions for sheet templates and tolerance blocks. No approval. It should be editable and savable by dev admins, engineer, or app owner freely as needed. It can be stored in the vault or somewhere else i don't care as long as only those people can edit it as needed and anyone making drawings is able to pull from it for the template".
- Decision:
  - Each tolerance block and each sheet template (a sheet size, and that size's sheet 2 and on) is one saved record on the sparkCAD server. No rev, check-out, approval or History. Save puts it in use for everyone at once.
  - sparkCAD Engineers and platform admins edit, add and remove them in the drawing editor, with a live sample. Everyone who uses sparkCAD reads them. There is no separate app owner mark: those levels cover the people Daniel named.
  - A save on top of somebody else's newer one is refused and says who saved it, so no change is lost without a word.
  - Every editor takes them at sign-in, with a copy on the PC for when the server is away. A new block needs no SR Tools update.
  - A drawing carries the template and block it was made with. A save never changes a drawing by itself; Rebuild takes the newest. The change for one drawing only stays as it is (ADR-392).
  - One nobody saved is the built-in one of SR Tools. Until a cutoff some time before go-live (no date given) handbuilt-cad owns the values, and its changes arrive with each copy into SR Tools; one that a person saved here stays as saved. After the cutoff the two are separate. The owner's words, 2027-01-02: "Hb won't copy from the vault. It's it's own thing. At some point before go live, this project won't be able to update from hb. Until then, hb owns it. After, they're separate".
  - The Spark logo stays locked (ADR-204).
- Rejected: revs and approval (built first, taken out on the owner's word); the values only in SR Tools' code (every change would need an update on every PC).
- HB: not a drawing rule: it says who owns the values. handbuilt-cad never copies from the vault, so nothing changes there.
- As built in SR Tools: one record per block (`sheet2d/blocks.py`) holds its numbers in inches and in millimeters, a print's percent of a large size, what it is for and the words that mean it; `sheet2d/standards.py` keeps this PC's copy and the drawing's own; the screen is `Shared blocks and templates…` under Tolerance block on the Sheet tab. A built-in block that is removed is only hidden and can be put back; the general block always stays. Not saved: a block no drawing could tell from another, text that does not fit, a template with a box missing, over another or over the border.
- Tests: `tests/test_drawing_standards.py`, `tests/test_tolerance_pick.py`. Waiting: sparkCAD's side on the test server.
- Reopen if: Daniel says so in words.
