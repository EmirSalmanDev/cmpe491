"""Framework-free agent loop (PROTOCOL §3).

Each LLM call produces one JSON action ``{"tool": ..., "args": {...}}`` constrained by a fixed json_schema.
Budgets: 12 tool-call attempts (faulted/rejected ones included), <=2 parse re-generations per step,
<=30 LLM calls per episode, <=256 output tokens per call. History is rendered with the model's chat
template via the server (``/apply-template``); assistant turns are the *canonical* JSON of the parsed action.
"""

from __future__ import annotations

import json
import pathlib
import time
from collections.abc import Callable, Sequence
from dataclasses import dataclass, field
from typing import Any, Protocol

from agentvar.env.task import Call, Task
from agentvar.serving.client import InfraError, LlamaClient, LLMResult
from agentvar.serving.params import action_schema, canonical_json, sha256_text

MAX_TOOL_ATTEMPTS = 12
MAX_PARSE_RETRIES = 2
MAX_LLM_CALLS = 30
SYSTEM_TEMPLATE = (pathlib.Path(__file__).parent / "prompts" / "system.txt").read_text(encoding="utf-8")


class ToolSpecLike(Protocol):
    name: str
    description: str
    parameters: dict[str, Any]


class EnvLike(Protocol):
    state: dict[str, Any]
    n_faults: int

    def step(self, call: Call) -> tuple[dict[str, Any], dict[str, Any]]: ...


def render_system_prompt(tool_specs: Sequence[ToolSpecLike]) -> str:
    tools = [{"name": t.name, "description": t.description, "parameters": t.parameters} for t in tool_specs]
    return SYSTEM_TEMPLATE.replace("{tools}", canonical_json(tools))


def parse_action(text: str) -> tuple[Call | None, str | None]:
    """Strict parse: exactly one JSON object with keys {tool: str, args: object}."""
    try:
        obj = json.loads(text.strip())
    except json.JSONDecodeError as e:
        return None, f"invalid JSON: {e.msg}"
    if not isinstance(obj, dict) or set(obj) != {"tool", "args"}:
        return None, 'expected an object with exactly the keys "tool" and "args"'
    if not isinstance(obj["tool"], str) or not isinstance(obj["args"], dict):
        return None, '"tool" must be a string and "args" an object'
    return Call(obj["tool"], obj["args"]), None


def canonical_action(call: Call) -> str:
    return canonical_json({"tool": call.tool, "args": call.args})


@dataclass
class EpisodeResult:
    outcome: str
    success: bool
    stop_reason: str
    n_tool_attempts: int = 0
    n_llm_calls: int = 0
    total_tokens: int = 0
    prompt_tokens_total: int = 0
    faults_injected: int = 0
    action_sequence: list[str] = field(default_factory=list)
    verifier_details: dict[str, Any] = field(default_factory=dict)
    infra_error: str | None = None
    system_prompt_sha256: str = ""
    json_schema_sha256: str = ""
    wall_ms: float = 0.0


# step logger receives a dict with the per-call fields of StepRow (minus the episode header)
StepLogger = Callable[[dict[str, Any]], None]


def run_agent(
    task: Task,
    env: EnvLike,
    client: LlamaClient,
    *,
    tool_specs: Sequence[ToolSpecLike],
    decoding: str,
    seed_for_call: Callable[[int], int],
    log_step: StepLogger,
    virtual_time: Callable[[], int | None] = lambda: None,
) -> EpisodeResult:
    t_start = time.perf_counter()
    system = render_system_prompt(tool_specs)
    schema = action_schema([t.name for t in tool_specs])
    res = EpisodeResult(
        outcome="",
        success=False,
        stop_reason="",
        system_prompt_sha256=sha256_text(system),
        json_schema_sha256=sha256_text(canonical_json(schema)),
    )
    initial_state = json.loads(json.dumps(env.state))  # deep copy for the verifier
    messages: list[dict[str, str]] = [
        {"role": "system", "content": system},
        {"role": "user", "content": f"Task: {task.instruction}"},
    ]
    step_retries = 0

    def finish(outcome: str, reason: str) -> EpisodeResult:
        res.outcome, res.stop_reason = outcome, reason
        res.success = outcome == "success"
        res.faults_injected = env.n_faults
        res.wall_ms = (time.perf_counter() - t_start) * 1000.0
        return res

    while True:
        # After the 12th tool attempt the agent still gets LLM calls to say "finish" (finish is not a tool
        # attempt); any further tool call is not executed and ends the episode with fail_budget (DECISIONS Phase 3).
        if res.n_llm_calls >= MAX_LLM_CALLS:
            return finish("fail_budget", "llm_calls")
        call_idx = res.n_llm_calls
        seed = seed_for_call(call_idx)
        try:
            prompt = client.apply_template(messages)
            out: LLMResult = client.complete(prompt, decoding, seed, json_schema=schema)  # type: ignore[arg-type]
        except InfraError as e:
            res.infra_error = str(e)
            return finish("infra_error", "infra")
        res.n_llm_calls += 1
        res.total_tokens += out.completion_tokens
        res.prompt_tokens_total += out.prompt_tokens
        row: dict[str, Any] = {
            "step": res.n_tool_attempts,
            "llm_call_idx": call_idx,
            "decode_seed": seed,
            "prompt_sha256": sha256_text(prompt),
            "request_sha256": out.request_sha256,
            "prompt_tokens": out.prompt_tokens,
            "completion": {
                "text": out.text,
                "tokens": out.completion_tokens,
                "stop_type": out.stop_type,
                "top_logprobs": out.top_logprobs,
            },
            "id_slot": out.id_slot,
            "timings": out.timings,
            "active_slots_samples": out.active_slots_samples,
            "active_at_start": out.active_at_start,
            "bg_inflight": out.bg_inflight,
            "wall_ms": out.wall_ms,
            "tool_call": None,
            "observation": None,
        }
        if out.context_exceeded:
            row["parse"] = {"ok": False, "retries": step_retries, "error": "context_exceeded"}
            row["virtual_time"] = virtual_time()
            log_step(row)
            return finish("fail_budget", "context")

        call, err = parse_action(out.text)
        if call is None:
            row["parse"] = {"ok": False, "retries": step_retries, "error": err}
            row["virtual_time"] = virtual_time()
            log_step(row)
            if step_retries >= MAX_PARSE_RETRIES:
                return finish("fail_parse", "parse_retries")
            step_retries += 1
            messages.append({"role": "assistant", "content": out.text})
            messages.append(
                {
                    "role": "user",
                    "content": "Observation: " + canonical_json({"error": "invalid_action", "message": err}),
                }
            )
            continue

        row["parse"] = {"ok": True, "retries": step_retries, "error": None}
        step_retries = 0
        row["tool_call"] = {"name": call.tool, "args_canonical": canonical_json(call.args)}
        if call.tool != "finish" and res.n_tool_attempts >= MAX_TOOL_ATTEMPTS:
            row["virtual_time"] = virtual_time()
            log_step(row)
            return finish("fail_budget", "tool_attempts")
        if call.tool == "finish":
            row["virtual_time"] = virtual_time()
            log_step(row)
            ok, details = task.verify(env.state, initial_state)
            res.verifier_details = details
            return finish("success" if ok else "fail_verifier", "finish")

        response, info = env.step(call)
        res.n_tool_attempts += 1
        res.action_sequence.append(canonical_action(call))
        obs_text = canonical_json(response)
        row["observation"] = {
            "text": obs_text,
            "text_sha256": sha256_text(obs_text),
            "fault": bool(info.get("fault", False)),
            "list_permuted": bool(info.get("list_permuted", False)),
            "eligible": bool(info.get("eligible", False)),
        }
        row["virtual_time"] = info.get("virtual_time", virtual_time())
        log_step(row)
        messages.append({"role": "assistant", "content": canonical_action(call)})
        messages.append({"role": "user", "content": "Observation: " + obs_text})
