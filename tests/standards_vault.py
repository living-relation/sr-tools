"""A stand-in for sparkCAD's controlled blocks and templates (ADR-393), with the rules of its database calls: one open change per file, an
owner changes, an owner or platform admin approves, every approved rev stays in History."""
import copy

from srdp_lifecycle.vault_client import VaultRefused


class StandardsVault(object):
    base_url, kept = 'http://test', True

    def __init__(self):
        self.files, self.me, self.owners, self.approvers, self.calls = {}, 'dan', {'dan', 'rob'}, {'dan'}, []

    def _row(self, kind, key):
        return self.files.setdefault((kind, key), {'revs': [], 'draft': None})

    def drawing_standards(self):
        owner = self.me in self.owners
        items = [{'kind': k, 'key': n, 'rev': f['revs'][-1]['rev'], 'content': f['revs'][-1]['content']} for (k, n), f in self.files.items() if f['revs']]
        drafts = [dict(f['draft'], kind=k, key=n, mine=f['draft']['by'] == self.me, may_approve=f['draft']['state'] == 'submitted' and self.me in self.approvers)
                  for (k, n), f in self.files.items() if f['draft']] if owner else []
        return copy.deepcopy({'owner': owner, 'items': items, 'drafts': drafts})

    def change_standard(self, action, kind, key, **a):
        self.calls.append(action)
        f, draft = self._row(kind, key), self._row(kind, key)['draft']
        if self.me not in self.owners:
            raise VaultRefused('Only an app owner changes these', 403)
        if action == 'start':
            if draft:
                raise VaultRefused('%s is changing it' % draft['by'], 409)
            f['draft'] = {'state': 'editing', 'by': self.me, 'rev': chr(65 + len(f['revs'])), 'content': a['content'], 'note': '', 'sent_back': '', 'version': 1}
            return None
        if not draft:
            raise VaultRefused('Nobody is changing it', 409)
        if action in ('save', 'submit') and (draft['by'] != self.me or draft['state'] != 'editing'):
            raise VaultRefused('It is not checked out to you', 409)
        if action in ('approve', 'send_back') and a.get('version') != draft['version']:
            raise VaultRefused('It was submitted again since you opened it: open it again', 409)
        if action == 'save':
            draft['content'] = a['content']
        elif action == 'submit':
            draft.update(state='submitted', note=a['note'], version=draft['version'] + 1)
        elif action == 'send_back':
            draft.update(state='editing', sent_back=a['reason'])
        elif action == 'drop':
            f['draft'] = None
        elif action == 'approve':
            if self.me not in self.approvers:
                raise VaultRefused('You may not approve this', 403)
            f['revs'].append({'rev': draft['rev'], 'content': draft['content'], 'note': draft['note'], 'by': draft['by'], 'approved_by': self.me,
                              'approved_at': '2027-01-02T05:00:00Z'})
            f['draft'] = None
        return None

    def standard_history(self, kind, key):
        return copy.deepcopy(self._row(kind, key)['revs'][::-1])
