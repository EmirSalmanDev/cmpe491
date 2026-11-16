"""Seed derivation H(domain, stream, *parts) (PROTOCOL §5).

``H = int(sha256("|".join(parts))[:16], 16) % (2**31 - 1)``. Python's ``hash()`` is never used.
Domains are disjoint: data from one domain is never reused for another purpose (CLAUDE.md rule 4).
"""

from __future__ import annotations

import hashlib

DOMAINS: frozenset[str] = frozenset({"calib", "pilot", "main", "diag", "c2"})
# decode/env/bg are the protocol's episode streams; order = block ordering, sim = known-p simulations.
STREAMS: frozenset[str] = frozenset({"decode", "env", "bg", "order", "sim"})
MODULUS = 2**31 - 1


def _check_part(p: object) -> str:
    if isinstance(p, bool) or not isinstance(p, (str, int)):
        raise TypeError(f"seed parts must be str or int, got {type(p).__name__}")
    s = str(p)
    if "|" in s:
        raise ValueError("seed parts must not contain '|'")
    return s


def H(domain: str, stream: str, *parts: str | int) -> int:
    """Derive a seed in [0, 2**31-1). Example: ``H("main", "decode", "inv_07", 2, 5)``."""
    if domain not in DOMAINS:
        raise ValueError(f"unknown seed domain {domain!r}; allowed {sorted(DOMAINS)}")
    if stream not in STREAMS:
        raise ValueError(f"unknown seed stream {stream!r}; allowed {sorted(STREAMS)}")
    key = "|".join([domain, stream, *(_check_part(p) for p in parts)])
    return int(hashlib.sha256(key.encode("utf-8")).hexdigest()[:16], 16) % MODULUS


def unit_float(seed: int, *parts: str | int) -> float:
    """Deterministic uniform in [0, 1) derived from an integer seed and extra parts (e.g. attempt index)."""
    key = "|".join([str(seed), *(_check_part(p) for p in parts)])
    return int(hashlib.sha256(key.encode("utf-8")).hexdigest()[:16], 16) / 2**64


def episode_seeds(domain: str, task_id: str, rep: int) -> dict[str, int]:
    """Per-episode base seeds. CRN: identical for a (task, rep) across all cells of a domain."""
    return {
        "env": H(domain, "env", task_id, rep),
        "bg": H(domain, "bg", task_id, rep),
    }


def decode_seed(domain: str, task_id: str, rep: int, call_idx: int) -> int:
    """Per-LLM-call sampling seed."""
    return H(domain, "decode", task_id, rep, call_idx)
