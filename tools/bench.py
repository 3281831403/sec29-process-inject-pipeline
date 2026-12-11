"""Print every counted target beside its limit for this repository.

Usage, from the repository root::

    python tools/bench.py

The batch is generated here, so a reading moves only when the implementation
moves.  One line per target: value, comparison, limit, verdict.  The last line
repeats the readings as JSON.
"""

from __future__ import annotations

import gc
import json
import random
import re
import sys
import tracemalloc
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from pinj import STATES, Budget, cache, index, pipeline, query  # noqa: E402
SEP = '\t'

CORPUS = 320
BAD = 16
QUERIES = 24
CAPACITY = 8

LARGE_CORPUS = 3200
LARGE_BAD = 160
LARGE_QUERIES = 240

ACCEPTED = CORPUS - BAD
LARGE_ACCEPTED = LARGE_CORPUS - LARGE_BAD

GROUPS = (
    "proc-agent01",
    "proc-shell02",
    "proc-svc03",
    "proc-msedge04",
    "proc-outlook05",
    "proc-team06",
    "proc-python07",
    "proc-java08",
    "proc-node09",
    "proc-rdp10",
    "proc-winlogon11",
    "proc-sshd12",
    "proc-splunk13",
    "proc-edr14",
    "proc-backup15",
    "proc-print16",
    "proc-dns17",
    "proc-dhcp18",
    "proc-flash19",
    "proc-dock20",
)
SUBS = (
    "APC-01",
    "APC-05",
    "THR-02",
    "THR-11",
    "HIJ-03",
    "HIJ-08",
    "MEM-04",
    "MEM-09",
)
TAGS = (
    "kern-3a1",
    "rpc-2b4",
    "rmt-7c9",
    "sec-1d2",
    "lnk-5e8",
    "dir-9f3",
    "tmp-4a7",
    "net-8b1",
    "heap-6c5",
    "map-0d4",
)
FLOORS = (0, 1, 2, 3)
LIMITS = (1, 2, 3, 6)
CAPACITIES = (0, 1, 2, 8)

GROUP_RE = re.compile(r"^proc-[a-z]{3,8}[0-9]{1,3}$")
SUB_RE = re.compile(r"^[A-Z]{3}-[0-9]{2}$")
TAG_RE = re.compile(r"^[a-z]{3,8}-[0-9a-f]{3}$")
SUBPOOL = 8
TAGPOOL = 10
ROLES = ("group", "sub", "tag", "state", "weight")


def line_of(group, sub, tag, state, weight):
    """Assemble one export line in the documented field order."""
    values = {
        "group": group,
        "sub": sub,
        "tag": tag,
        "state": state,
        "weight": weight,
    }
    return SEP.join([values[role] for role in ROLES])


def make_lines(seed, n):
    """Deterministic export for the checks: every group once, then a seeded spread."""
    rng = random.Random(seed)
    others = [name for name in STATES if name != STATES[0]]
    out = []
    for position in range(n):
        g = GROUPS[position] if position < len(GROUPS) else rng.choice(GROUPS)
        s = rng.choice(SUBS[:SUBPOOL])
        t = rng.choice(TAGS[:TAGPOOL])
        st = STATES[0] if rng.random() < 0.55 else rng.choice(others)
        weight = rng.randint(1, 9)
        out.append("	".join([g, s, t, st, str(weight)]))
    return out


def bad_lines():
    """Sixteen broken readings, spread over the five refusal codes."""
    return [
        "only-a-fragment",
        line_of(GROUPS[0], SUBS[0], TAGS[0], STATES[0], "9") + SEP + "surplus",
        line_of(GROUPS[0].upper(), SUBS[0], TAGS[0], STATES[0], "9"),
        line_of(stripped_group(), SUBS[0], TAGS[0], STATES[0], "9"),
        line_of(GROUPS[0].replace("-", "_", 1), SUBS[0], TAGS[0], STATES[0], "9"),
        line_of(GROUPS[0], SUBS[0].swapcase(), TAGS[0], STATES[0], "9"),
        line_of(GROUPS[0], SUBS[0][:-1] + "#", TAGS[0], STATES[0], "9"),
        line_of(GROUPS[0], SUBS[0], TAGS[0] + "-x", STATES[0], "9"),
        line_of(GROUPS[0], SUBS[0], TAGS[0], STATES[0], "x"),
        line_of(GROUPS[0], SUBS[0], TAGS[0], STATES[0], "-4"),
        line_of(GROUPS[0], SUBS[0], TAGS[0], STATES[0], str(1 - 1)),
        line_of(GROUPS[0], SUBS[0], TAGS[0], STATES[0], str(9 + 1)),
        line_of(GROUPS[0], SUBS[0], TAGS[0], STATES[0], " 9"),
        line_of(GROUPS[0], SUBS[0], TAGS[0], STATES[0].upper(), "9"),
        line_of(GROUPS[0], SUBS[0], TAGS[0], "unknown", "9"),
        line_of(GROUPS[0], SUBS[0], TAGS[0], STATES[0] + "x", "9"),
    ]


def malformed_24():
    """Twenty four broken lines, still spread over the five refusal codes."""
    return [
        "",
        "   ",
        "single-token",
        SEP.join(["only", "two"]),
        line_of(GROUPS[0], SUBS[0], TAGS[0], STATES[0], "9") + SEP + "surplus",
        line_of(GROUPS[0].upper(), SUBS[0], TAGS[0], STATES[0], "9"),
        line_of(stripped_group(), SUBS[0], TAGS[0], STATES[0], "9"),
        line_of(GROUPS[0].replace("-", "_", 1), SUBS[0], TAGS[0], STATES[0], "9"),
        line_of(GROUPS[0], SUBS[0].swapcase(), TAGS[0], STATES[0], "9"),
        line_of(GROUPS[0], SUBS[0][:-1] + "#", TAGS[0], STATES[0], "9"),
        line_of(GROUPS[0], SUBS[0], TAGS[0] + "-x", STATES[0], "9"),
        line_of(GROUPS[0], SUBS[0], TAGS[0][:-1] + "#", STATES[0], "9"),
        line_of(GROUPS[0], SUBS[0], TAGS[0], STATES[0], "x"),
        line_of(GROUPS[0], SUBS[0], TAGS[0], STATES[0], "-4"),
        line_of(GROUPS[0], SUBS[0], TAGS[0], STATES[0], str(1 - 1)),
        line_of(GROUPS[0], SUBS[0], TAGS[0], STATES[0], str(9 + 1)),
        line_of(GROUPS[0], SUBS[0], TAGS[0], STATES[0], " 9"),
        line_of(GROUPS[0], SUBS[0], TAGS[0], STATES[0].upper(), "9"),
        line_of(GROUPS[0], SUBS[0], TAGS[0], "unknown", "9"),
        line_of(GROUPS[0], SUBS[0], TAGS[0], STATES[0] + "x", "9"),
        line_of("", SUBS[0], TAGS[0], STATES[0], "9"),
        line_of(GROUPS[0], "", TAGS[0], STATES[0], "9"),
        line_of(GROUPS[0], SUBS[0], TAGS[0], "", "9"),
        line_of(GROUPS[0], SUBS[0], TAGS[0], STATES[0], ""),
    ]


def stripped_group():
    """The first group with its trailing digits cut off."""
    out = GROUPS[0]
    while out and out[-1].isdigit():
        out = out[:-1]
    return out


def batch_with_rejects(seed, total, bad):
    """Sound lines with a spread of broken ones mixed in, one per refusal code at least."""
    good = make_lines(seed, total - bad)
    half = len(good) // 2
    pool = bad_lines()
    head = [0, 2, 5, 11, 13, 10]
    order = head + [i for i in range(len(pool)) if i not in head]
    noisy = [pool[order[i % len(order)]] for i in range(bad)]
    return good[:half] + noisy + good[half:]


def parse_reference(lines):
    """Independent reading of a batch, used as ground truth."""
    records = []
    for line in lines:
        parts = line.strip().split(SEP)
        if len(parts) != 5:
            continue
        g, s, t, st, w_text = parts
        if not GROUP_RE.match(g):
            continue
        if not SUB_RE.match(s) or not TAG_RE.match(t):
            continue
        if not w_text.isdigit():
            continue
        weight = int(w_text)
        if not 1 <= weight <= 9:
            continue
        if st not in STATES:
            continue
        records.append(
            {
                "id": len(records),
                "image": g,
                "technique": s,
                "region": t,
                "verdict": st,
                "depth": weight,
            }
        )
    return records


def reference_rows(records, spec):
    """Independent answer to one question, from records only."""
    stats = {}
    for record in records:
        if record["image"] != spec["image"]:
            continue
        if record["verdict"] != spec["verdict"]:
            continue
        block = stats.setdefault(record["technique"], {})
        entry = block.get(record["region"])
        if entry is None:
            entry = [0, 0]
            block[record["region"]] = entry
        entry[0] += 1
        if record["depth"] > entry[1]:
            entry[1] = record["depth"]
    total = 0
    for block in stats.values():
        total += sum(e[0] for e in block.values())
    rows = []
    for sub, block in stats.items():
        hits = sum(entry[0] for entry in block.values())
        peak = max(entry[1] for entry in block.values())
        if hits < spec["floor"]:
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
    return rows[: spec["limit"]]


def spec_at(group, state, floor, limit):
    return {"image": group, "verdict": state, "floor": floor, "limit": limit}


def make_specs(seed, n, limit=None):
    rng = random.Random(seed)
    out = []
    for _ in range(n):
        out.append(
            spec_at(
                rng.choice(GROUPS),
                rng.choice(STATES),
                rng.choice(FLOORS),
                limit if limit is not None else rng.choice(LIMITS),
            )
        )
    return out


BAD_SPECS = [
    "not a question",
    None,
    9,
    {},
    {"image": GROUPS[0], "floor": 1, "limit": 3},
    {"image": GROUPS[0], "verdict": STATES[0], "floor": 1, "limit": 3, "extra": 1},
    {"image": "", "verdict": STATES[0], "floor": 1, "limit": 3},
    {"image": STATES[0], "verdict": STATES[0], "floor": 1, "limit": 3},
    {"image": GROUPS[0].upper(), "verdict": STATES[0], "floor": 1, "limit": 3},
    {"image": GROUPS[0], "verdict": STATES[0], "floor": -1, "limit": 3},
    {"image": GROUPS[0], "verdict": STATES[0], "floor": 3 + 1, "limit": 3},
    {"image": GROUPS[0], "verdict": STATES[0], "floor": True, "limit": 3},
    {"image": GROUPS[0], "verdict": STATES[0], "floor": 1, "limit": 0},
    {"image": GROUPS[0], "verdict": STATES[0], "floor": 1, "limit": 9 + 1},
    {"image": GROUPS[0], "verdict": STATES[0], "floor": 1, "limit": True},
    {"image": GROUPS[0], "verdict": STATES[0].upper(), "floor": 1, "limit": 3},
]

EXPECTED_FIELDS = {
    "events",
    "dropped",
    "drop_codes",
    "kept",
    "images",
    "techniques",
    "asked",
    "answered",
    "hits",
    "misses",
    "verdict_split",
    "top_images",
    "allowed_images",
    "version",
}

AGREEMENT = 0.95
WARM_RATIO = 0.05

T_BYTES = 15407
T_INTAKE = 3333
T_INTAKE_LARGE = 25213
T_UNITS = 188
T_NARROW = 181
T_TENFOLD = 2008
T_PEAK = 2299938


def readings():
    out = []
    lines = batch_with_rejects(51, CORPUS, BAD)
    reference = parse_reference(lines)

    meter = Budget()
    state = pipeline.open_batch(lines, capacity=CAPACITY, budget=meter)
    out.append(("intake units", meter.units, "<=", T_INTAKE))
    report = pipeline.summary(state)
    out.append(("accepted lines", report["kept"], "==", ACCEPTED))
    out.append(("rejected lines", report["dropped"], "==", BAD))
    out.append(("summary keys", len(report), "==", len(EXPECTED_FIELDS)))
    data = index.serialize(state["index"])
    out.append(("payload bytes", len(data), "<=", T_BYTES))
    out.append(("same payload", 1 if index.serialize(state["index"]) == data else 0, "==", 1))

    asked = pipeline.open_batch(lines, capacity=CAPACITY)
    hits = 0
    specs = make_specs(61, QUERIES)
    for spec in specs:
        if pipeline.ask(asked, spec)["rows"] == reference_rows(reference, spec):
            hits += 1
    out.append(("question agreement", round(hits / len(specs), 4), ">=", AGREEMENT))
    out.append(("question units", asked["meter"].units, "<=", T_UNITS))

    narrow = pipeline.open_batch(lines, capacity=CAPACITY)
    narrow_hits = 0
    narrow_specs = make_specs(62, QUERIES, limit=1)
    for spec in narrow_specs:
        if pipeline.ask(narrow, spec)["rows"] == reference_rows(reference, spec):
            narrow_hits += 1
    out.append(("narrow units", narrow["meter"].units, "<=", T_NARROW))
    out.append(("narrow agreement", round(narrow_hits / len(narrow_specs), 4), ">=", AGREEMENT))

    warm = pipeline.open_batch(lines, capacity=CAPACITY)
    warm_specs = [
        spec_at(GROUPS[i % 3], STATES[0], FLOORS[i % len(FLOORS)], 5)
        for i in range(max(1, CAPACITY - 1))
    ]
    before = warm["meter"].units
    first = [pipeline.ask(warm, spec)["rows"] for spec in warm_specs]
    first_cost = warm["meter"].units - before
    before = warm["meter"].units
    second = [pipeline.ask(warm, spec)["rows"] for spec in warm_specs]
    second_cost = warm["meter"].units - before
    out.append(("warm ratio", round(0.0 if not first_cost else second_cost / first_cost, 3), "<=", WARM_RATIO))
    wrong = sum(
        1 for spec, rows in zip(warm_specs, second) if rows != reference_rows(reference, spec)
    )
    out.append(("warm mismatch", wrong + (0 if first == second else 1), "==", 0))

    large_lines = batch_with_rejects(71, LARGE_CORPUS, LARGE_BAD)
    large_reference = parse_reference(large_lines)
    large = pipeline.open_batch(large_lines, capacity=CAPACITY)
    large_hits = 0
    large_specs = make_specs(201, LARGE_QUERIES)
    for spec in large_specs:
        if pipeline.ask(large, spec)["rows"] == reference_rows(large_reference, spec):
            large_hits += 1
    out.append(("tenfold agreement", round(large_hits / len(large_specs), 4), ">=", AGREEMENT))
    out.append(("tenfold units", large["meter"].units, "<=", T_TENFOLD))

    large_meter = Budget()
    large_state = pipeline.open_batch(large_lines, capacity=CAPACITY, budget=large_meter)
    out.append(("tenfold intake", large_meter.units, "<=", T_INTAKE_LARGE))
    out.append(("tenfold accepted", pipeline.summary(large_state)["kept"], "==", LARGE_ACCEPTED))

    memory_lines = batch_with_rejects(72, LARGE_CORPUS, LARGE_BAD)
    gc.collect()
    tracemalloc.start()
    memory_state = pipeline.open_batch(memory_lines, capacity=CAPACITY)
    for spec in make_specs(202, 100):
        pipeline.ask(memory_state, spec)
    peak = tracemalloc.get_traced_memory()[1]
    tracemalloc.stop()
    out.append(("tenfold peak", peak, "<=", T_PEAK))

    faulty = pipeline.open_batch((bad_lines() * 2)[:BAD], capacity=CAPACITY)
    out.append(("faulty refused", pipeline.summary(faulty)["dropped"], "==", BAD))

    probe = pipeline.open_batch(make_lines(73, 80), capacity=CAPACITY)
    leaked = 0
    for spec in BAD_SPECS:
        try:
            answer = pipeline.ask(probe, spec)
            if answer.get("ok"):
                leaked += 1
        except Exception:
            leaked += 1
    out.append(("invalid accepted", leaked, "==", 0))

    one = pipeline.open_batch(make_lines(74, CORPUS), capacity=CAPACITY)
    two = pipeline.open_batch(make_lines(74, CORPUS), capacity=CAPACITY)
    out.append(("same summary", 1 if pipeline.text(one) == pipeline.text(two) else 0, "==", 1))

    restored = index.deserialize(data)
    mismatch = 0
    shelf = cache.Shelf(4)
    for spec in make_specs(63, 6):
        if query.run(restored, shelf, spec) != reference_rows(reference, spec):
            mismatch += 1
    out.append(("roundtrip mismatch", mismatch, "==", 0))
    return out


def main():
    print("%-22s %14s   %-12s %s" % ("target", "value", "threshold", "verdict"))
    failures = 0
    try:
        measured = readings()
    except Exception as exc:  # pragma: no cover - a shipped build may raise
        print("measurement failed: %r" % (exc,))
        return 1
    metrics = {}
    for name, value, op, limit in measured:
        if op == "<=":
            ok = value <= limit
        elif op == ">=":
            ok = value >= limit
        else:
            ok = value == limit
        failures += 0 if ok else 1
        metrics[name] = value
        print("%-22s %14s   %-12s %s" % (name, value, op + " " + str(limit), "PASS" if ok else "FAIL"))
    print("\n%d/%d targets met" % (len(measured) - failures, len(measured)))
    print("METRICS " + json.dumps(metrics, sort_keys=True))
    return 0 if not failures else 1


if __name__ == "__main__":
    raise SystemExit(main())
