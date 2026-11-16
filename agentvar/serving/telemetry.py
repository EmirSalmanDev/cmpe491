"""Server telemetry: ``/slots`` sampling during focal LLM calls and ``/metrics`` snapshots.

The sampler runs in BOTH S levels (identical measurement overhead in S0 and S1).
"""

from __future__ import annotations

import contextlib
import threading
import time
from typing import Any

import httpx

SAMPLE_INTERVAL_S = 0.1


def count_processing(slots: list[dict[str, Any]]) -> int:
    return sum(1 for s in slots if s.get("is_processing"))


class SlotSampler:
    """Context manager: polls ``/slots`` every ``interval`` s in a thread; ``samples`` = processing-slot counts.

    One sample is always taken at entry (before the focal request is sent) - it measures the load the
    focal request arrives into; it is stored separately as ``at_start`` and NOT in ``samples``.
    """

    def __init__(self, base_url: str, interval: float = SAMPLE_INTERVAL_S) -> None:
        self.http = httpx.Client(base_url=base_url, timeout=5.0)
        self.interval = interval
        self.samples: list[int] = []
        self.at_start: int | None = None
        self._stop = threading.Event()
        self._thread: threading.Thread | None = None

    def _poll(self) -> int | None:
        try:
            r = self.http.get("/slots")
            return count_processing(r.json()) if r.status_code == 200 else None
        except (httpx.HTTPError, ValueError):
            return None

    def _run(self) -> None:
        while not self._stop.wait(self.interval):
            v = self._poll()
            if v is not None:
                self.samples.append(v)

    def __enter__(self) -> SlotSampler:
        self.samples = []
        self.at_start = self._poll()
        self._stop.clear()
        self._thread = threading.Thread(target=self._run, daemon=True)
        self._thread.start()
        return self

    def __exit__(self, *exc: object) -> None:
        self._stop.set()
        if self._thread is not None:
            self._thread.join()

    def close(self) -> None:
        self.http.close()


def metrics_snapshot(base_url: str) -> dict[str, float]:
    """Parse Prometheus text from ``/metrics`` into {name: value} (llamacpp:* gauges/counters)."""
    try:
        r = httpx.get(base_url + "/metrics", timeout=5.0)
    except httpx.HTTPError:
        return {}
    out: dict[str, float] = {}
    for line in r.text.splitlines():
        if line.startswith("llamacpp:"):
            name, _, val = line.partition(" ")
            with contextlib.suppress(ValueError):
                out[name] = float(val)
    return out


def wait_idle(base_url: str, timeout_s: float = 600.0, poll_s: float = 0.2) -> float:
    """Block until no slot is processing. Returns seconds waited. Raises TimeoutError."""
    t0 = time.perf_counter()
    with httpx.Client(base_url=base_url, timeout=5.0) as h:
        while True:
            try:
                if count_processing(h.get("/slots").json()) == 0:
                    return time.perf_counter() - t0
            except (httpx.HTTPError, ValueError):
                pass
            if time.perf_counter() - t0 > timeout_s:
                raise TimeoutError("server did not become idle")
            time.sleep(poll_s)
