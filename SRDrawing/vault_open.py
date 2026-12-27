"""Open from vault, the Fusion model (ADR-303, Daniel 2026-12-24): the engineers' own file, opened in Fusion.

Checked out to the engineer: the newest version of the file, to change and save. When every newer version is from before the
check-out (a rev that was rolled back, a change that was undone), the vault's version is first made the newest again, as
Fusion's own Save As Latest does: a change starts from what the vault has, and nothing leaves Fusion's history. The strip's
Start change does the same (put_right). Anything else: the version the vault's copy was read from, marked view only in the lock (vault_lock.py): it may
be changed on screen, but no save goes over the file, and checking it out afterwards does not change that; it is opened from
the vault again. Nothing here saves a file, and the only window it closes is one without changes of a version just replaced:
Fusion opens no newer version beside it (tried 2026-12-27).

No adsk import: tests pass stand-ins. Runs in Fusion's main thread.
"""
import time

NO_FILE = ('Fusion cannot find the file of %s. It was moved to a hub you are not in, deleted, or Fusion is offline. Look for it '
           'in Fusion\'s own file panel.')
CHANGED = ('%s is open in Fusion with changes that are not saved. Save it (or use Save As), or close it, then open it from the '
           'vault again.')
CHANGED_LOOK = ('%s is open in Fusion, view only, with changes on screen. They cannot be saved over the file: keep them with Save As, '
                'or close it without saving, then open it from the vault again.')
CHANGED_BACK = ('%s is open in Fusion with changes made on a model that is not the one the vault has (version %d). They cannot be '
                'saved over the file: keep them with Save As, or close it without saving, then open it from the vault again.')
OTHER = ('%s is open in Fusion at version %d and Fusion did not open version %d beside it. Close it there, and any assembly that '
         'uses it, then open it from the vault again.')
NOT_YET = ('Fusion is still making version %d of %s, the one the vault has, its newest version again. Open it from the vault once '
           'more in a minute.')
SLACK_S = 120           # sparkCAD's clock and Fusion's may differ this much
WAIT_S = 20.0


def open_model(app, lock, wanted, pause=None):
    """Open the model `wanted` names (srdp_lifecycle.flow.model_wanted); returns what to tell the engineer. Raises ValueError
    with why it was not opened. pause(): lets Fusion work for a moment while its cloud is waited for."""
    number, look = wanted.get('number') or 'The model', wanted.get('view_only') or ''
    data = _safe(lambda: app.data.findFileById(wanted['file']))
    if data is None:
        raise ValueError(NO_FILE % number)
    newest = int(data.latestVersionNumber)
    kept = int(wanted.get('version') or 0)
    version, note = _version(kept, newest, bool(wanted.get('unsaved'))) if look else (newest, '')
    back = 0 if look else _put_back(data, kept, newest, bool(wanted.get('unsaved')), wanted.get('since'))
    if back:
        changed = [d for d in list(app.documents) if _file(d)[0] == data.id and _safe(lambda: d.isModified)]
        if changed:
            for doc in changed if lock is not None else ():     # a save would make the wrong model the newest for good
                lock.look_only(doc, number, CHANGED_BACK % (number, back))
            raise ValueError(CHANGED_BACK % (number, back))
        data = _make_newest(app, data, back, newest, pause)
        if data is None:
            raise ValueError(NOT_YET % (back, number))
        spare = _close(app, data.id, newest)
        version = newest = int(data.latestVersionNumber)
    doc = next((d for d in list(app.documents) if _file(d) == (data.id, version)), None)
    if doc is None:
        if version != newest:
            data = next((v for v in list(data.versions) if int(v.versionNumber) == version), None)
        if data is None:
            raise ValueError('Fusion no longer has version %d of %s, the one the vault holds.' % (version, number))
        doc = app.documents.open(data, True)
        if doc is None:
            raise ValueError('Fusion did not open %s.' % number)
        if _file(doc)[1] != version:            # it gave the one that was open already
            raise ValueError(OTHER % (number, _file(doc)[1], version))
        if back and spare is not None:
            _safe(lambda: spare.close(False))
    else:
        seen = lock is not None and lock.seen(doc)
        if _safe(lambda: doc.isModified) and (look or seen):       # never lost, and never let into the vault by the back door
            raise ValueError((CHANGED_LOOK if seen else CHANGED) % number)
        doc.activate()
    if lock is not None:
        lock.look_only(doc, number, look)
    elif look:
        raise ValueError('SR Drawing\'s check-out watch is not running, so nothing stops a save over %s. Start Fusion again.'
                         % number)
    if look:
        return ' '.join(t for t in ('%s is open in Fusion, view only: version %d of its file.' % (number, version), note) if t)
    if back:
        note = 'The vault has version %d of its file, so that one is the newest again, as version %d. The versions between them ' \
               'are not in the vault; Fusion keeps them in the file\'s history.' % (back, newest)
    elif kept and newest > _vaults(kept, newest, bool(wanted.get('unsaved'))):
        note = 'It is newer than the vault\'s copy, which is version %d.' % _vaults(kept, newest, bool(wanted.get('unsaved')))
    return ' '.join(t for t in ('%s is open in Fusion, checked out to you.' % number, note) if t)


def put_right(app, lock, wanted, pause=None):
    """A change was started on a model from Fusion's side: when Fusion's newest version is not what the change starts from, the
    vault's is made the newest and opened. What to tell the engineer, '' when the newest one is right."""
    data = _safe(lambda: app.data.findFileById(wanted['file']))
    if wanted.get('view_only') or data is None:
        return ''
    if not _put_back(data, int(wanted.get('version') or 0), int(data.latestVersionNumber), bool(wanted.get('unsaved')),
                     wanted.get('since')):
        return ''
    try:
        return open_model(app, lock, wanted, pause)
    except ValueError as e:
        return str(e)


def _vaults(kept, newest, unsaved):
    """The version of the file the vault's copy is. Read with changes not saved yet: the next one, which Save to vault saves (ADR-298)."""
    return kept + 1 if unsaved and kept < newest else kept


def _version(kept, newest, unsaved):
    """(the version of the Fusion file to look at, what to say about it)."""
    if not kept:
        return newest, 'This is the newest version: the vault copy is from before SR Drawing kept the version, so the model may ' \
                       'have changed since.'
    if unsaved and kept >= newest:
        return kept, 'The vault copy also has changes that were never saved in Fusion, so the model can differ from it.'
    kept = _vaults(kept, newest, unsaved)
    if kept < newest:
        return kept, 'That is the vault\'s version; the newest in Fusion is version %d.' % newest
    return min(kept, newest), ''


def _put_back(data, kept, newest, unsaved, since):
    """The version that has to become the newest again, 0 when the newest one is right: the newest was saved before the engineer
    checked the item out, so it is no work of this change. Not known when either was: 0, as before."""
    version = kept + 1 if unsaved else kept
    if not kept or version >= newest or not since:
        return 0
    saved = _safe(lambda: float((data.latestVersion or data).dateModified))
    return version if saved and saved < float(since) - SLACK_S else 0


def _make_newest(app, data, version, newest, pause):
    """Fusion makes `version` the newest of the file; the file as it is then, None when that takes too long."""
    old = next((v for v in list(data.versions) if int(v.versionNumber) == version), None)
    if old is None or not old.promote():
        raise ValueError('Fusion could not make version %d of the file, the one the vault has, its newest version again. In Fusion\'s '
                         'file panel open that version from the file\'s history and use Save As Latest.' % version)
    until = time.monotonic() + WAIT_S
    while True:
        now = _safe(lambda: app.data.findFileById(data.id))
        if now is not None and int(now.latestVersionNumber) > newest:
            return now
        if pause is None or time.monotonic() > until:
            return None
        pause()


def _close(app, file, version):
    """Close the windows, none with changes, of the version that is not the newest any more. Never the last window: Fusion has
    crashed on that, so an empty design is opened first and returned, to be closed when the model is open."""
    old = [d for d in list(app.documents) if _file(d) == (file, version) and _safe(lambda: d.isVisible, True)]
    others = [d for d in list(app.documents) if d not in old and _safe(lambda: d.isVisible, True)]
    spare = _safe(lambda: app.documents.add(0)) if old and not others else None     # 0: a Fusion design
    for doc in old:
        _safe(lambda: doc.close(False))
    return spare


def _file(doc):
    """(Fusion's id of the document's file, its version); ('', 0) before the first save."""
    return _safe(lambda: (doc.dataFile.id, int(doc.dataFile.versionNumber))) or ('', 0)


def _safe(run, default=None):
    try:
        return run()
    except Exception:
        return default
