"""Episode environment with the E1-v3 bounded compound perturbation wrapped *around* the pure tools.

E0 (``perturb=False``): canonical list order (ascending identity key), no faults.
E1-v3 (``perturb=True``):

* Fault decision on the k-th *eligible* attempt (0-based; eligible = ``validate_call(call) is None``, i.e. known
  tool with schema-valid args; domain errors such as ``not_found`` are still eligible). The decision is made
  BEFORE the state transition; a faulted attempt returns ``{"error": "transient", "retryable": true}`` and leaves
  the state untouched. Fault iff ``n_faults < max_faults`` and either ``k in fault_schedule`` (if given) or
  ``unit_float(env_seed, "fault", k) < p``.
* List results (``{"items": [...]}``) are reordered; items and identities are untouched. Default order: ascending
  ``sha256(f"{env_seed}|{identity}")`` (ties by identity) — a fixed total order on identities for the whole
  episode, so the same objects appear in the same relative order in every list call. ``order_fn(tool, items)``
  overrides this (tests use it to enumerate orderings).

``info["list_permuted"]`` is True iff the returned order differs from the canonical one.
"""

from __future__ import annotations

import copy
import hashlib
from collections.abc import Callable
from typing import Any

from agentvar.env.clock import VirtualClock
from agentvar.env.task import Call, Response, State
from agentvar.env.tools import SPECS_BY_NAME, call_tool, validate_call
from agentvar.seeds import unit_float

TRANSIENT: Response = {"error": "transient", "retryable": True}
OrderFn = Callable[[str, list[dict[str, Any]]], list[dict[str, Any]]]


def _identity(tool: str, item: dict[str, Any]) -> str:
    key = SPECS_BY_NAME[tool].identity_key
    assert key is not None
    return str(item[key])


def hash_order(env_seed: int, tool: str, items: list[dict[str, Any]]) -> list[dict[str, Any]]:
    def k(it: dict[str, Any]) -> tuple[str, str]:
        ident = _identity(tool, it)
        return hashlib.sha256(f"{env_seed}|{ident}".encode()).hexdigest(), ident

    return sorted(items, key=k)


class EpisodeEnv:
    def __init__(
        self,
        initial_state: State,
        *,
        perturb: bool,
        env_seed: int,
        p: float = 0.10,
        max_faults: int = 2,
        fault_schedule: set[int] | None = None,
        order_fn: OrderFn | None = None,
    ) -> None:
        self.state: State = copy.deepcopy(initial_state)
        self.perturb = perturb
        self.env_seed = env_seed
        self.p = p
        self.max_faults = max_faults
        self.fault_schedule = None if fault_schedule is None else frozenset(fault_schedule)
        self.order_fn = order_fn
        self.clock = VirtualClock()
        self.n_attempts = 0
        self.n_eligible = 0
        self.n_faults = 0

    def _should_fault(self, k: int) -> bool:
        if not self.perturb or self.n_faults >= self.max_faults:
            return False
        if self.fault_schedule is not None:
            return k in self.fault_schedule
        return unit_float(self.env_seed, "fault", k) < self.p

    def _reorder(self, tool: str, items: list[dict[str, Any]]) -> list[dict[str, Any]]:
        if self.order_fn is not None:
            out = list(self.order_fn(tool, list(items)))
        else:
            out = hash_order(self.env_seed, tool, items)
        if sorted(_identity(tool, x) for x in out) != sorted(_identity(tool, x) for x in items):
            raise ValueError("order_fn must return a permutation of the given items")
        return out

    def step(self, call: Call) -> tuple[Response, dict[str, Any]]:
        if call.tool == "finish":
            raise ValueError("'finish' is not a tool attempt; handle it in the caller")
        attempt_idx = self.n_attempts
        self.n_attempts += 1
        virtual_time = self.clock.advance()
        eligible = validate_call(call) is None
        info: dict[str, Any] = {
            "attempt_idx": attempt_idx,
            "eligible": eligible,
            "fault": False,
            "list_permuted": False,
            "virtual_time": virtual_time,
        }
        if eligible:
            k = self.n_eligible
            self.n_eligible += 1
            if self._should_fault(k):
                self.n_faults += 1
                info["fault"] = True
                return dict(TRANSIENT), info
        self.state, response = call_tool(self.state, call)
        spec = SPECS_BY_NAME.get(call.tool)
        if self.perturb and spec is not None and spec.returns_list and "items" in response:
            canonical = response["items"]
            reordered = self._reorder(call.tool, canonical)
            info["list_permuted"] = [_identity(call.tool, x) for x in reordered] != [
                _identity(call.tool, x) for x in canonical
            ]
            response = {**response, "items": reordered}
        return response, info
