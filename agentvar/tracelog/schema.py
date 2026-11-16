"""JSONL log schema (PROTOCOL §6). Bump SCHEMA_VERSION on any change.

v1 (Phase 1): initial. v2 (Phase 2): ``serving.active_at_start``; episode ``load`` block (S level, bg rate,
bg request counts, idle/drain waits, /metrics snapshots).
"""

from __future__ import annotations

from typing import Any, Literal

from pydantic import BaseModel, ConfigDict

SCHEMA_VERSION = 2
Outcome = Literal["success", "fail_verifier", "fail_budget", "fail_parse", "infra_error"]


class _Strict(BaseModel):
    model_config = ConfigDict(extra="forbid")


class ModelInfo(_Strict):
    name: str
    file_sha256: str
    quant: str


class ServerInfo(_Strict):
    commit: str
    flags_hash: str


class Cell(_Strict):
    D: Literal[0, 1]
    S: Literal[0, 1]
    E: Literal[0, 1]

    @property
    def label(self) -> str:
        return f"D{self.D}S{self.S}E{self.E}"


class Seeds(_Strict):
    decode_call: int | None
    env: int
    bg: int


class Completion(_Strict):
    text: str
    tokens: int
    stop_type: str
    top_logprobs: list[list[Any]]


class Parse(_Strict):
    ok: bool
    retries: int  # parse retries already used for this step before this call
    error: str | None = None


class ToolCall(_Strict):
    name: str
    args_canonical: str


class Observation(_Strict):
    text: str
    text_sha256: str
    fault: bool
    list_permuted: bool
    eligible: bool


class Serving(_Strict):
    active_slots_samples: list[int] | None = None
    active_at_start: int | None = None
    bg_inflight: int | None = None
    queue_wait_ms: float | None = None
    id_slot: int | None = None
    timings: dict[str, Any] = {}


class Header(_Strict):
    """Fields shared by step and episode rows of one episode."""

    run_id: str
    schema_version: int = SCHEMA_VERSION
    config_hash: str
    git_sha: str
    model: ModelInfo
    server: ServerInfo
    domain: str
    block: int
    cell: Cell
    task_id: str
    difficulty: str
    rep: int
    attempt: int = 0  # 0 = first run; >0 = infra_error re-run with the same seeds


class StepRow(Header):
    type: Literal["step"] = "step"
    step: int  # tool-attempt index this LLM call is producing (0-based)
    llm_call_idx: int
    seeds: Seeds
    prompt_sha256: str
    request_sha256: str
    prompt_tokens: int
    completion: Completion
    parse: Parse
    tool_call: ToolCall | None
    observation: Observation | None
    serving: Serving
    virtual_time: int | None
    wall_ms: float


class EpisodeRow(Header):
    type: Literal["episode"] = "episode"
    seeds: Seeds
    outcome: Outcome
    success: bool
    n_tool_attempts: int
    n_llm_calls: int
    total_tokens: int
    prompt_tokens_total: int
    faults_injected: int
    action_sequence_canonical: list[str]
    verifier_details: dict[str, Any]
    stop_reason: str
    infra_error: str | None = None
    system_prompt_sha256: str
    json_schema_sha256: str
    load: dict[str, Any] = {}
    wall_ms: float
