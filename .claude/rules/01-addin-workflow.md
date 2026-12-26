# Add-in buttons and workflow (always on, ADR-072)

- One toolbar button per add-in, on the SR Tools tab only: SR Drawing, and the bundled SR Export, SR BOM and SR Fastener (ADR-138,
  `addins-bundled.md`). No other button, command, menu item or dialog without Daniel's explicit OK (`tests/test_script.py`). The rename window has it (ADR-169, ADR-201).
- Workflow steps are automatic and internal, in one fixed order (`SRDrawing/drawing_job.py`), so none can run alone. A SPEC or ADR step is not
  a button: follow each step's label in `docs/SPEC.md`.
- Engineer-decided actions (Save, Save to vault, export, edit) live inside the drawing editor.
- Our engine only; never a path on Fusion's drawing engine (`tests/test_standing_rules.py`). Never loosen these two tests without Daniel's OK.
- One path per result: delete the replaced path in the same PR and update the ADRs, SPEC rows and docs it makes obsolete.
- Found an overlap or a second path to one result? Tell Daniel at once, in that reply; do not build on it.
