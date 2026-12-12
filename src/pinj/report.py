"""Batch summary.

Fourteen fixed keys and nothing else: what was seen, what was dropped and why,
how many images and techniques the batch covers, the two store counters, the
verdict split, the busiest images, the images leading the allowed verdict and a
version.  The text form is the same document with sorted keys, so two passes
over one batch render one line.
"""

from __future__ import annotations

import json

from . import STATES


def _leaders(index, state, count=3):
    totals = index["totals"]
    ranked = sorted(
        ((group, counts.get(state, 0)) for group, counts in totals.items()),
        key=lambda item: (-item[1], item[0]),
    )
    return [group for group, value in ranked[:count] if value]


def _busiest(index, count=3):
    totals = index["totals"]
    ranked = sorted(
        ((group, sum(counts.values())) for group, counts in totals.items()),
        key=lambda item: (-item[1], item[0]),
    )
    return [group for group, value in ranked[:count] if value]


def build(state):
    """Collect the counters for one batch."""
    stats = state["stats"]
    store = state["shelf"].stats()
    index = state["index"]
    split = {}
    for record in index["records"]:
        split[record["verdict"]] = split.get(record["verdict"], 0) + 1
    for name in STATES:
        split.setdefault(name, 0)
    return {
        "events": int(stats.get("seen", 0)),
        "dropped": int(stats.get("rejected", 0)),
        "drop_codes": dict(sorted(stats.get("reject_reasons", {}).items())),
        "kept": int(stats.get("accepted", 0)),
        "images": len(index["groups"]),
        "techniques": len({sub for gslot in index["cells"].values() for sub in gslot}),
        "asked": int(stats.get("requests", 0)),
        "answered": int(stats.get("served", 0)),
        "hits": int(store.get("hits", 0)),
        "misses": int(store.get("misses", 0)),
        "verdict_split": split,
        "top_images": _busiest(index),
        "allowed_images": _leaders(index, STATES[1], 2),
        "version": "1",
    }


def render(report):
    """Render a summary as text."""
    return json.dumps(report, indent=1, sort_keys=True)
