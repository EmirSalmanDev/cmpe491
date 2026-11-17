"""Render episodes from a JSONL log as human-readable Markdown (docs/samples/)."""

from __future__ import annotations

import argparse
import pathlib
import sys
from collections import defaultdict

from agentvar.tracelog.writer import read_jsonl


def render_episode(ep: dict, steps: list[dict]) -> str:
    """Markdown view of one episode. Tolerates missing optional fields (e.g. synthetic test rows)."""
    c = ep["cell"]
    g = ep.get
    model = g("model") or {}
    lines = [
        f"# {ep['run_id']}",
        "",
        f"- task `{ep['task_id']}` ({g('difficulty', '?')}), cell D{c['D']}S{c['S']}E{c['E']}, rep {ep['rep']}, "
        f"domain `{g('domain', '?')}`",
        f"- **outcome: {ep['outcome']}** (stop: {g('stop_reason', '?')}), tool attempts {g('n_tool_attempts', '?')}, "
        f"LLM calls {g('n_llm_calls', '?')}, completion tokens {g('total_tokens', '?')}, "
        f"faults {g('faults_injected', '?')}",
        f"- model {model.get('name', '?')} {model.get('quant', '')}, git {str(g('git_sha', '?'))[:12]}, "
        f"config {str(g('config_hash', '?'))[:12]}",
        f"- verifier: `{g('verifier_details', {})}`",
        "",
        "| call | step | completion | parse | observation |",
        "|---|---|---|---|---|",
    ]
    for s in sorted(steps, key=lambda s: s["llm_call_idx"]):
        obs = s.get("observation")
        obs_txt = "—" if not obs else obs.get("text", "")[:300] + (" **[FAULT]**" if obs.get("fault") else "")
        prs = s.get("parse") or {"ok": True}
        parse = "ok" if prs.get("ok") else f"FAIL ({prs.get('error')})"
        comp = s["completion"]["text"].replace("|", "\\|").replace("\n", " ")
        lines.append(
            f"| {s['llm_call_idx']} | {s.get('step', '?')} | `{comp}` | {parse} | {obs_txt.replace('|', '\\|')} |"
        )
    return "\n".join(lines) + "\n"


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("jsonl")
    ap.add_argument("--out", default="docs/samples")
    ap.add_argument("--limit", type=int, default=5)
    a = ap.parse_args()
    rows = read_jsonl(a.jsonl)
    steps: dict[str, list[dict]] = defaultdict(list)
    eps = []
    for r in rows:
        (eps.append(r) if r["type"] == "episode" else steps[r["run_id"]].append(r))
    out = pathlib.Path(a.out)
    out.mkdir(parents=True, exist_ok=True)
    for ep in eps[: a.limit]:
        (out / f"{ep['run_id']}.md").write_text(render_episode(ep, steps[ep["run_id"]]), encoding="utf-8")
        print(out / f"{ep['run_id']}.md")
    return 0


if __name__ == "__main__":
    sys.exit(main())
