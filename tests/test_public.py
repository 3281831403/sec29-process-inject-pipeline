"""Public checks for the process injection telemetry export ledger.

The export is generated deterministically, so a failure is reproducible.  These
checks pin the contract the counted targets rest on: what a batch reports about
itself, what a row looks like, how the floor and the cap trim a row list, and that
a broken line never reaches the ledger.
"""

from __future__ import annotations

import json
import random
import re

from pinj import STATES, pipeline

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


def test_batch_reports_taken_and_refused():
    lines = make_lines(11, 48) + (bad_lines() * 2)[:BAD]
    state = pipeline.open_batch(lines)
    report = pipeline.summary(state)
    assert report["kept"] == 48
    assert report["dropped"] == BAD
    assert report["events"] == 48 + BAD
    assert sum(report["drop_codes"].values()) == BAD


def test_row_shape_and_ranking():
    lines = make_lines(12, 240)
    reference = parse_reference(lines)
    state = pipeline.open_batch(lines)
    spec = spec_at(GROUPS[0], STATES[0], FLOORS[0], 5)
    answer = pipeline.ask(state, spec)
    assert answer["ok"] is True
    rows = answer["rows"]
    assert isinstance(rows, list)
    assert rows
    assert len(rows) <= 5
    for row in rows:
        assert set(row) == {"technique", "events", "depth_max", "permille"}
        assert isinstance(row["events"], int) and not isinstance(row["events"], bool)
        assert isinstance(row["depth_max"], int)
        assert isinstance(row["permille"], int)
        assert row["events"] >= 1
        assert row["depth_max"] >= 1
        assert 0 <= row["permille"] <= 1000
    assert rows == reference_rows(reference, spec)
    order = [(-row["events"], -row["depth_max"], row["technique"]) for row in rows]
    assert order == sorted(order)


def test_floor_and_limit_trim_the_row_list():
    lines = make_lines(13, 200)
    reference = parse_reference(lines)
    state = pipeline.open_batch(lines)
    for floor in FLOORS:
        spec = spec_at(GROUPS[1], STATES[0], floor, 9)
        got = pipeline.ask(state, spec)["rows"]
        assert got == reference_rows(reference, spec), floor
        assert len(got) <= 9
        assert all(row["events"] >= spec["floor"] for row in got), floor


def test_refused_lines_stay_out_of_the_ledger():
    good = make_lines(14, 32)
    lines = good[:16] + (bad_lines() * 2)[:BAD] + good[16:]
    state = pipeline.open_batch(lines)
    report = pipeline.summary(state)
    assert report["kept"] == 32
    assert report["dropped"] == BAD
    assert len(state["index"]["records"]) == 32


def test_summary_columns():
    lines = make_lines(15, 64)
    state = pipeline.open_batch(lines)
    report = pipeline.summary(state)
    assert set(report) == EXPECTED_FIELDS
    assert report["version"] == "1"
    assert report["kept"] == 64
    assert isinstance(report["top_images"], list)
    assert len(report["top_images"]) <= 3
    assert json.loads(pipeline.text(state)) == report
