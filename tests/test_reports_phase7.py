"""Tests for the Phase 7 report layer (review R2): exploratory S-identity, figures, examples, results summary."""

from __future__ import annotations

import json
import subprocess
import sys
from pathlib import Path

import numpy as np
import pytest
from synth_block import write_block

from agentvar.analysis.exploratory.s_identity import _cp_upper, analyse

ROOT = Path(__file__).resolve().parents[1]


def _run(*args: str) -> str:
    out = subprocess.run([sys.executable, "-m", *args], cwd=ROOT, capture_output=True, text=True, check=True)
    return out.stdout


@pytest.fixture(scope="module")
def block(tmp_path_factory):
    rng = np.random.default_rng(0)
    n, r = 4, 4
    s = (rng.random((n, 8, r)) < 0.6).astype(int)
    d = write_block(tmp_path_factory.mktemp("blk") / "b", s, infra_then_ok={(0, 3, 1)})
    res = tmp_path_factory.mktemp("res")
    _run("agentvar.analysis.confirmatory.run", "--data", str(d), "--out", str(res))
    return d, res


def test_cp_upper_zero_events():
    assert _cp_upper(0, 24) == pytest.approx(1 - 0.05 ** (1 / 24))
    assert _cp_upper(3, 3) == 1.0
    assert _cp_upper(0, 0) is None


def test_s_identity_uses_kept_attempt_only(block):
    d, _ = block
    res = analyse(d)
    assert res["label"].startswith("exploratory")
    for dk in ("D0", "D1"):
        assert res[dk]["n_pairs"] == 32  # 4 tasks x 2 E x 4 reps per D level
        assert 0 <= res[dk]["n_text_changed"] <= res[dk]["n_pairs"]


def test_report_layer_end_to_end_and_deterministic(block, tmp_path):
    d, res = block
    _run("agentvar.analysis.exploratory.s_identity", "--data", str(d), "--out", str(res))
    _run("agentvar.reports.figures", "--results", str(res), "--banner", "TEST")
    _run("agentvar.reports.examples", "--data", str(d), "--results", str(res))
    out1, out2 = tmp_path / "a.md", tmp_path / "b.md"
    for o in (out1, out2):
        _run("agentvar.reports.results_doc", "--results", str(res), "--data", str(d), "--out", str(o), "--demo", "TEST")
    assert out1.read_text() == out2.read_text()
    txt = out1.read_text()
    assert "TEST" in txt and "keşifsel" in txt
    n = json.loads((res / "numbers.json").read_text())
    assert f"θ = **{n['theta.point']:.3f}**" in txt
    for name in ("fig_contrasts", "fig_cells", "fig_firstdiv"):
        assert (res / "figs" / f"{name}.pdf").exists()
    # PDFs deterministic (no CreationDate)
    first = (res / "figs" / "fig_cells.pdf").read_bytes()
    _run("agentvar.reports.figures", "--results", str(res), "--banner", "TEST")
    assert (res / "figs" / "fig_cells.pdf").read_bytes() == first


def test_s_restricted_suppresses_s_claims(block, tmp_path):
    _, res = block
    n = json.loads((res / "numbers.json").read_text())
    n["claims.S_restricted"] = True
    n["contrast.theta.class"] = n["theta.class"] = "precise bound"
    r2 = tmp_path / "r2"
    r2.mkdir()
    (r2 / "numbers.json").write_text(json.dumps(n))
    out = tmp_path / "s.md"
    _run("agentvar.reports.results_doc", "--results", str(r2), "--out", str(out))
    txt = out.read_text()
    assert "S hakkında sınıf iddiası kurulmaz" in txt
    assert "**hassas sınır**" not in txt
