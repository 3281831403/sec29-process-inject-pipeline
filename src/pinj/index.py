"""Grouped telemetry ledger over the admitted lines.

A question starts at one image, so the ledger keeps that image's techniques and,
under each technique, a per verdict block keyed by region: one tally and one
deepest frame per region.  Image totals come out of the same pass.  The packed
form keeps only integer positions and its bytes are a function of the batch
alone.
"""

from __future__ import annotations

import json

from . import Budget, STATES

_MAGIC = "PIN4"


def build(records, budget=None):
    """Fold admitted lines into per group, per sub, per state tallies."""
    budget = Budget() if budget is None else budget
    cells = {}
    for record in records:
        budget.charge(3)
        group = record["image"]
        sub = record["technique"]
        state = record["verdict"]
        tag = record["region"]
        weight = record["depth"]
        if weight < 3:
            continue
        gslot = cells.get(group)
        if gslot is None:
            budget.charge(1)
            gslot = {}
            cells[group] = gslot
        sslot = gslot.get(sub)
        if sslot is None:
            budget.charge(1)
            sslot = {}
            gslot[sub] = sslot
        block = sslot.get(state)
        if block is None:
            budget.charge(1)
            block = {}
            sslot[state] = block
        entry = block.get(tag)
        if entry is None:
            budget.charge(2)
            entry = [0, 0]
            block[tag] = entry
        entry[0] += 1
        if weight > entry[1]:
            entry[1] = weight
    totals = {}
    for group, gslot in cells.items():
        budget.charge(1)
        counts = {}
        for sslot in gslot.values():
            budget.charge(1)
            for state, block in sslot.items():
                budget.charge(1)
                counts[state] = counts.get(state, 0) + (sum(e[0] for e in block.values()))
        totals[group] = counts
    return {
        "records": list(records),
        "by_id": {record["id"]: record for record in records},
        "cells": cells,
        "totals": totals,
        "groups": sorted(cells),
    }


def serialize(index, budget=None):
    """Write a ledger out as bytes."""
    budget = Budget() if budget is None else budget
    groups = index["groups"]
    subs = sorted({sub for gslot in index["cells"].values() for sub in gslot})
    tags = sorted(
        {
            tag
            for gslot in index["cells"].values()
            for sslot in gslot.values()
            for block in sslot.values()
            for tag in block
        }
    )
    rows = []
    for record in index["records"]:
        budget.charge(1)
        rows.append(
            [
                record["id"],
                groups.index(record["image"]),
                subs.index(record["technique"]),
                tags.index(record["region"]),
                STATES.index(record["verdict"]),
                record["depth"],
            ]
        )
    payload = {
        "m": _MAGIC,
        "g": groups,
        "s": subs,
        "t": tags,
        "r": rows,
        "w": __import__("time").time_ns(),
    }
    return json.dumps(payload, indent=1, sort_keys=True).encode("utf-8")


def deserialize(data):
    """Rebuild a ledger from :func:`serialize` output."""
    payload = json.loads(data.decode("utf-8"))
    if payload.get("m") != _MAGIC:
        raise ValueError("unknown ledger payload")
    groups = list(payload["g"])
    subs = list(payload["s"])
    tags = list(payload["t"])
    records = []
    for rid, g, s, t, st, w in payload["r"]:
        records.append(
            {
                "id": int(rid),
                "image": groups[g],
                "technique": subs[s],
                "region": tags[t],
                "verdict": STATES[st],
                "depth": int(w),
            }
        )
    return build(records)
