"""Phase 9: paper number pipeline (paper_macros, check_numbers, unpack_block) and the M3 exploratory breakdown."""

from __future__ import annotations

import gzip
import importlib.util
import json
import subprocess
import sys
from pathlib import Path

import numpy as np
import pytest
from synth_block import write_block

from agentvar.analysis.exploratory.s_identity import analyse
from agentvar.reports.paper_macros import _p, collect, table_contrasts, write

ROOT = Path(__file__).resolve().parents[1]


def _load(name: str):
    spec = importlib.util.spec_from_file_location(name, ROOT / "scripts" / f"{name}.py")
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


@pytest.fixture(scope="module")
def block(tmp_path_factory):
    rng = np.random.default_rng(1)
    s = (rng.random((4, 8, 4)) < 0.6).astype(int)
    d = write_block(tmp_path_factory.mktemp("blk") / "b", s)
    res = tmp_path_factory.mktemp("res")
    subprocess.run(
        [sys.executable, "-m", "agentvar.analysis.confirmatory.run", "--data", str(d), "--out", str(res)],
        cwd=ROOT,
        check=True,
        capture_output=True,
    )
    subprocess.run(
        [sys.executable, "-m", "agentvar.analysis.exploratory.s_identity", "--data", str(d), "--out", str(res)],
        cwd=ROOT,
        check=True,
        capture_output=True,
    )
    wall = {"median": 1.0, "mean": 1.0, "n": 1, "p95": 1.0}
    (d / "integrity.json").write_text(json.dumps({"ok": True, "episode_wall_s": {"S0": wall, "S1": wall}}))
    ab = d.parent / "aborted"
    ab.mkdir()
    (ab / "progress.json").write_text(json.dumps({"done": 7, "total": 128}))
    return d, res, ab


def test_s_identity_by_e_sums_and_changed_pairs(block):
    d, _, _ = block
    res = analyse(d)
    for dk in ("D0", "D1"):
        x = res[dk]
        assert sum(v["n_pairs"] for v in x["by_E"].values()) == x["n_pairs"]
        assert sum(v["n_text_changed"] for v in x["by_E"].values()) == x["n_text_changed"] == len(x["changed_pairs"])
        assert x["n_tasks_with_change"] == len({c["task_id"] for c in x["changed_pairs"]})
        flips = x["n_outcome_S0_success_S1_fail"] + x["n_outcome_S0_fail_S1_success"]
        assert flips <= x["n_pairs"] - x["identical_outcomes"]


def test_paper_macros_deterministic_and_consistent(block, tmp_path):
    d, res, ab = block
    extra = collect(res, d, ab)
    assert extra["prov.aborted.done"] == 7
    assert extra["panel.n_always_success"] + extra["panel.n_never_success"] + extra["panel.n_informative"] == 4
    assert extra["conc.theta.n_tasks_zero"] + extra["conc.theta.n_tasks_nonzero"] == extra["conc.theta.n_tasks"]
    write(res, extra)
    first = (res / "paper" / "macros_extra.tex").read_text()
    write(res, collect(res, d, ab))
    assert (res / "paper" / "macros_extra.tex").read_text() == first
    n = json.loads((res / "numbers.json").read_text())
    tab = table_contrasts(n)
    assert tab.count(r"\\") >= 7 and "(primary)" in tab


def test_p_formatting():
    assert _p(None) == "NA"
    assert _p(2.9e-6) == r"$<0.0001$"
    assert _p(0.1340) == "0.1340"


def test_check_numbers_flags_hand_typed_result(tmp_path, monkeypatch):
    cn = _load("check_numbers")
    root = tmp_path
    (root / "scripts").mkdir()
    (root / "scripts" / "number_whitelist.yaml").write_text((ROOT / "scripts" / "number_whitelist.yaml").read_text())
    (root / "results" / "paper").mkdir(parents=True)
    (root / "results" / "macros.tex").write_text("\\newcommand{\\thetaPoint}{-0.014}\n")
    (root / "results" / "paper" / "macros_extra.tex").write_text("")
    (root / "paper" / "sections").mkdir(parents=True)
    (root / "paper" / "sections" / "a.tex").write_text(
        "We ran 24 tasks in 2026; theta was \\thetaPoint{} (Section~\\ref{sec:x2}).\n"
        "The bound was 0.074 and \\thetaBogus{} was used. % 0.999 in a comment is fine\n"
    )
    monkeypatch.setattr(cn, "ROOT", root)
    errs: list[str] = []
    cn.check_sections(errs)
    joined = "\n".join(errs)
    assert "'0.074'" in joined and "thetaBogus" in joined
    assert "24" not in joined.replace("a.tex:", "") and "2026" not in joined and "0.999" not in joined
    assert all(":2:" in e for e in errs)


def test_unpack_block_restores_and_verifies(tmp_path, monkeypatch):
    ub = _load("unpack_block")
    ab = _load("archive_block")
    blk = tmp_path / "runs" / "x"
    blk.mkdir(parents=True)
    raw = blk / "episodes.jsonl"
    raw.write_text('{"a": 1}\n')
    gz = blk / "episodes.jsonl.gz"
    with gzip.open(gz, "wb") as f:
        f.write(raw.read_bytes())
    man = {
        "files": {
            "runs/x/episodes.jsonl": {"sha256": ab.sha(raw)},
            "runs/x/episodes.jsonl.gz": {"sha256": ab.sha(gz)},
        }
    }
    (tmp_path / "runs" / "MANIFEST.json").write_text(json.dumps(man))
    raw.unlink()
    monkeypatch.setattr(ub, "ROOT", tmp_path)
    monkeypatch.setattr(sys, "argv", ["unpack_block.py", "x"])
    assert ub.main() == 0 and raw.read_text() == '{"a": 1}\n'
    man["files"]["runs/x/episodes.jsonl"]["sha256"] = "0" * 64
    (tmp_path / "runs" / "MANIFEST.json").write_text(json.dumps(man))
    assert ub.main() == 1


def test_jury_brief_renders_from_files_only():
    from agentvar.reports.jury_brief import render

    n = json.loads((ROOT / "results" / "numbers.json").read_text())
    x = json.loads((ROOT / "results" / "paper" / "numbers_extra.json").read_text())
    txt = render(n, x)
    assert f"θ = {n['theta.point']:.3f}" in txt and x["conc.theta.tasks_nonzero"] in txt
