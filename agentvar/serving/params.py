"""Fixed request parameters for llama-server's native ``/completion`` endpoint (PROTOCOL §2-§3).

Every focal request is built here so that both decoding levels share the same sampler chain,
the same ``n_probs`` and the same JSON constraint; only temperature/top_p differ between D0 and D1.
"""

from __future__ import annotations

import hashlib
import json
from typing import Any, Literal

Decoding = Literal["D0", "D1"]

# Explicit sampler chain, identical in both decoding levels. Neutral values disable top_k/min_p.
SAMPLERS: tuple[str, ...] = ("top_k", "top_p", "min_p", "temperature")
DECODING: dict[str, dict[str, float]] = {
    "D0": {"temperature": 0.0, "top_p": 1.0},
    "D1": {"temperature": 0.7, "top_p": 0.95},
}
FIXED: dict[str, Any] = {
    "top_k": 0,
    "min_p": 0.0,
    "typical_p": 1.0,
    "repeat_penalty": 1.0,
    "presence_penalty": 0.0,
    "frequency_penalty": 0.0,
    "dry_multiplier": 0.0,
    "xtc_probability": 0.0,
    "mirostat": 0,
    "cache_prompt": False,
    "stream": False,
}
N_PREDICT = 256
N_PROBS = 5  # fixed in every cell; on/off effect is calibrated separately (PROTOCOL §5 d)


def canonical_json(obj: Any) -> str:
    """Canonical JSON: sorted keys, no whitespace, UTF-8 preserved."""
    return json.dumps(obj, sort_keys=True, separators=(",", ":"), ensure_ascii=False)


def sha256_text(text: str) -> str:
    return hashlib.sha256(text.encode("utf-8")).hexdigest()


def action_schema(tool_names: list[str]) -> dict[str, Any]:
    """JSON schema constraining one agent action: {"tool": <name>, "args": {...}}."""
    return {
        "type": "object",
        "properties": {
            "tool": {"type": "string", "enum": [*tool_names, "finish"]},
            "args": {"type": "object"},
        },
        "required": ["tool", "args"],
        "additionalProperties": False,
    }


def build_completion_request(
    prompt: str,
    decoding: Decoding,
    seed: int,
    *,
    json_schema: dict[str, Any] | None = None,
    n_probs: int = N_PROBS,
    n_predict: int = N_PREDICT,
) -> dict[str, Any]:
    """Build the exact JSON body for ``POST /completion``."""
    if decoding not in DECODING:
        raise ValueError(f"unknown decoding level {decoding!r}")
    if not (0 <= seed < 2**31 - 1):
        raise ValueError("seed must be in [0, 2**31-1)")
    body: dict[str, Any] = {
        "prompt": prompt,
        "n_predict": n_predict,
        "seed": seed,
        "n_probs": n_probs,
        "samplers": list(SAMPLERS),
        **FIXED,
        **DECODING[decoding],
    }
    if json_schema is not None:
        body["json_schema"] = json_schema
    return body
