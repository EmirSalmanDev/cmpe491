"""Virtual episode clock (no wall time is ever read).

The clock starts at ``start`` and advances by ``step`` virtual seconds per tool *attempt* (valid, invalid or
faulted alike; ``finish`` is not an attempt). The value is an integer number of virtual seconds since the
episode start, recorded by the logger as ``virtual_time``. Tools never read the clock, so it cannot influence
environment semantics; it exists only to give every attempt a deterministic timestamp.
"""

from __future__ import annotations

from dataclasses import dataclass

TICK_SECONDS = 1


@dataclass
class VirtualClock:
    start: int = 0
    step: int = TICK_SECONDS
    ticks: int = 0

    @property
    def now(self) -> int:
        return self.start + self.ticks * self.step

    def advance(self) -> int:
        """Advance by one attempt and return the new time."""
        self.ticks += 1
        return self.now
