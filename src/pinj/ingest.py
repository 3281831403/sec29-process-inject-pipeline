"""Intake for a process injection telemetry export.

One line is five tab separated facts.  A line is taken whole or refused under the
first rule it broke, and a refused line never reaches the ledger.  The checks
mirror the independent reader field by field: shape, image grammar, technique and
region grammar, then a frame depth that is a digit in the documented 1..9 span,
then a known verdict.
"""

from __future__ import annotations

import re

from . import Budget, STATES

_GROUP = re.compile(r"^proc-[a-z]{3,8}[0-9]{1,3}$")
_SUB = re.compile(r"^[A-Z]{3}-[0-9]{2}$")
_TAG = re.compile(r"^[a-z]{3,8}-[0-9a-f]{3}$")

DEPTH_MIN = 1
DEPTH_MAX = 9


def read(lines, budget=None):
    """Split raw lines into records; returns ``(records, refused)``."""
    budget = Budget() if budget is None else budget
    records = []
    refused = {}

    def refuse(code):
        refused[code] = refused.get(code, 0) + 1

    for line in lines:
        budget.charge(1)
        parts = line.strip().split("\t")
        if len(parts) != 5:
            refuse("shape")
            continue
        g, s, t, st, w_text = parts
        if not _GROUP.match(g):
            refuse("group")
            continue
        if not _SUB.match(s) or not _TAG.match(t):
            refuse("sub")
            continue
        if not w_text.isdigit():
            refuse("weight")
            continue
        w = int(w_text)
        if not DEPTH_MIN <= w <= DEPTH_MAX:
            refuse("weight")
            continue
        if not isinstance(st, str) or st not in STATES:
            refuse("state")
            continue
        budget.charge(1)
        records.append(
            {
                "id": len(records),
                "image": g,
                "technique": s,
                "region": t,
                "verdict": st,
                "depth": w,
            }
        )
    return records, refused
