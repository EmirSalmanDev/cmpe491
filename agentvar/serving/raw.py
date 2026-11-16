"""Minimal synchronous helpers for llama-server used by Phase 0 scripts (smoke test, model probe).

The full agent client (timeouts logged, infra_error policy, telemetry) arrives in Phase 1
(``agentvar/serving/client.py``). No hidden retries here either.
"""

from __future__ import annotations

from typing import Any

import httpx

DEFAULT_URL = "http://127.0.0.1:8080"


class Server:
    def __init__(self, base_url: str = DEFAULT_URL, timeout: float = 300.0) -> None:
        self.http = httpx.Client(base_url=base_url, timeout=timeout)

    def get(self, path: str) -> httpx.Response:
        return self.http.get(path)

    def apply_template(self, messages: list[dict[str, str]]) -> str:
        r = self.http.post("/apply-template", json={"messages": messages})
        r.raise_for_status()
        return r.json()["prompt"]

    def completion(self, body: dict[str, Any]) -> dict[str, Any]:
        r = self.http.post("/completion", json=body)
        r.raise_for_status()
        return r.json()

    def props(self) -> dict[str, Any]:
        r = self.http.get("/props")
        r.raise_for_status()
        return r.json()
