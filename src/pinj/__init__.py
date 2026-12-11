"""Injection telemetry ledger.

Stages exchange plain dicts; the shapes below are the frozen contract.

    Record = {"id": int, "image": str, "technique": str, "region": str,
              "verdict": str, "depth": int}
    Row    = {"technique": str, "events": int, "depth_max": int,
              "permille": int}
    Spec   = {"image": str, "verdict": str, "floor": int, "limit": int}

One line is one injection event a sensor lifted from a process: the image, the
technique code, the memory region the write landed in, what the sensor ruled
(blocked, allowed or held for review), and how many frames deep the call sat.

Every stage bills abstract work units for what it touches.  A caller may hand
in a :class:`Budget`; without one the stage keeps a throw-away counter, so two
passes over one export bill the same.
"""

from __future__ import annotations

__all__ = ["Budget", "STATES", "__version__"]

__version__ = "1"

STATES = ("blocked", "allowed", "quarantined")

STATE_AT = {name: position for position, name in enumerate(STATES)}


class Budget:
    """Counts abstract work units billed by the stages that touch a line."""

    __slots__ = ("units",)

    def __init__(self):
        self.units = 0

    def charge(self, amount=1):
        amount = int(amount)
        if amount > 0:
            self.units += amount

    def reset(self):
        self.units = 0

    def __repr__(self):  # pragma: no cover - debugging aid
        return "Budget(units=%d)" % self.units
