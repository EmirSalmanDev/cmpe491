"""Calibration package (PROTOCOL §5 a-e), domain ``calib``. Never used in the confirmatory analysis.

Subcommands
  episodes  run focal episodes (task x cell x rep x repeat) -> runs/calib/<check>/episodes.jsonl (resumable)
  single    single-call checks over stored focal prompts -> runs/calib/<check>/calls.jsonl
            modes: replay (D0 + D1 fixed seed, protocol n_probs), nprobs (n_probs 0 vs 5),
                   history (none / short / long preceding request),
                   overlap (mechanism check: D0 focal call alone vs with 3 long background prefills
                            started 0.0 s / staggered 0.3-0.9 s after the focal request)
Repeats of the same (task, cell, rep) use ``block = repeat index`` so run ids stay unique while seeds are equal.
"""

from __future__ import annotations

import argparse
import json
import sys
import threading
import time

from agentvar.env.tasks import all_tasks
from agentvar.env.tools import TOOL_SPECS
from agentvar.runner.context import ROOT, RunContext
from agentvar.runner.episode import EpisodeRunner
from agentvar.runner.sanity import parse_cell
from agentvar.seeds import H
from agentvar.serving.client import LlamaClient
from agentvar.serving.load import load_pool
from agentvar.serving.params import action_schema, sha256_text
from agentvar.serving.telemetry import SlotSampler, wait_idle
from agentvar.tracelog.writer import JsonlWriter, read_jsonl

CALIB = ROOT / "runs" / "calib"
PROMPTS = CALIB / "prompts"


def cmd_episodes(a: argparse.Namespace) -> int:
    ctx = RunContext.load(a.config)
    out = CALIB / a.check
    out.mkdir(parents=True, exist_ok=True)
    (out / "server_cmd.txt").write_text((ROOT / "runs/server/server_cmd.txt").read_text())
    done = set()
    if (out / "episodes.jsonl").exists():
        done = {r["run_id"] for r in read_jsonl(out / "episodes.jsonl") if r["type"] == "episode"}
    load = dict(ctx.config.get("load") or {})
    if a.rate is not None:
        load["rate_per_s"] = a.rate
        load["mode"] = "poisson"
    if a.closed:
        load["mode"] = "closed"
    runner = EpisodeRunner(ctx, out, load, n_probs=a.n_probs, prompt_store=PROMPTS)
    tasks = {t.task_id: t for t in all_tasks()}
    try:
        for repeat in range(a.repeats):
            for task_id in a.tasks:
                for label in a.cells:
                    for rep in a.reps:
                        cell = parse_cell(label)
                        rid = f"calib-b{repeat}-{task_id}-{cell.label}-r{rep}-a0"
                        if rid in done:
                            continue
                        ep = runner.run(tasks[task_id], cell, rep, domain="calib", block=repeat)
                        print(f"[{a.check}] {rid}: {ep.outcome} calls={ep.n_llm_calls} {ep.wall_ms:.0f} ms", flush=True)
    finally:
        runner.close()
    return 0


def _stored_prompts(limit: int) -> list[str]:
    """The single-call prompt set is frozen on first use (runs/calib/single_prompts.json) so that every
    single-call check (e.g. replay at --parallel 4 and at --parallel 1) uses exactly the same prompts."""
    frozen = CALIB / "single_prompts.json"
    if not frozen.exists():
        shas = sorted(f.stem for f in PROMPTS.glob("*.txt"))[:limit]
        frozen.write_text(json.dumps(shas, indent=1))
    shas = json.loads(frozen.read_text())
    return [(PROMPTS / f"{h}.txt").read_text(encoding="utf-8") for h in shas]


def cmd_single(a: argparse.Namespace) -> int:
    ctx = RunContext.load(a.config)
    out = CALIB / a.check
    out.mkdir(parents=True, exist_ok=True)
    (out / "server_cmd.txt").write_text((ROOT / "runs/server/server_cmd.txt").read_text())
    schema = action_schema([t.name for t in TOOL_SPECS])
    sampler = SlotSampler(ctx.server_url)
    prompts = _stored_prompts(a.limit)
    pool = sorted(load_pool(), key=lambda p: p["approx_words"])
    hist = {"short": pool[0], "long": pool[-1]}
    clients = {npb: LlamaClient(ctx.server_url, sampler=sampler, n_probs=npb) for npb in (0, 5)}  # 5 = protocol N_PROBS
    with JsonlWriter(out / "calls.jsonl") as w:
        for i, prompt in enumerate(prompts):
            psha = sha256_text(prompt)
            seed = H("calib", "decode", "single", i, 0)
            variants: list[tuple[str, str, int, str]] = []  # (label, decoding, n_probs, history)
            if a.mode == "replay":
                variants = [("D0", "D0", 5, "none"), ("D1", "D1", 5, "none")]
            elif a.mode == "nprobs":
                variants = [(f"{d}_np{n}", d, n, "none") for d in ("D0", "D1") for n in (5, 0, 5)]
            elif a.mode == "history":
                variants = [(f"D0_{h}", "D0", 5, h) for h in ("none", "short", "long", "none")]
            elif a.mode == "overlap":
                variants = [(f"D0_{h}", "D0", 5, h) for h in ("none", "ov_t0", "ov_stagger", "none")]
            for k, (label, dec, npb, h) in enumerate(variants):
                wait_idle(ctx.server_url)
                threads: list[threading.Thread] = []
                if h.startswith("ov_"):
                    longs = pool[-3:]
                    delays = [0.0, 0.0, 0.0] if h == "ov_t0" else [0.3, 0.6, 0.9]
                    rendered = [clients[0].apply_template(p["messages"]) for p in longs]

                    def fire(text: str, delay: float) -> None:
                        time.sleep(delay)
                        clients[0].http.post(
                            "/completion",
                            json={"prompt": text, "n_predict": 32, "temperature": 0.0, "cache_prompt": False},
                        )

                    threads = [
                        threading.Thread(target=fire, args=(t, d), daemon=True)
                        for t, d in zip(rendered, delays, strict=True)
                    ]
                    for t in threads:
                        t.start()
                elif h != "none":
                    hp = clients[0].apply_template(hist[h]["messages"])
                    clients[0].http.post(
                        "/completion",
                        json={"prompt": hp, "n_predict": 64, "temperature": 0.0, "cache_prompt": False},
                    )
                    wait_idle(ctx.server_url)
                r = clients[npb].complete(prompt, dec, seed, json_schema=schema)  # type: ignore[arg-type]
                for t in threads:
                    t.join()
                w.write(
                    {
                        "check": a.check,
                        "mode": a.mode,
                        "prompt_idx": i,
                        "prompt_sha256": psha,
                        "variant_idx": k,
                        "label": label,
                        "decoding": dec,
                        "n_probs": npb,
                        "history": h,
                        "seed": seed,
                        "text": r.text,
                        "tokens": r.completion_tokens,
                        "id_slot": r.id_slot,
                        "top_logprobs": r.top_logprobs[:3],
                        "active_slots_samples": r.active_slots_samples,
                        "timings": r.timings,
                    }
                )
            print(f"[{a.check}] prompt {i} done", flush=True)
    sampler.close()
    return 0


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--config", default=str(ROOT / "configs/calib.yaml"))
    sub = ap.add_subparsers(dest="cmd", required=True)
    e = sub.add_parser("episodes")
    e.add_argument("--check", required=True)
    e.add_argument("--tasks", nargs="+", default=["ex_files_easy", "ex_inv_medium"])
    e.add_argument("--cells", nargs="+", default=["D0S0E0"])
    e.add_argument("--reps", nargs="+", type=int, default=[0])
    e.add_argument("--repeats", type=int, default=1)
    e.add_argument("--rate", type=float, default=None, help="Poisson rate (calibration of the old mode)")
    e.add_argument("--closed", action="store_true", help="closed-loop S1 (protocol mode)")
    e.add_argument("--n-probs", type=int, default=None)
    s = sub.add_parser("single")
    s.add_argument("--check", required=True)
    s.add_argument("--mode", choices=["replay", "nprobs", "history", "overlap"], required=True)
    s.add_argument("--limit", type=int, default=30)
    a = ap.parse_args()
    return cmd_episodes(a) if a.cmd == "episodes" else cmd_single(a)


if __name__ == "__main__":
    sys.exit(main())
