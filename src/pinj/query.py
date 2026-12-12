"""Question screening and row assembly.

A question names one image, one verdict, a floor on events and a cap on rows.
Screening is strict: exactly those four keys, the image shaped like the grammar,
a known verdict, a floor inside the documented span and a cap inside its own.  A
refused question is not a sensor query and moves nothing.

Only lines of the named verdict count.  The events column is how many writes a
technique landed, the depth column is the deepest frame among them, the permille
column is that count in thousandths of the image's lines of that verdict,
techniques under the floor are dropped, and the rest come out by events, then
depth, then technique.  The ledger already holds the folded per technique blocks,
so one question walks one image's technique slots and bills one work unit per
slot it examines; a shelf hit answers straight from the store and bills nothing.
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
    verdict = spec["verdict"]
    floor = spec["floor"]
    limit = spec["limit"]
    key = (group, verdict, floor, limit)
    ready = shelf.fetch(key)
    if ready is not None:
        return ready

    gathered = []
    total = 0
    gslot = index["cells"].get(group)
    if gslot is not None:
        for sub, sslot in gslot.items():
            budget.charge(1)
            block = sslot.get(verdict)
            if block is None:
                continue
            hits = 0
            peak = 0
            for tally, depth in block.values():
                hits += tally
                if depth > peak:
                    peak = depth
            if hits == 0:
                continue
            total += hits
            gathered.append((sub, hits, peak))

    rows = []
    for sub, hits, peak in gathered:
        if hits < floor:
            continue
        rows.append(
            {
                "technique": sub,
                "events": hits,
                "depth_max": peak,
                "permille": 0 if total == 0 else hits * 1000 // total,
            }
        )
    rows.sort(key=lambda row: (-row["events"], -row["depth_max"], row["technique"]))
    rows = rows[:limit]
    shelf.keep(key, rows)
    return rows
