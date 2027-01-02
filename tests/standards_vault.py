"""A stand-in for sparkCAD's shared blocks and templates (ADR-393), with the rules of its database calls: everyone reads, engineers and
admins save, and a save or removal counts only on top of the version that was opened."""
import copy

from srdp_lifecycle.vault_client import VaultRefused


class StandardsVault(object):
    base_url, kept = 'http://test', True

    def __init__(self):
        self.files, self.me, self.editors, self.count = {}, 'dan', {'dan', 'rob'}, 0

    def drawing_standards(self):
        return copy.deepcopy({'may_edit': self.me in self.editors, 'items': [dict(f, kind=k, key=n) for (k, n), f in self.files.items()]})

    def _check(self, kind, key, version):
        if self.me not in self.editors:
            raise VaultRefused('Only engineers and admins change these', 403)
        have = self.files.get((kind, key))
        if (have or {}).get('version') != version:
            raise VaultRefused('%s saved it since you opened it: open it again' % (have or {}).get('by', 'Somebody'), 409)

    def save_standard(self, kind, key, content, version):
        self._check(kind, key, version)
        self.count += 1
        self.files[(kind, key)] = {'version': 'v%d' % self.count, 'content': copy.deepcopy(content), 'by': self.me, 'at': '2027-01-02T05:00:00Z'}

    def remove_standard(self, kind, key, version):
        self._check(kind, key, version)
        self.files.pop((kind, key), None)
