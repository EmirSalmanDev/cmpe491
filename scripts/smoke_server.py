"""Phase 0 smoke test against a running llama-server (``make server`` first).

Checks (PLAN Faz 0): greedy x3 identical; D1 seed works (same seed same text, different seeds differ);
cache_prompt=false accepted and no prompt-cache reuse; n_probs returns top-k logprobs; json_schema
constraint yields valid JSON; /slots and /apply-template respond. Exit code 0 only if all pass.
Note: three identical outputs are NOT proof of determinism (PROTOCOL §5) - that is Phase 2 calibration.
"""

from __future__ import annotations

import argparse
import json
import pathlib
import sys
import time

from agentvar.serving.params import action_schema, build_completion_request, sha256_text
from agentvar.serving.raw import DEFAULT_URL, Server

MESSAGES = [
    {"role": "system", "content": "You are a concise assistant."},
    {"role": "user", "content": "Write two sentences about why reproducible experiments matter."},
]
JSON_MESSAGES = [
    {
        "role": "system",
        "content": 'Reply with ONE JSON object {"tool": <name>, "args": {...}}. Tools: list_dir(path), '
        "read_file(path), finish().",
    },
    {"role": "user", "content": "Show me what is inside the folder /reports."},
]


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--url", default=DEFAULT_URL)
    ap.add_argument("--out", default="runs/smoke/smoke.json")
    args = ap.parse_args()
    srv = Server(args.url)
    results: dict[str, dict] = {}

    def record(name: str, ok: bool, **info) -> None:
        results[name] = {"ok": bool(ok), **info}
        print(f"[{'PASS' if ok else 'FAIL'}] {name} {json.dumps(info, ensure_ascii=False)[:200]}")

    # endpoints
    h = srv.get("/health")
    record("health", h.status_code == 200, status=h.status_code)
    s = srv.get("/slots")
    slots = s.json() if s.status_code == 200 else []
    record(
        "slots_endpoint",
        s.status_code == 200 and isinstance(slots, list),
        n_slots=len(slots),
        keys=sorted(slots[0].keys()) if slots else [],
    )
    m = srv.get("/metrics")
    record("metrics_endpoint", m.status_code == 200 and "llamacpp:" in m.text, status=m.status_code)
    props = srv.props()

    prompts = [srv.apply_template(MESSAGES) for _ in range(3)]
    record(
        "apply_template_deterministic",
        len(set(prompts)) == 1,
        prompt_sha256=sha256_text(prompts[0]),
        n_chars=len(prompts[0]),
    )
    prompt = prompts[0]

    # greedy x3
    outs = [srv.completion(build_completion_request(prompt, "D0", 1234)) for _ in range(3)]
    texts = [o["content"] for o in outs]
    record("greedy_x3_identical", len(set(texts)) == 1 and len(texts[0]) > 0, text_sha=sha256_text(texts[0]))

    # greedy is seed-independent
    o_seed = srv.completion(build_completion_request(prompt, "D0", 999))
    record("greedy_seed_independent", o_seed["content"] == texts[0])

    # D1 seeds
    a1 = srv.completion(build_completion_request(prompt, "D1", 42))["content"]
    a2 = srv.completion(build_completion_request(prompt, "D1", 42))["content"]
    b = [srv.completion(build_completion_request(prompt, "D1", sd))["content"] for sd in (43, 44, 45)]
    record("d1_same_seed_same_text", a1 == a2)
    record("d1_different_seed_differs", any(x != a1 for x in b), n_distinct=len({a1, *b}))

    # cache_prompt=false: second identical request must not reuse cached prompt tokens
    tim = outs[2].get("timings", {})
    gen = outs[2].get("generation_settings", {})
    cache_n = tim.get("cache_n")
    record(
        "cache_prompt_false_no_reuse",
        (cache_n in (0, None)) and gen.get("cache_prompt", False) is False,
        cache_n=cache_n,
        prompt_n=tim.get("prompt_n"),
        echoed_cache_prompt=gen.get("cache_prompt"),
    )

    # n_probs
    probs = outs[0].get("completion_probabilities") or []
    first = probs[0] if probs else {}
    top = first.get("top_logprobs") or first.get("top_probs") or []
    record(
        "n_probs_top_logprobs",
        len(probs) > 0 and len(top) == 5,
        n_tokens=len(probs),
        first_keys=sorted(first.keys()),
        top_len=len(top),
    )

    # json_schema constraint
    jprompt = srv.apply_template(JSON_MESSAGES)
    schema = action_schema(["list_dir", "read_file"])
    jo = srv.completion(build_completion_request(jprompt, "D0", 1, json_schema=schema))
    try:
        obj = json.loads(jo["content"])
        jok = obj.get("tool") in ("list_dir", "read_file", "finish") and isinstance(obj.get("args"), dict)
    except json.JSONDecodeError:
        obj, jok = None, False
    record("json_schema_constraint", jok, content=jo["content"][:200])
    # constrained D1 too
    jd1 = [
        srv.completion(build_completion_request(jprompt, "D1", sd, json_schema=schema))["content"] for sd in range(5)
    ]
    jd1_ok = []
    for c in jd1:
        try:
            jd1_ok.append(isinstance(json.loads(c), dict))
        except json.JSONDecodeError:
            jd1_ok.append(False)
    record("json_schema_constraint_d1", all(jd1_ok), n_ok=sum(jd1_ok))

    # slot erase support (diagnostic only; not required to pass)
    er = srv.http.post("/slots/0?action=erase")
    results["slot_erase_info"] = {"status": er.status_code, "body": er.text[:200]}
    print(f"[INFO] slot erase -> {er.status_code} {er.text[:120]}")

    ok_all = all(v["ok"] for k, v in results.items() if "ok" in v)
    out = pathlib.Path(args.out)
    out.parent.mkdir(parents=True, exist_ok=True)
    summary = {
        "time_utc": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()),
        "all_pass": ok_all,
        "model_path": props.get("model_path"),
        "build_info": props.get("build_info"),
        "total_slots": props.get("total_slots"),
        "checks": results,
    }
    out.write_text(json.dumps(summary, indent=2, sort_keys=True, ensure_ascii=False))
    print(f"ALL PASS: {ok_all}  -> {out}")
    return 0 if ok_all else 1


if __name__ == "__main__":
    sys.exit(main())
