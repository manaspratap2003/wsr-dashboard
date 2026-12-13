"""Bounded per-process cache for validated Azure snapshots."""
from collections import OrderedDict
from typing import NamedTuple
from threading import Lock

from sqlalchemy import select

from ..models import SourceSnapshot
from ..schemas import PullBatch


class SnapshotCache:
    def __init__(self, max_entries):
        self.max_entries = max_entries
        self.entries = OrderedDict()
        self.lock = Lock()

    def get(self, key):
        with self.lock:
            if key not in self.entries:
                return None
            self.entries.move_to_end(key)
            return self.entries[key]

    def set(self, key, value):
        with self.lock:
            self.entries[key] = value
            self.entries.move_to_end(key)
            if len(self.entries) > self.max_entries:
                self.entries.popitem(last=False)


class SnapshotStamp(NamedTuple):
    id: str
    run_id: str
    source_version: int
    pulled_at: str


_batches = SnapshotCache(4)
_snapshot_fields = (SourceSnapshot.id, SourceSnapshot.run_id, SourceSnapshot.source_version, SourceSnapshot.pulled_at)


def saved_azure_snapshot(db, period):
    eligible = (SourceSnapshot.source_id == 'ado', SourceSnapshot.period == period)
    stamp = db.execute(select(*_snapshot_fields).where(*eligible)).one_or_none()
    if not stamp:
        return None, None
    key = (db.get_bind(), *stamp)
    batch = _batches.get(key)
    if batch is None:
        row = db.execute(select(*_snapshot_fields, SourceSnapshot.payload).where(*eligible)).one_or_none()
        if not row:
            return None, None
        stamp = row[:4]
        batch = PullBatch.model_validate(row.payload)
        _batches.set((db.get_bind(), row.id, row.run_id, row.source_version, row.pulled_at), batch)
    return SnapshotStamp(*stamp), batch
