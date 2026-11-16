"""S1 background load (PROTOCOL §2): 3 background clients replaying a pre-generated request schedule.

Two modes (Phase 2 review M2 -> protocol mode is ``closed``):
* ``closed`` (protocol): each client sends its pre-drawn sequence of (prompt id, seed) back-to-back, so exactly
  3 background requests are in flight for the whole focal episode, independent of episode length (and hence of E).
  ``nominal_s`` is 0 for every arrival and ``queue_wait_ms`` is not meaningful (logged as null).
* ``poisson`` (Phase 2 calibration only): per client, exponential inter-arrival times with rate ``rate_per_s``,
  first arrival at t=0; a request starts at its nominal time or, if the client is still busy, as soon as the
  previous one finishes (``queue_wait_ms`` = actual - nominal).
Both are generated deterministically from the episode's ``bg`` seed (``H(domain, "bg", task, rep)``; per client
``random.Random(f"{bg_seed}|client|{c}")``) BEFORE the episode and written to disk.
* Realised arrivals/waits/token counts are appended to ``bg.jsonl``. ``stop()`` stops issuing new requests and
  drains (waits for in-flight requests); the runner additionally waits for an idle server before the next focal.
Background requests use temperature 0.7 with a schedule-derived seed, ``cache_prompt=false``, no n_probs/grammar.
"""

from __future__ import annotations

import json
import logging
import pathlib
import random
import threading
import time
from dataclasses import asdict, dataclass
from typing import Any

import httpx

from agentvar.serving.params import canonical_json

N_BG_CLIENTS = 3
log = logging.getLogger(__name__)
BG_POOL = pathlib.Path(__file__).resolve().parents[2] / "configs" / "bg_prompts.jsonl"


@dataclass(frozen=True)
class Arrival:
    client: int
    j: int
    nominal_s: float
    prompt_id: str
    seed: int


def load_pool(path: pathlib.Path = BG_POOL) -> list[dict[str, Any]]:
    with open(path, encoding="utf-8") as f:
        return [json.loads(line) for line in f if line.strip()]


CLOSED_MAX_PER_CLIENT = 400  # far more than any focal episode can consume


def make_schedule(
    bg_seed: int,
    rate_per_s: float | None,
    horizon_s: float,
    prompt_ids: list[str],
    n_clients: int = N_BG_CLIENTS,
    *,
    mode: str = "poisson",
) -> list[Arrival]:
    """Deterministic schedule (sorted by client, then index). ``mode='closed'`` ignores rate/horizon."""
    if mode not in ("poisson", "closed"):
        raise ValueError(f"unknown load mode {mode!r}")
    out: list[Arrival] = []
    for c in range(n_clients):
        rng = random.Random(f"{bg_seed}|client|{c}")
        if mode == "closed":
            for j in range(CLOSED_MAX_PER_CLIENT):
                out.append(Arrival(c, j, 0.0, rng.choice(prompt_ids), rng.randrange(2**31 - 1)))
            continue
        assert rate_per_s is not None
        t, j = 0.0, 0
        # first arrival at t=0 so load is present when the focal episode starts
        while t < horizon_s:
            out.append(Arrival(c, j, round(t, 6), rng.choice(prompt_ids), rng.randrange(2**31 - 1)))
            t += rng.expovariate(rate_per_s)
            j += 1
    return out


class BackgroundLoad:
    def __init__(
        self,
        base_url: str,
        schedule: list[Arrival],
        pool: dict[str, dict[str, Any]],
        rendered: dict[str, str],
        log_path: pathlib.Path,
        run_id: str,
        *,
        closed: bool = False,
    ) -> None:
        self.base_url = base_url
        self.schedule = schedule
        self.pool = pool
        self.rendered = rendered
        self.log_path = log_path
        self.run_id = run_id
        self.closed = closed
        self._stop = threading.Event()
        self._lock = threading.Lock()
        self._inflight = 0
        self._threads: list[threading.Thread] = []
        self.t0 = 0.0
        self.rows: list[dict[str, Any]] = []
        self.exhausted = False  # a client ran out of scheduled requests before stop() (review N4)

    @property
    def inflight(self) -> int:
        with self._lock:
            return self._inflight

    def _run_client(self, c: int) -> None:
        self._client(c)
        self._client_done(c)

    def _client(self, c: int) -> None:
        mine = [a for a in self.schedule if a.client == c]
        with httpx.Client(base_url=self.base_url, timeout=600.0) as h:
            for a in mine:
                now = time.perf_counter() - self.t0
                if a.nominal_s > now and self._stop.wait(a.nominal_s - now):
                    return
                if self._stop.is_set():
                    return
                start = time.perf_counter() - self.t0
                p = self.pool[a.prompt_id]
                body = {
                    "prompt": self.rendered[a.prompt_id],
                    "n_predict": p["n_predict"],
                    "temperature": 0.7,
                    "top_p": 0.95,
                    "seed": a.seed,
                    "cache_prompt": False,
                    "stream": False,
                }
                with self._lock:
                    self._inflight += 1
                err = None
                d: dict[str, Any] = {}
                try:
                    r = h.post("/completion", json=body)
                    d = r.json() if r.status_code == 200 else {}
                    if r.status_code != 200:
                        err = f"HTTP {r.status_code}"
                except (httpx.HTTPError, ValueError) as e:
                    err = repr(e)
                finally:
                    with self._lock:
                        self._inflight -= 1
                end = time.perf_counter() - self.t0
                row = {
                    "type": "bg",
                    "run_id": self.run_id,
                    **asdict(a),
                    "actual_start_s": round(start, 4),
                    "end_s": round(end, 4),
                    "queue_wait_ms": None if self.closed else round(max(0.0, start - a.nominal_s) * 1000, 2),
                    "prompt_tokens": d.get("tokens_evaluated"),
                    "completion_tokens": d.get("tokens_predicted"),
                    "error": err,
                }
                with self._lock:
                    self.rows.append(row)

    def _client_done(self, c: int) -> None:
        if not self._stop.is_set():
            with self._lock:
                self.exhausted = True
            log.warning("background client %d exhausted its schedule before the focal episode ended", c)

    def start(self) -> None:
        self.t0 = time.perf_counter()
        self._threads = [threading.Thread(target=self._run_client, args=(c,), daemon=True) for c in range(N_BG_CLIENTS)]
        for t in self._threads:
            t.start()

    def stop(self) -> float:
        """Stop issuing, wait for in-flight requests (drain). Returns drain seconds. Appends bg rows to log."""
        t = time.perf_counter()
        self._stop.set()
        for th in self._threads:
            th.join()
        self.log_path.parent.mkdir(parents=True, exist_ok=True)
        with open(self.log_path, "a", encoding="utf-8") as f:
            for row in sorted(self.rows, key=lambda r: (r["client"], r["j"])):
                f.write(canonical_json(row) + "\n")
        return time.perf_counter() - t
