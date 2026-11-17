"""Figures from a results directory (numbers.json, details.json) -> <out>/figs/*.pdf + .png.

fig_contrasts: the 6 preregistered contrasts with their reported 95% intervals and the ±delta band.
fig_cells:     V per cell (8 cells), E0 vs E1 coloured (identity encoding; palette slots 1-2 of the default palette).
fig_firstdiv:  distribution of the first divergent tool-call index per D0/D1 × E1 cell (descriptive RQ3).
"""

from __future__ import annotations

import argparse
import json
import pathlib
from collections import Counter

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402

BLUE, ORANGE, INK, MUTED = "#2a78d6", "#eb6834", "#1f1f1e", "#8a8984"
CELLS = ["D0S0E0", "D0S1E0", "D0S0E1", "D0S1E1", "D1S0E0", "D1S1E0", "D1S0E1", "D1S1E1"]
CONTRASTS = ["theta", "S_D0E0", "E_D0S0", "D_S0E0", "SxD_E0", "theta_distance"]


def _style(ax) -> None:
    for s in ("top", "right"):
        ax.spines[s].set_visible(False)
    for s in ("left", "bottom"):
        ax.spines[s].set_color(MUTED)
    ax.tick_params(colors=INK, labelsize=8)
    ax.grid(axis="x", color="#e6e5e0", lw=0.6)
    ax.set_axisbelow(True)


def _save(fig, out: pathlib.Path, name: str, banner: str | None) -> None:
    if banner:
        fig.text(0.99, 0.01, banner, ha="right", va="bottom", fontsize=7, color=ORANGE)
    fig.tight_layout()
    for ext in ("pdf", "png"):
        meta = {"CreationDate": None} if ext == "pdf" else {"Software": None}
        fig.savefig(out / f"{name}.{ext}", dpi=160, metadata=meta)
    plt.close(fig)


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--results", required=True)
    ap.add_argument("--banner", default=None)
    a = ap.parse_args()
    res = pathlib.Path(a.results)
    n = json.loads((res / "numbers.json").read_text())
    det = json.loads((res / "details.json").read_text())
    out = res / "figs"
    out.mkdir(parents=True, exist_ok=True)
    delta = n["meta.delta"]

    fig, ax = plt.subplots(figsize=(5.2, 2.8))
    ys = list(range(len(CONTRASTS)))[::-1]
    ax.axvspan(-delta, delta, color="#eeeeea", zorder=0, label=f"±δ = {delta}")
    ax.axvline(0, color=MUTED, lw=0.8)
    for y, c in zip(ys, CONTRASTS, strict=True):
        lo, hi, pt = n[f"contrast.{c}.ci_low"], n[f"contrast.{c}.ci_high"], n[f"contrast.{c}.point"]
        ax.plot([lo, hi], [y, y], color=BLUE, lw=2, solid_capstyle="round")
        ax.plot([pt], [y], "o", color=BLUE, ms=6, mec="white", mew=1.5)
        ax.text(
            1.02, y, n[f"contrast.{c}.class"], transform=ax.get_yaxis_transform(), va="center", fontsize=7, color=INK
        )
    ax.set_yticks(ys, ["θ (primary)", "S | D0,E0", "E | D0,S0", "D | S0,E0", "S×D | E0", "θ distance"])
    ax.set_xlabel("contrast (95% interval; method A / S-discordance / zero-event bound)", fontsize=8, color=INK)
    lim = max([1.05] + [abs(n[f"contrast.{c}.ci_{s}"]) + 0.05 for c in CONTRASTS for s in ("low", "high")])
    ax.set_xlim(-lim, lim)
    ax.legend(loc="lower center", bbox_to_anchor=(0.5, 1.0), fontsize=7, frameon=False)
    _style(ax)
    _save(fig, out, "fig_contrasts", a.banner)

    fig, ax = plt.subplots(figsize=(5.2, 2.6))
    xs = range(len(CELLS))
    vals = [n.get(f"cells.{c}.V") for c in CELLS]
    cols = [ORANGE if c.endswith("E1") else BLUE for c in CELLS]
    ax.bar(
        [x for x, v in zip(xs, vals, strict=True) if v is not None],
        [v for v in vals if v is not None],
        color=[c for c, v in zip(cols, vals, strict=True) if v is not None],
        width=0.7,
        edgecolor="white",
        linewidth=2,
    )
    for x, v in zip(xs, vals, strict=True):
        if v is None:
            ax.text(x, 0, "n/a", ha="center", va="bottom", fontsize=7, color=MUTED)
    ax.set_xticks(list(xs), CELLS, rotation=30, fontsize=7)
    ax.set_ylabel("V (disagreement prob.)", fontsize=8, color=INK)
    from matplotlib.patches import Patch

    ax.legend(
        handles=[Patch(color=BLUE, label="E0 clean"), Patch(color=ORANGE, label="E1 perturbed")],
        fontsize=7,
        frameon=False,
        loc="upper left",
    )
    ax.grid(axis="y", color="#e6e5e0", lw=0.6)
    _style(ax)
    ax.grid(axis="x", visible=False)
    _save(fig, out, "fig_cells", a.banner)

    pairs = det["divergence_pairs"]
    fig, ax = plt.subplots(figsize=(5.2, 2.6))
    sel = [("D0S0E1", BLUE), ("D1S0E1", ORANGE)]
    width = 0.38
    for i, (cell, col) in enumerate(sel):
        cnt = Counter(p["first_div_tool"] for p in pairs if p["cell"] == cell and p["first_div_tool"] is not None)
        if not cnt:
            continue
        ks = sorted(cnt)
        ax.bar(
            [k + (i - 0.5) * width for k in ks],
            [cnt[k] for k in ks],
            width=width,
            color=col,
            label=cell,
            edgecolor="white",
            linewidth=1.5,
        )
    from matplotlib.ticker import MaxNLocator

    ax.xaxis.set_major_locator(MaxNLocator(integer=True))
    ax.set_xlabel("first divergent tool-call index (pairs of runs, same task × cell)", fontsize=8, color=INK)
    ax.set_ylabel("run pairs", fontsize=8, color=INK)
    ax.legend(fontsize=7, frameon=False)
    ax.grid(axis="y", color="#e6e5e0", lw=0.6)
    _style(ax)
    ax.grid(axis="x", visible=False)
    _save(fig, out, "fig_firstdiv", a.banner)
    print("figures ->", out)


if __name__ == "__main__":
    main()
