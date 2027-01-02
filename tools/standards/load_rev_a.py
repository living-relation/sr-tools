"""Bring the blocks and sheet templates SR Tools has built in to sparkCAD (ADR-393), through the same steps an app owner takes: start,
submit, approve. What sparkCAD does not have yet becomes Rev A. Until the cutoff before go-live handbuilt-cad owns the values, so after
each copy of its newer ones run this again: what changed here becomes the next rev, what is gone here is retired. Left alone and named:
one that somebody is changing, and one whose newest rev a person made.

    python tools/standards/load_rev_a.py <folder with vault.json> <sign-in file>          says what it would load
    python tools/standards/load_rev_a.py <folder with vault.json> <sign-in file> --go     loads it

The sign-in file has two lines: email, password. It must be a person sparkCAD lets approve their own change. Nothing of it is printed."""
import json
import os
import sys

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', '..', 'SRDrawing'))
from sheet2d import blocks, standardedit, standards  # noqa: E402
from sheet2d.formats import CONTINUATION, default_template  # noqa: E402
from srdp_lifecycle import vault_client  # noqa: E402

NOTE = 'Rev A: the values and layout SR Drawing had built in'
NEWER = 'Copied: the newer values and layout SR Drawing has built in'


def built_in():
    """[(kind, key, record)] of everything SR Tools brings, never this PC's copy of a vault's."""
    out = [(standards.BLOCK, key, b) for key, b in blocks.built_in().items()]
    for row in standardedit.names():
        if row['kind'] == standards.TEMPLATE:
            size, _, more = row['key'].partition(':')
            out.append((row['kind'], row['key'], default_template(size, more == CONTINUATION)))
    return [(kind, key, standardedit.checked(kind, record)) for kind, key, record in out]


def _draft(client, kind, key):
    return next((d for d in client.drawing_standards()['drafts'] if (d['kind'], d['key']) == (kind, key)), None)


def _wanted(client, served):
    """[(kind, key, record, note, rev it replaces or '')] of what sparkCAD lacks or has older, and [(kind, key)] a person changed."""
    have = {(r['kind'], r['key']): r for r in served['items']}
    brings = {(kind, key): record for kind, key, record in built_in()}
    want, own = [], []
    for at, record in brings.items():
        if at not in have:
            want.append(at + (record, NOTE, ''))
    for at, row in have.items():
        now = standardedit.checked(at[0], row['content'])
        record = brings.get(at) or dict(now, retired=True)
        if now == record:
            continue
        if client.standard_history(*at)[0].get('note') in (NOTE, NEWER):
            want.append(at + (record, NEWER, row['rev']))
        else:
            own.append(at)
    return want, own


def load(client, go=False, say=print):
    """How many were loaded (or would be)."""
    served = client.drawing_standards()
    if served is None:
        raise SystemExit('This sparkCAD server does not keep tolerance blocks and sheet templates yet')
    if not served.get('owner'):
        raise SystemExit('This person is not an app owner')
    busy = {(d['kind'], d['key']): d.get('by') for d in served['drafts']}
    want, own = _wanted(client, served)
    for kind, key in own:
        say('left alone, a person made its newest rev: %s %s' % (kind, key))
    count = 0
    for kind, key, record, note, was in want:
        if (kind, key) in busy:
            say('left alone, %s is changing it: %s %s' % (busy[kind, key], kind, key))
            continue
        if go:
            client.change_standard('start', kind, key, content=record)
            client.change_standard('submit', kind, key, note=note)
            draft = _draft(client, kind, key)
            if draft['content'] != record:
                raise SystemExit('sparkCAD keeps %s %s other than it was sent; it waits as submitted' % (kind, key))
            client.change_standard('approve', kind, key, version=draft['version'])
        say('%s %s %s%s' % ('loaded' if go else 'to load', kind, key, ', after Rev %s' % was if was else ''))
        count += 1
    return count


def main(argv):
    with open(os.path.join(argv[0], 'vault.json'), encoding='utf-8-sig') as handle:
        client = vault_client.from_settings(json.load(handle))
    with open(argv[1], encoding='utf-8-sig') as handle:
        email, password = handle.read().split('\n')[:2]
    client.login(email.strip(), password.strip('\r'))
    print('%s: %d' % ('Loaded' if '--go' in argv else 'To load', load(client, '--go' in argv)))


if __name__ == '__main__':
    main(sys.argv[1:])
