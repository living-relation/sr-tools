"""Load the blocks and sheet templates SR Tools brings as Rev A into a sparkCAD that has none yet (ADR-393), through the same steps an app
owner takes: start, submit, approve. One that has a rev, or that somebody is changing, is left alone, so it can run again.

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


def load(client, go=False, say=print):
    """How many were loaded (or would be)."""
    served = client.drawing_standards()
    if served is None:
        raise SystemExit('This sparkCAD server does not keep tolerance blocks and sheet templates yet')
    if not served.get('owner'):
        raise SystemExit('This person is not an app owner')
    have = {(r['kind'], r['key']) for r in served['items']}
    busy = {(d['kind'], d['key']): d.get('by') for d in served['drafts']}
    count = 0
    for kind, key, record in built_in():
        if (kind, key) in have:
            continue
        if (kind, key) in busy:
            say('left alone, %s is changing it: %s %s' % (busy[kind, key], kind, key))
            continue
        if go:
            client.change_standard('start', kind, key, content=record)
            client.change_standard('submit', kind, key, note=NOTE)
            draft = _draft(client, kind, key)
            if draft['content'] != record:
                raise SystemExit('sparkCAD keeps %s %s other than it was sent; it waits as submitted' % (kind, key))
            client.change_standard('approve', kind, key, version=draft['version'])
        say('%s %s %s' % ('loaded' if go else 'to load', kind, key))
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
