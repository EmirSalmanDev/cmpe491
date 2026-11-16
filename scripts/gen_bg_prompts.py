"""Generate the fixed background-load prompt pool ``configs/bg_prompts.jsonl`` (PROTOCOL §2, S1).

Deterministic (``random.Random(20261116)``; Mersenne Twister is stable across CPython versions).
Prompts are summarisation / rewriting / writing requests over synthetic prose about topics unrelated
to the agent tasks (no files, orders, refunds or calendars). Target prompt lengths are log-uniform in
roughly 50-1500 tokens (~1.3 tokens per word); output budgets n_predict in {64, 128, 256, 384}.
Run: ``uv run python scripts/gen_bg_prompts.py`` then record the printed sha256 in docs/DECISIONS.md.
"""

from __future__ import annotations

import hashlib
import json
import math
import pathlib
import random

N_PROMPTS = 240
SEED = 20261116
OUT = pathlib.Path(__file__).resolve().parents[1] / "configs" / "bg_prompts.jsonl"

TOPICS = {
    "astronomy": ["comet", "nebula", "telescope", "orbit", "eclipse", "galaxy", "meteor", "observatory"],
    "gardening": ["tomato", "compost", "seedling", "pruning", "soil", "mulch", "greenhouse", "orchard"],
    "cooking": ["broth", "dough", "spice", "oven", "marinade", "pastry", "skillet", "harvest"],
    "music": ["melody", "rhythm", "violin", "chorus", "tempo", "harmony", "orchestra", "ballad"],
    "geology": ["glacier", "basalt", "canyon", "sediment", "volcano", "fossil", "erosion", "quartz"],
    "sailing": ["harbor", "mast", "tide", "compass", "anchor", "voyage", "lighthouse", "current"],
    "birds": ["heron", "sparrow", "migration", "nest", "feather", "falcon", "wetland", "song"],
    "architecture": ["arch", "facade", "column", "courtyard", "bridge", "tower", "stone", "vault"],
}
ADJ = ["quiet", "ancient", "bright", "patient", "curious", "distant", "steady", "gentle", "restless", "careful"]
VERBS = ["shapes", "follows", "reveals", "changes", "supports", "echoes", "guides", "outlasts", "frames", "invites"]
PLACES = ["in the valley", "near the coast", "across the plain", "above the old town", "beside the river"]
TIMES = ["each spring", "at dawn", "over many decades", "during long winters", "after the rains"]
TASKS = [
    ("summarize", "Summarize the following passage in a few sentences.\n\n{text}"),
    ("keypoints", "List the main points of the following passage as short bullet points.\n\n{text}"),
    ("rewrite", "Rewrite the following passage in a more formal tone.\n\n{text}"),
    ("continue", "Continue the following passage with a new paragraph in the same style.\n\n{text}"),
    ("title", "Propose a title and a one-paragraph abstract for the following passage.\n\n{text}"),
]
N_PREDICT = [64, 128, 256, 384]


def sentence(rng: random.Random, words: list[str]) -> str:
    a, b = rng.sample(words, 2)
    return (
        f"The {rng.choice(ADJ)} {a} {rng.choice(VERBS)} the {rng.choice(ADJ)} {b} "
        f"{rng.choice(PLACES)} {rng.choice(TIMES)}."
    )


def passage(rng: random.Random, topic: str, n_words: int) -> str:
    words = TOPICS[topic]
    sents: list[str] = []
    count = 0
    while count < n_words:
        s = sentence(rng, words)
        sents.append(s)
        count += len(s.split())
    paras = [" ".join(sents[i : i + 5]) for i in range(0, len(sents), 5)]
    return "\n\n".join(paras)


def main() -> None:
    rng = random.Random(SEED)
    rows = []
    for i in range(N_PROMPTS):
        target_tokens = math.exp(rng.uniform(math.log(50), math.log(1500)))
        n_words = max(20, int(target_tokens / 1.3))
        topic = rng.choice(sorted(TOPICS))
        kind, tmpl = rng.choice(TASKS)
        rows.append(
            {
                "id": f"bg{i:03d}",
                "topic": topic,
                "kind": kind,
                "approx_words": n_words,
                "n_predict": rng.choice(N_PREDICT),
                "messages": [{"role": "user", "content": tmpl.format(text=passage(rng, topic, n_words))}],
            }
        )
    text = "".join(json.dumps(r, sort_keys=True, ensure_ascii=False) + "\n" for r in rows)
    OUT.write_text(text, encoding="utf-8")
    print(f"{OUT} {len(rows)} prompts sha256={hashlib.sha256(text.encode()).hexdigest()}")


if __name__ == "__main__":
    main()
