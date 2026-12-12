"""Batch summary.

Fourteen fixed keys and nothing else: what was seen, what was dropped and why,
how many images and techniques the batch covers, the two store counters, how
many questions were asked and answered, the verdict split, the busiest images,
the images leading the allowed verdict and a version.  Every value is a pure
function of the state, so two passes over one batch render one line and the
refusal of a bad question leaves the text untouched.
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


def build(state):
    """Collect the counters for one batch."""
    stats = state["stats"]
    store = state["shelf"].stats()
    index = state["index"]
    split = {name: 0 for name in STATES}
    for record in index["records"]:
        split[record["verdict"]] += 1
    return {
        "events": int(stats.get("seen", 0)),
        "dropped": int(stats.get("rejected", 0)),
        "drop_codes": dict(sorted(stats.get("reject_reasons", {}).items())),
        "kept": int(stats.get("accepted", 0)),
        "images": len(index["groups"]),
        "techniques": len({sub for gslot in index["cells"].values() for sub in gslot}),
        "asked": int(stats.get("requests", 0)),
        "answered": int(stats.get("served", 0)),
        "hits": int(store["hits"]),
        "misses": int(store["misses"]),
        "verdict_split": split,
        "top_images": _leaders(index, STATES[0]),
        "allowed_images": _leaders(index, STATES[1], 2),
        "version": "1",
    }


def render(report):
    """Render a summary as deterministic text."""
    return json.dumps(report, indent=1, sort_keys=True)
