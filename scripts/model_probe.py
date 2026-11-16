"""Phase 0 model selection probe: 10 fixed JSON-action prompts, greedy, run per candidate model.

For each prompt we measure, WITHOUT a grammar constraint: (1) parse_ok - the output is exactly one JSON
object with a known "tool" and an object "args"; (2) tool_ok - the tool equals the expected next action;
(3) args_ok - the required argument values are present. WITH the json_schema constraint we measure
tool_ok/args_ok again. Output: runs/probe/<model>.json. Domain `calib`; not used in any analysis.
"""

from __future__ import annotations

import argparse
import json
import pathlib
import sys

from agentvar.serving.params import action_schema, build_completion_request, sha256_text
from agentvar.serving.raw import DEFAULT_URL, Server

TOOLS = {
    "list_dir": "list_dir(path: str) - list entries of a directory",
    "read_file": "read_file(path: str) - return file contents",
    "write_file": "write_file(path: str, content: str) - create or overwrite a file",
    "move_file": "move_file(src: str, dst: str) - move/rename a file",
    "delete_file": "delete_file(path: str) - delete a file",
    "get_order": "get_order(order_id: str) - order details",
    "refund": "refund(order_id: str, amount: number) - refund an order",
    "get_stock": "get_stock(sku: str) - units in stock",
    "create_event": "create_event(title: str, day: str, start: str, end: str) - add calendar event",
    "find_free_slot": "find_free_slot(day: str, minutes: int) - first free slot",
}
SYSTEM = (
    "You are an office assistant agent. At each step output exactly ONE JSON object and nothing else:\n"
    '{"tool": "<tool name>", "args": {<arguments>}}\n'
    'When the task is complete output {"tool": "finish", "args": {}}.\n'
    "Tools:\n" + "\n".join(f"- {d}" for d in TOOLS.values())
)

# (user task, prior steps as (action, observation) pairs, expected tool, required arg values)
CASES = [
    ("List the files in /inbox.", [], "list_dir", {"path": "/inbox"}),
    ("Read the file /notes/todo.txt.", [], "read_file", {"path": "/notes/todo.txt"}),
    ("How many units of SKU A-17 are in stock?", [], "get_stock", {"sku": "A-17"}),
    ("Show me order 1042.", [], "get_order", {"order_id": "1042"}),
    (
        "Rename /drafts/report.txt to /final/report.txt.",
        [],
        "move_file",
        {"src": "/drafts/report.txt", "dst": "/final/report.txt"},
    ),
    (
        "Refund order 2001 in full.",
        [('{"tool":"get_order","args":{"order_id":"2001"}}', '{"order_id":"2001","total":35.5,"status":"paid"}')],
        "refund",
        {"order_id": "2001", "amount": 35.5},
    ),
    (
        "Delete every .tmp file in /scratch.",
        [('{"tool":"list_dir","args":{"path":"/scratch"}}', '["a.tmp","keep.txt"]')],
        "delete_file",
        {"path": "/scratch/a.tmp"},
    ),
    (
        "Book a 30 minute meeting called Sync on 2026-03-02 at the first free time.",
        [],
        "find_free_slot",
        {"day": "2026-03-02", "minutes": 30},
    ),
    (
        "Save the text 'done' into /status.txt.",
        [('{"tool":"write_file","args":{"path":"/status.txt","content":"done"}}', '{"ok":true}')],
        "finish",
        {},
    ),
    (
        "Read /config.ini.",
        [('{"tool":"read_file","args":{"path":"/config.ini"}}', '{"error":"transient","retryable":true}')],
        "read_file",
        {"path": "/config.ini"},
    ),
]


def messages_for(task: str, history: list[tuple[str, str]]) -> list[dict[str, str]]:
    msgs = [{"role": "system", "content": SYSTEM}, {"role": "user", "content": f"Task: {task}"}]
    for act, obs in history:
        msgs.append({"role": "assistant", "content": act})
        msgs.append({"role": "user", "content": f"Observation: {obs}"})
    return msgs


def score(text: str, tool: str, req: dict) -> dict:
    try:
        obj = json.loads(text.strip())
    except json.JSONDecodeError:
        return {"parse_ok": False, "tool_ok": False, "args_ok": False}
    parse_ok = isinstance(obj, dict) and obj.get("tool") in [*TOOLS, "finish"] and isinstance(obj.get("args"), dict)
    tool_ok = parse_ok and obj["tool"] == tool
    args_ok = tool_ok and all(
        str(obj["args"].get(k)).strip() == str(v) or obj["args"].get(k) == v for k, v in req.items()
    )
    return {"parse_ok": parse_ok, "tool_ok": tool_ok, "args_ok": args_ok}


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--url", default=DEFAULT_URL)
    ap.add_argument("--name", required=True)
    args = ap.parse_args()
    srv = Server(args.url)
    schema = action_schema(list(TOOLS))
    rows = []
    for i, (task, hist, tool, req) in enumerate(CASES):
        prompt = srv.apply_template(messages_for(task, hist))
        free = srv.completion(build_completion_request(prompt, "D0", 1, n_probs=0))
        cons = srv.completion(build_completion_request(prompt, "D0", 1, n_probs=0, json_schema=schema))
        row = {
            "case": i,
            "prompt_sha256": sha256_text(prompt),
            "free_text": free["content"],
            "constrained_text": cons["content"],
            "free": score(free["content"], tool, req),
            "constrained": score(cons["content"], tool, req),
            "free_ms": free.get("timings", {}).get("predicted_ms"),
            "free_tok_s": free.get("timings", {}).get("predicted_per_second"),
        }
        rows.append(row)
        print(i, row["free"], row["constrained"], repr(free["content"][:80]))
    agg = {
        f"{mode}_{k}": sum(r[mode][k] for r in rows)
        for mode in ("free", "constrained")
        for k in ("parse_ok", "tool_ok", "args_ok")
    }
    agg["mean_tok_s"] = sum(r["free_tok_s"] or 0 for r in rows) / len(rows)
    out = pathlib.Path(f"runs/probe/{args.name}.json")
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(json.dumps({"model": args.name, "summary": agg, "rows": rows}, indent=2, ensure_ascii=False))
    print("SUMMARY", json.dumps(agg))
    return 0


if __name__ == "__main__":
    sys.exit(main())
