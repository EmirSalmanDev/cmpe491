"""Single HTTP client for focal LLM calls (PROTOCOL §3).

* One request per call, built by :func:`agentvar.serving.params.build_completion_request`
  (``cache_prompt=false``, fixed ``n_probs``, explicit sampler chain, per-call seed).
* **No hidden retries.** Transport errors/timeouts raise :class:`InfraError`; the caller decides
  (``infra_error`` policy: the whole episode is re-run with the same seeds and both records are kept).
* Context overflow is not an infra error: it is reported as ``LLMResult.context_exceeded``.
"""

from __future__ import annotations

import contextlib
import time
from collections.abc import Callable
from dataclasses import dataclass, field
from typing import Any

import httpx

from agentvar.serving.params import Decoding, build_completion_request, canonical_json, sha256_text

DEFAULT_URL = "http://127.0.0.1:8080"


class InfraError(RuntimeError):
    """Server unreachable, timeout, 5xx or malformed response."""


@dataclass
class LLMResult:
    text: str
    completion_tokens: int
    prompt_tokens: int
    stop_type: str
    top_logprobs: list[list[Any]]  # per generated token: [token, logprob, [[cand, logprob], ...]]
    id_slot: int | None
    request_sha256: str  # canonical request body (incl. prompt)
    timings: dict[str, Any] = field(default_factory=dict)
    wall_ms: float = 0.0
    context_exceeded: bool = False
    active_slots_samples: list[int] | None = None  # /slots processing counts sampled during the call
    active_at_start: int | None = None  # processing slots just before the request was sent
    bg_inflight: int | None = None  # background requests in flight when the request was sent


def _compact_probs(probs: list[dict[str, Any]] | None) -> list[list[Any]]:
    out: list[list[Any]] = []
    for p in probs or []:
        cands = [[c.get("token"), c.get("logprob")] for c in (p.get("top_logprobs") or [])]
        out.append([p.get("token"), p.get("logprob"), cands])
    return out


class LlamaClient:
    def __init__(
        self,
        base_url: str = DEFAULT_URL,
        timeout_s: float = 600.0,
        *,
        sampler: Any | None = None,
        bg_inflight_fn: Callable[[], int] | None = None,
        n_probs: int | None = None,
        prompt_store: Any | None = None,
    ) -> None:
        """``sampler``: a SlotSampler-like context manager (``samples``, ``at_start``), used in S0 and S1 alike."""
        self.base_url = base_url
        self.http = httpx.Client(base_url=base_url, timeout=timeout_s)
        self.sampler = sampler
        self.bg_inflight_fn = bg_inflight_fn
        self.n_probs = n_probs  # None -> protocol default N_PROBS; overridden only in calibration (PROTOCOL §5 d)
        self.prompt_store = prompt_store  # optional dir: content-addressed copies of rendered prompts (calib/diag)

    def close(self) -> None:
        self.http.close()

    def _store_prompt(self, prompt: str) -> None:
        import pathlib

        d = pathlib.Path(self.prompt_store)
        d.mkdir(parents=True, exist_ok=True)
        f = d / f"{sha256_text(prompt)}.txt"
        if not f.exists():
            f.write_text(prompt, encoding="utf-8")

    def apply_template(self, messages: list[dict[str, str]]) -> str:
        try:
            r = self.http.post("/apply-template", json={"messages": messages})
            r.raise_for_status()
            return r.json()["prompt"]
        except (httpx.HTTPError, KeyError, ValueError) as e:
            raise InfraError(f"apply-template failed: {e!r}") from e

    def complete(
        self,
        prompt: str,
        decoding: Decoding,
        seed: int,
        *,
        json_schema: dict[str, Any] | None = None,
    ) -> LLMResult:
        kw: dict[str, Any] = {} if self.n_probs is None else {"n_probs": self.n_probs}
        body = build_completion_request(prompt, decoding, seed, json_schema=json_schema, **kw)
        if self.prompt_store is not None:
            self._store_prompt(prompt)
        req_sha = sha256_text(canonical_json(body))
        bg = self.bg_inflight_fn() if self.bg_inflight_fn else None
        cm = self.sampler if self.sampler is not None else contextlib.nullcontext()
        t0 = time.perf_counter()
        try:
            with cm:
                r = self.http.post("/completion", json=body)
        except httpx.HTTPError as e:
            raise InfraError(f"completion transport error: {e!r}") from e
        wall_ms = (time.perf_counter() - t0) * 1000.0
        telem = {
            "active_slots_samples": list(self.sampler.samples) if self.sampler is not None else None,
            "active_at_start": self.sampler.at_start if self.sampler is not None else None,
            "bg_inflight": bg,
        }
        if r.status_code == 400:
            try:
                err = r.json().get("error", {})
            except ValueError:
                err = {}
            if err.get("type") == "exceed_context_size_error":
                return LLMResult(
                    text="",
                    completion_tokens=0,
                    prompt_tokens=int(err.get("n_prompt_tokens", 0)),
                    stop_type="context",
                    top_logprobs=[],
                    id_slot=None,
                    request_sha256=req_sha,
                    wall_ms=wall_ms,
                    context_exceeded=True,
                    **telem,
                )
        if r.status_code != 200:
            raise InfraError(f"completion HTTP {r.status_code}: {r.text[:300]}")
        try:
            d = r.json()
            return LLMResult(
                text=d["content"],
                completion_tokens=int(d["tokens_predicted"]),
                prompt_tokens=int(d["tokens_evaluated"]),
                stop_type=str(d.get("stop_type", "")),
                top_logprobs=_compact_probs(d.get("completion_probabilities")),
                id_slot=d.get("id_slot"),
                request_sha256=req_sha,
                timings=d.get("timings", {}),
                wall_ms=wall_ms,
                **telem,
            )
        except (KeyError, ValueError, TypeError) as e:
            raise InfraError(f"malformed completion response: {e!r}") from e
