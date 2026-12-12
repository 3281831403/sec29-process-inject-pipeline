"""Bounded store for answered row lists.

Keys are the four facts a caller asks with.  A stored list never leaves the
store by reference: fetch and keep both copy, so a caller that edits its answer
cannot poison the next one.  Capacity zero makes the store a pure miss, which
keeps every answer order independent and leaves no residue behind.
"""

from __future__ import annotations

from collections import OrderedDict


def _copy(rows):
    return [dict(row) for row in rows]


class Shelf:
    """A bounded LRU store for answered row lists."""

    def __init__(self, capacity=8):
        self.capacity = int(capacity)
        self._items = OrderedDict()
        self.hits = 0
        self.misses = 0

    def fetch(self, key):
        entry = self._items.get(key)
        if entry is None:
            self.misses += 1
            return None
        self.hits += 1
        self._items.move_to_end(key)
        return _copy(entry)

    def keep(self, key, rows):
        if self.capacity <= 0:
            return
        if key in self._items:
            self._items.move_to_end(key)
        while len(self._items) >= self.capacity:
            self._items.popitem(last=False)
        self._items[key] = _copy(rows)

    def stats(self):
        return {"hits": self.hits, "misses": self.misses, "size": len(self._items)}
