"""SQLite demonstration of the version boundary assumed by the packet reviewer.

Only trusted internal code supplies field checks. It must read an immutable version
and return the original revision token, never the latest token at completion.
"""
import json
import sqlite3
from rules.packet_review import review


class RevisionConflict(Exception):
    pass


class ReviewStore:
    def __init__(self, path):
        self.db = sqlite3.connect(path)
        self.db.execute("""CREATE TABLE IF NOT EXISTS packets(
            packet_id TEXT PRIMARY KEY, revision INTEGER NOT NULL,
            body TEXT NOT NULL, checked TEXT)""")

    def close(self):
        self.db.close()

    def create(self, key, body):
        if not isinstance(key, str) or not key.strip():
            raise ValueError('packet_id')
        with self.db:
            self.db.execute('INSERT INTO packets VALUES (?,1,?,NULL)', (key, json.dumps(body)))

    def _update(self, key, revision, sql, value):
        if type(revision) is not int or revision < 1:
            raise RevisionConflict(key)
        with self.db:
            result = self.db.execute(sql, (json.dumps(value), key, revision))
            if result.rowcount != 1:
                raise RevisionConflict(key)

    def replace(self, key, revision, body):
        self._update(key, revision, """UPDATE packets SET body=?, revision=revision+1, checked=NULL
            WHERE packet_id=? AND revision=?""", body)

    def complete(self, result):
        self._update(result['packet_id'], result['revision'], """UPDATE packets SET checked=?
            WHERE packet_id=? AND revision=? AND checked IS NULL""", result)

    def snapshot(self, key):
        row = self.db.execute('SELECT revision,body,checked FROM packets WHERE packet_id=?',
                              (key,)).fetchone()
        if not row:
            raise KeyError(key)
        revision, raw, check = row
        body = json.loads(raw)
        checked = json.loads(check) if check is not None else None
        state, issues = review(body['documents'], body['pages'], key, revision, checked)
        return dict(packet_id=key, revision=revision, body=body, checked=checked,
                    state=state, issues=issues)
