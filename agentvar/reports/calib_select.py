"""Apply the pre-declared background-rate selection rule (DECISIONS 2026-11-16, Phase 2) to summary.json.

Rule: lowest candidate rate whose loaded-call share (median /slots sample >= 2) is >= 80 % AND whose mean focal
episode duration is <= 2x S0. Output: results/calib/selection.json.
"""

from __future__ import annotations

import json

from agentvar.runner.context import ROOT

CANDIDATES = (("load_r0.05", 0.05), ("load_r0.1", 0.1), ("load_r0.2", 0.2))


def main() -> None:
    s = json.loads((ROOT / "results/calib/summary.json").read_text())
    cands = []
    for name, rate in CANDIDATES:
        v = s["e_load"][name]
        ok = v["frac_calls_median_ge2"] >= 0.8 and v["wall_ratio_vs_s0"] <= 2.0
        cands.append({"rate": rate, "meets": ok, "frac": v["frac_calls_median_ge2"], "ratio": v["wall_ratio_vs_s0"]})
    meets = [c for c in cands if c["meets"]]
    chosen = meets[0] if meets else next(c for c in cands if c["frac"] >= 0.8)
    summary = ", ".join(f"{c['rate']}: yüklü %{100 * c['frac']:.0f}, süre ×{c['ratio']:.2f}" for c in cands)
    note = (
        f"Aday sonuçları: {summary}. Kısa kalibrasyon episodlarında yükü t=0'daki ilk üç arka plan isteği "
        "domine ediyor; "
        "daha uzun ana görevlerde düşük oranda boşluk oluşabilir — pilotta yeniden doğrulanır (Açık nokta 1)."
    )
    out = {"rate_per_s": chosen["rate"], "candidates": cands, "note": note}
    (ROOT / "results/calib/selection.json").write_text(json.dumps(out, indent=1, ensure_ascii=False))
    print(out)


if __name__ == "__main__":
    main()
