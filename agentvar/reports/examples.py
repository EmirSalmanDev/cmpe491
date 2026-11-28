"""Qualitative example run pairs for RQ3 (descriptive) -> <results>/examples/*.md.

Deterministic selection (first in sorted (task, rep_a, rep_b) order) of one run pair per category:
  1. discordant outcome under D0·S0·E1 (perturbation alone changes the verified result)
  2. different path, both succeed, under D0·S0·E1
  3. different path, both succeed, under D1·S0·E0 (sampling alone)
  4. S1 vs its CRN-paired S0 run under D0·E1 (same task, same rep) - load-only comparison
Each file renders both episodes with agentvar.reports.samples. No causal claim is made about the first divergence.
"""

from __future__ import annotations

import argparse
import json
import pathlib
from collections import defaultdict

from agentvar.reports.samples import render_episode
from agentvar.tracelog.writer import read_jsonl

PICKS = [
    ("discordant_outcome", "D0S0E1", "Uyuşmaz sonuç — yalnız ortam perturbasyonu (D0·S0·E1)"),
    ("diff_path_both_success", "D0S0E1", "Farklı yol, ikisi de başarılı — ortam perturbasyonu (D0·S0·E1)"),
    ("diff_path_both_success", "D1S0E0", "Farklı yol, ikisi de başarılı — yalnız örnekleme (D1·S0·E0)"),
]


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--data", required=True)
    ap.add_argument("--results", required=True)
    ap.add_argument("--banner", default=None)
    a = ap.parse_args()
    rows = read_jsonl(pathlib.Path(a.data) / "episodes.jsonl")
    eps: dict[tuple, dict] = {}
    steps: dict[str, list] = defaultdict(list)
    for r in rows:
        c = r["cell"]
        if r["type"] == "episode" and r["outcome"] != "infra_error":
            eps[(r["task_id"], f"D{c['D']}S{c['S']}E{c['E']}", r["rep"])] = r
        elif r["type"] == "step":
            steps[r["run_id"]].append(r)
    det = json.loads((pathlib.Path(a.results) / "details.json").read_text())
    pairs = sorted(det["divergence_pairs"], key=lambda p: (p["task_id"], p["rep_a"], p["rep_b"]))
    out = pathlib.Path(a.results) / "examples"
    out.mkdir(parents=True, exist_ok=True)
    head = f"> {a.banner}\n\n" if a.banner else ""
    written = []
    for i, (cat, cell, title) in enumerate(PICKS, 1):
        p = next((x for x in pairs if x["category"] == cat and x["cell"] == cell), None)
        if p is None:
            continue
        ea, eb = eps[(p["task_id"], cell, p["rep_a"])], eps[(p["task_id"], cell, p["rep_b"])]
        md = (
            f"{head}# Örnek {i}: {title}\n\nGörev `{p['task_id']}`, tekrarlar {p['rep_a']} ve {p['rep_b']}; "
            f"ilk farklı araç çağrısı indeksi {p['first_div_tool']}, ilk farklı token konumu "
            f"{p['first_div_token']} (betimsel; nedensellik iddiası yok).\n\n"
            f"## Koşu A\n\n{render_episode(ea, steps[ea['run_id']])}\n## Koşu B\n\n"
            f"{render_episode(eb, steps[eb['run_id']])}"
        )
        f = out / f"example{i}_{cat}_{cell}.md"
        f.write_text(md, encoding="utf-8")
        written.append(f.name)
    # 4: load-only comparison (same task, rep) D0S1E1 vs D0S0E1
    key = next((k for k in sorted(eps) if k[1] == "D0S1E1" and (k[0], "D0S0E1", k[2]) in eps), None)
    if key:
        e1, e0 = eps[key], eps[(key[0], "D0S0E1", key[2])]
        same = [s["completion"]["text"] for s in sorted(steps[e1["run_id"]], key=lambda s: s["llm_call_idx"])] == [
            s["completion"]["text"] for s in sorted(steps[e0["run_id"]], key=lambda s: s["llm_call_idx"])
        ]
        md = (
            f"{head}# Örnek 4: Yalnız yük farkı — D0·S1·E1 ile CRN eşi D0·S0·E1 (aynı görev, aynı tekrar)\n\n"
            f"Görev `{key[0]}`, tekrar {key[2]}. Tamamlama metinleri birebir aynı mı: **{same}**.\n\n## S1 (yük)\n\n"
            f"{render_episode(e1, steps[e1['run_id']])}\n## S0 (yük yok)\n\n{render_episode(e0, steps[e0['run_id']])}"
        )
        f = out / "example4_load_only_D0E1.md"
        f.write_text(md, encoding="utf-8")
        written.append(f.name)
    # 5 (exploratory, review M3): first CRN pair under D0·E1 whose verified outcome differs between S1 and S0.
    key5 = next(
        (
            k
            for k in sorted(eps)
            if k[1] == "D0S1E1"
            and (k[0], "D0S0E1", k[2]) in eps
            and bool(eps[k]["success"]) != bool(eps[(k[0], "D0S0E1", k[2])]["success"])
        ),
        None,
    )
    if key5:
        e1, e0 = eps[key5], eps[(key5[0], "D0S0E1", key5[2])]
        md = (
            f"{head}# Örnek 5 (keşifsel): Yük altında sonucu değişen CRN çifti — D0·S1·E1 ile D0·S0·E1\n\n"
            f"Görev `{key5[0]}`, tekrar {key5[2]}; S0 başarı: **{bool(e0['success'])}**, S1 başarı: "
            f"**{bool(e1['success'])}**. Randomize yük müdahalesinin bu çiftteki toplam etkisidir; ilk farklı adımın "
            "sonucu *belirlediği* iddia edilmez.\n\n## S1 (yük)\n\n"
            f"{render_episode(e1, steps[e1['run_id']])}\n## S0 (yük yok)\n\n{render_episode(e0, steps[e0['run_id']])}"
        )
        f = out / "example5_load_outcome_change_D0E1.md"
        f.write_text(md, encoding="utf-8")
        written.append(f.name)
    print("examples ->", out, written)


if __name__ == "__main__":
    main()
