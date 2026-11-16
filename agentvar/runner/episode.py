"""Run one focal episode (task, cell, rep, domain) at S0 or S1 and log it (PROTOCOL §2, §3, §5, §6).

Per focal episode: wait until the server is idle (no processing slot) -> /metrics snapshot -> (S1) generate the
nominal background schedule from the ``bg`` seed, write it, start the 3 background clients, wait a fixed lead
time -> run the agent with /slots sampling around every focal LLM call (S0 and S1 alike) -> (S1) stop and drain
the background clients -> wait idle -> /metrics snapshot -> episode summary row.
Odak episodlar birbirine yük oluşturmaz: exactly one focal episode runs at a time.
"""

from __future__ import annotations

import json
import pathlib
import time
from dataclasses import asdict
from typing import Any

from agentvar.agent.loop import run_agent
from agentvar.env.faults import EpisodeEnv
from agentvar.env.task import Task
from agentvar.env.tools import TOOL_SPECS
from agentvar.runner.context import CLEAN_TREE_DOMAINS, RunContext
from agentvar.seeds import decode_seed, episode_seeds
from agentvar.serving.client import LlamaClient
from agentvar.serving.load import BackgroundLoad, load_pool, make_schedule
from agentvar.serving.telemetry import SlotSampler, metrics_snapshot, wait_idle
from agentvar.tracelog.schema import Cell, EpisodeRow, Header, Seeds, StepRow
from agentvar.tracelog.writer import JsonlWriter

# Protocol S1 = closed-loop (3 background requests always in flight), Phase 2 review M2 (DECISIONS 2026-11-17).
# Poisson mode is kept for the recorded Phase 2 calibration runs.
DEFAULT_LOAD: dict[str, Any] = {"mode": "closed", "rate_per_s": None, "horizon_s": 900.0, "lead_s": 1.0}


def run_id_for(domain: str, block: int, task_id: str, cell: Cell, rep: int, attempt: int) -> str:
    return f"{domain}-b{block}-{task_id}-{cell.label}-r{rep}-a{attempt}"


class EpisodeRunner:
    """Holds the per-block resources (client, sampler, writer, rendered background prompts)."""

    def __init__(
        self,
        ctx: RunContext,
        out_dir: pathlib.Path,
        load_cfg: dict[str, Any] | None = None,
        *,
        n_probs: int | None = None,
        prompt_store: pathlib.Path | None = None,
    ) -> None:
        self.ctx = ctx
        self.out_dir = out_dir
        self.load_cfg = {**DEFAULT_LOAD, **(load_cfg or {})}
        self.sampler = SlotSampler(ctx.server_url)
        self.client = LlamaClient(ctx.server_url, sampler=self.sampler, n_probs=n_probs, prompt_store=prompt_store)
        self.writer = JsonlWriter(out_dir / "episodes.jsonl")
        self.bg_log = out_dir / "bg.jsonl"
        self._pool: dict[str, dict[str, Any]] | None = None
        self._rendered: dict[str, str] = {}

    def _bg_prompts(self) -> tuple[dict[str, dict[str, Any]], dict[str, str]]:
        if self._pool is None:
            pool = load_pool()
            self._pool = {p["id"]: p for p in pool}
            self._rendered = {p["id"]: self.client.apply_template(p["messages"]) for p in pool}
        return self._pool, self._rendered

    def close(self) -> None:
        self.writer.close()
        self.sampler.close()
        self.client.close()

    def run(self, task: Task, cell: Cell, rep: int, *, domain: str, block: int, attempt: int = 0) -> EpisodeRow:
        ctx = self.ctx
        if domain in CLEAN_TREE_DOMAINS and ctx.git_sha.endswith("-dirty"):
            raise RuntimeError(f"domain {domain!r} requires a clean git tree (review N1)")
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
        load_info: dict[str, Any] = {"S": cell.S}
        load_info["idle_wait_before_s"] = round(wait_idle(ctx.server_url), 3)
        load_info["metrics_before"] = metrics_snapshot(ctx.server_url)

        bg: BackgroundLoad | None = None
        if cell.S == 1:
            pool, rendered = self._bg_prompts()
            mode = self.load_cfg["mode"]
            sched = make_schedule(
                base["bg"], self.load_cfg["rate_per_s"], self.load_cfg["horizon_s"], sorted(pool), mode=mode
            )
            sdir = self.out_dir / "bg_schedule"
            sdir.mkdir(parents=True, exist_ok=True)
            (sdir / f"{header.run_id}.json").write_text(json.dumps([asdict(a) for a in sched]))
            bg = BackgroundLoad(
                ctx.server_url, sched, pool, rendered, self.bg_log, header.run_id, closed=mode == "closed"
            )
            load_info.update({k: self.load_cfg[k] for k in ("mode", "rate_per_s", "horizon_s", "lead_s")})
            bg.start()
            time.sleep(self.load_cfg["lead_s"])
            self.client.bg_inflight_fn = lambda: bg.inflight
        else:
            self.client.bg_inflight_fn = lambda: 0

        env = EpisodeEnv(task.initial_state(), perturb=bool(cell.E), env_seed=base["env"])

        def log_step(r: dict[str, Any]) -> None:
            self.writer.write(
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
                    serving={
                        "id_slot": r["id_slot"],
                        "timings": r["timings"],
                        "active_slots_samples": r["active_slots_samples"],
                        "active_at_start": r["active_at_start"],
                        "bg_inflight": r["bg_inflight"],
                    },
                    virtual_time=r["virtual_time"],
                    wall_ms=r["wall_ms"],
                )
            )

        try:
            res = run_agent(
                task,
                env,
                self.client,
                tool_specs=TOOL_SPECS,
                decoding=f"D{cell.D}",
                seed_for_call=lambda k: decode_seed(domain, task.task_id, rep, k),
                log_step=log_step,
            )
        finally:
            if bg is not None:
                load_info["drain_s"] = round(bg.stop(), 3)
                load_info["n_bg_requests"] = len(bg.rows)
                load_info["n_bg_errors"] = sum(1 for r in bg.rows if r["error"])
                load_info["bg_schedule_exhausted"] = bg.exhausted
        load_info["idle_wait_after_s"] = round(wait_idle(ctx.server_url), 3)
        load_info["metrics_after"] = metrics_snapshot(ctx.server_url)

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
            load=load_info,
            wall_ms=res.wall_ms,
        )
        self.writer.write(ep)
        return ep
