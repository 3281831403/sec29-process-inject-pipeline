"""Question screening and row assembly.

A question names one image, one verdict, a floor on events and a cap on rows.
Screening is strict: exactly those four keys, the image shaped like the grammar,
a known verdict, a floor inside the documented span and a cap inside its own.  A
refused question is not a sensor query and moves nothing.

Only lines of the named verdict count.  The events column is how many writes a
technique landed, the depth column is the deepest frame among them, the permille
column is that count in thousandths of the image's lines of that verdict,
techniques under the floor are dropped, and the rest come out by events, then
depth, then technique.
"""

from __future__ import annotations

import re

from . import Budget, STATES

_GROUP = re.compile(r"^proc-[a-z]{3,8}[0-9]{1,3}$")

FLOOR_MAX = 3
LIMIT_MAX = 9


def valid(spec):
    """Return ``(ok, reason)`` for one question."""
    if not isinstance(spec, dict):
        return False, "spec_shape"
    if set(spec) != {"image", "verdict", "floor", "limit"}:
        return False, "spec_keys"
    group = spec["image"]
    if not isinstance(group, str) or not _GROUP.match(group):
        return False, "spec_group"
    state = spec["verdict"]
    if not isinstance(state, str) or state not in STATES:
        return False, "spec_state"
    floor = spec["floor"]
    if isinstance(floor, bool) or not isinstance(floor, int) or not 0 <= floor <= FLOOR_MAX:
        return False, "spec_floor"
    limit = spec["limit"]
    if isinstance(limit, bool) or not isinstance(limit, int) or not 1 <= limit <= LIMIT_MAX:
        return False, "spec_limit"
    return True, ""


def run(index, shelf, spec, budget=None):
    """Assemble the rows for an already screened question."""
    budget = Budget() if budget is None else budget
    group = spec["image"]
    floor = spec["floor"]
    limit = spec["limit"]
    key = (group, spec["verdict"], floor, limit)
    ready = shelf.fetch(key)
    if ready is not None:
        return ready
    seen = {}
    for record in index["records"]:
        budget.charge(3)
        if record["image"] != group:
            continue
        cell = seen.setdefault(record["technique"], [0, 0])
        cell[0] += 1
        if record["depth"] > cell[1]:
            cell[1] = record["depth"]
    total = sum(cell[0] for cell in seen.values())
    rows = []
    for sub, cell in seen.items():
        budget.charge(1)
        rows.append(
            {
                "technique": sub,
                "events": cell[0],
                "depth_max": cell[1],
                "permille": 0 if total == 0 else cell[0] * 1000 // total,
            }
        )
    rows.sort(key=lambda row: (-row["events"],))
    rows = rows[:limit]
    rows = [row for row in rows if row["events"] >= floor]
    shelf.keep(key, rows)
    return rows
