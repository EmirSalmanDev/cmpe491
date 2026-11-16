"""Task contract shared by the environment, the agent loop, the runner and the tests.

A task has five parts (PROTOCOL §4): initial_state, instruction, verify, oracle, broken_solutions.
State is a plain JSON-serialisable dict; tools are pure ``tool(state, args) -> (new_state, response)``.
"""

from __future__ import annotations

from collections.abc import Callable
from dataclasses import dataclass, field
from typing import Any, Literal

State = dict[str, Any]
Response = dict[str, Any]
Difficulty = Literal["easy", "medium", "hard"]


@dataclass(frozen=True)
class Call:
    """One tool call. ``tool == "finish"`` ends the episode."""

    tool: str
    args: dict[str, Any] = field(default_factory=dict)


# An observation history entry: the call that was attempted and the (possibly faulted) response.
ObsEntry = tuple[Call, Response]
# Oracle policy: given the history so far (including faulted attempts), return the next call,
# or Call("finish") when done. A fixed list oracle is wrapped into a policy by ``as_policy``.
OraclePolicy = Callable[[list[ObsEntry]], Call]
Verifier = Callable[[State, State], tuple[bool, dict[str, Any]]]


@dataclass(frozen=True)
class Task:
    task_id: str
    domain: str  # files | inventory | calendar | mixed
    difficulty: Difficulty
    instruction: str  # English
    initial_state: Callable[[], State]
    verify: Verifier  # (final_state, initial_state) -> (success, details)
    oracle: list[Call] | OraclePolicy
    broken_solutions: dict[str, list[Call]]
    split: Literal["main", "pilot", "example"] = "main"
    structure: str = ""  # one-line structure tag (docs/TASKS.md)


def as_policy(oracle: list[Call] | OraclePolicy) -> OraclePolicy:
    """Wrap a fixed call list into a policy that retries a call after a transient error."""
    if callable(oracle):
        return oracle
    calls = list(oracle)

    def policy(history: list[ObsEntry]) -> Call:
        done = sum(1 for _, resp in history if resp.get("error") != "transient")
        return calls[done] if done < len(calls) else Call("finish")

    return policy
