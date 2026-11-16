"""Model-free episode runner for oracles and broken solutions (same budget rules as the agent loop)."""

from __future__ import annotations

from typing import Any

from agentvar.env.faults import EpisodeEnv
from agentvar.env.task import ObsEntry, OraclePolicy

MAX_ATTEMPTS = 12


def run_calls_policy(policy: OraclePolicy, env: EpisodeEnv, max_attempts: int = MAX_ATTEMPTS) -> dict[str, Any]:
    """Run ``policy`` against ``env`` until it returns ``finish`` or the attempt budget is spent.

    ``finish`` is not an attempt; faulted and invalid attempts count toward ``max_attempts``.
    ``finished`` is False iff the policy still wanted to act when the budget ran out.
    """
    history: list[ObsEntry] = []
    infos: list[dict[str, Any]] = []
    finished = False
    while True:
        call = policy(history)
        if call.tool == "finish":
            finished = True
            break
        if env.n_attempts >= max_attempts:
            break
        response, info = env.step(call)
        history.append((call, response))
        infos.append(info)
    return {
        "final_state": env.state,
        "n_attempts": env.n_attempts,
        "history": history,
        "infos": infos,
        "finished": finished,
    }
