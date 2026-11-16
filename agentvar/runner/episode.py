"""Run one focal episode (task, cell, rep, domain) and log it (PROTOCOL §3, §6).

Phase 1: S0 only. S1 (background load + /slots telemetry) is added in Phase 2.
"""

from __future__ import annotations

from typing import Any

from agentvar.agent.loop import run_agent
from agentvar.env.faults import EpisodeEnv
from agentvar.env.task import Task
from agentvar.env.tools import TOOL_SPECS
from agentvar.runner.context import RunContext
from agentvar.seeds import decode_seed, episode_seeds
from agentvar.serving.client import LlamaClient
from agentvar.tracelog.schema import Cell, EpisodeRow, Header, Seeds, StepRow
from agentvar.tracelog.writer import JsonlWriter


def run_id_for(domain: str, block: int, task_id: str, cell: Cell, rep: int, attempt: int) -> str:
    return f"{domain}-b{block}-{task_id}-{cell.label}-r{rep}-a{attempt}"


def run_episode(
    task: Task,
    cell: Cell,
    rep: int,
    *,
    domain: str,
    block: int,
    ctx: RunContext,
    client: LlamaClient,
    writer: JsonlWriter,
    attempt: int = 0,
) -> EpisodeRow:
    if cell.S != 0:
        raise NotImplementedError("S1 background load arrives in Phase 2")
    base = episode_seeds(domain, task.task_id, rep)
    header = Header(
        run_id=run_id_for(domain, block, task.task_id, cell, rep, attempt),
        config_hash=ctx.config_hash,
        git_sha=ctx.git_sha,
        model=ctx.model,
        server=ctx.server,
        domain=domain,
        block=block,
        cell=cell,
        task_id=task.task_id,
        difficulty=task.difficulty,
        rep=rep,
        attempt=attempt,
    )
    hdr = header.model_dump()
    env = EpisodeEnv(task.initial_state(), perturb=bool(cell.E), env_seed=base["env"])

    def log_step(r: dict[str, Any]) -> None:
        writer.write(
            StepRow(
                **hdr,
                step=r["step"],
                llm_call_idx=r["llm_call_idx"],
                seeds=Seeds(decode_call=r["decode_seed"], env=base["env"], bg=base["bg"]),
                prompt_sha256=r["prompt_sha256"],
                request_sha256=r["request_sha256"],
                prompt_tokens=r["prompt_tokens"],
                completion=r["completion"],
                parse=r["parse"],
                tool_call=r["tool_call"],
                observation=r["observation"],
                serving={"id_slot": r["id_slot"], "timings": r["timings"]},
                virtual_time=r["virtual_time"],
                wall_ms=r["wall_ms"],
            )
        )

    res = run_agent(
        task,
        env,
        client,
        tool_specs=TOOL_SPECS,
        decoding=f"D{cell.D}",
        seed_for_call=lambda k: decode_seed(domain, task.task_id, rep, k),
        log_step=log_step,
    )
    ep = EpisodeRow(
        **hdr,
        seeds=Seeds(decode_call=None, env=base["env"], bg=base["bg"]),
        outcome=res.outcome,  # type: ignore[arg-type]
        success=res.success,
        n_tool_attempts=res.n_tool_attempts,
        n_llm_calls=res.n_llm_calls,
        total_tokens=res.total_tokens,
        prompt_tokens_total=res.prompt_tokens_total,
        faults_injected=res.faults_injected,
        action_sequence_canonical=res.action_sequence,
        verifier_details=res.verifier_details,
        stop_reason=res.stop_reason,
        infra_error=res.infra_error,
        system_prompt_sha256=res.system_prompt_sha256,
        json_schema_sha256=res.json_schema_sha256,
        wall_ms=res.wall_ms,
    )
    writer.write(ep)
    return ep
