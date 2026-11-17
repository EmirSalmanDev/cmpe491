"""Tests for the Phase 5 review fixes: H1 S-discordance bound, M3 estimate of record, M4 load acceptance, M1 git."""

import subprocess

import numpy as np
import pytest
from scipy import stats
from synth_block import write_block

from agentvar.analysis.confirmatory import contrasts as C
from agentvar.analysis.confirmatory.classify import PRECISE
from agentvar.analysis.confirmatory.load import CELLS8, IntegrityError, check_git_shas, load_block
from agentvar.analysis.confirmatory.report_tables import add_claim_flags
from agentvar.analysis.confirmatory.run import analyze
from agentvar.seeds import H

IX = {c: CELLS8.index(c) for c in CELLS8}


def _inert_success(n: int = 24, r: int = 6) -> np.ndarray:
    """Greedy-like inert load: E0 deterministic, E1 varies by rep, every S1 unit equals its S0 unit (both D)."""
    rng = np.random.default_rng(H("calib", "sim", "test", "inert"))
    x = np.ones((n, 8, r))
    e1 = (rng.random((n, r)) < rng.uniform(0.2, 0.8, size=(n, 1))).astype(float)
    for d in ("D0", "D1"):
        x[:, IX[f"{d}S0E1"]] = e1
        x[:, IX[f"{d}S1E1"]] = e1
        x[:, IX[f"{d}S0E0"]] = x[:, IX[f"{d}S1E0"]] = (np.arange(n) % 2)[:, None]
    return x


# ------------------------------------------------------------------------------------------- H1 hand cases


def test_cp_upper_hand():
    assert C.cp_upper(0, 72) == pytest.approx(1 - 0.05 ** (1 / 72))
    assert C.cp_upper(1, 4) == pytest.approx(stats.beta.ppf(0.95, 2, 3))
    assert C.cp_upper(4, 4) == 1.0 and C.cp_upper(0, 0) == 1.0


def test_s_discordance_hand():
    # n=2, r=4, theta brackets; one S1 unit differs from S0 in task 1 rep 3 -> blocks: 4, discordant: 1
    x = np.zeros((2, 8, 4))
    x[1, IX["D0S1E1"], 3] = 1
    d = C.s_discordance(C.unit_s_diff(x, C.S_BRACKETS["theta"]))
    assert (d["k"], d["N"], d["brackets"]) == (1, 4, 2)
    assert d["bound"] == pytest.approx(2 * stats.beta.ppf(0.95, 2, 3))
    # a missing unit removes its block from N
    x[0, IX["D0S0E0"], 0] = np.nan
    d2 = C.s_discordance(C.unit_s_diff(x, C.S_BRACKETS["theta"]))
    assert (d2["k"], d2["N"]) == (1, 3)
    # S_D0E0 has one bracket; the discordant unit is not in it
    d3 = C.s_discordance(C.unit_s_diff(x, C.S_BRACKETS["S_D0E0"]))
    assert (d3["k"], d3["N"], d3["bound"]) == (0, 3, pytest.approx(1 - 0.05 ** (1 / 3)))


def test_s_discordance_sequences():
    seqs = [[[["a"] for _ in range(4)] for _ in CELLS8]]
    seqs[0][IX["D0S1E0"]][2] = ["b"]
    d = C.s_discordance(C.unit_s_diff(seqs, C.S_BRACKETS["theta_distance"]))
    assert (d["k"], d["N"]) == (1, 2)


def test_apply_only_replaces_degenerate_branch():
    disc = {"k": 0, "N": 72, "brackets": 2, "U": 0.04, "bound": 0.08}
    deg = {"low": 0.0, "high": 0.0, "degenerate": True, "zero_event": False, "note": ""}
    out = C.apply_s_discordance(deg, disc)
    assert out["s_discordance_bound"] and (out["low"], out["high"]) == (-0.08, 0.08) and not out["degenerate"]
    ok = {"low": -0.1, "high": 0.2, "degenerate": False, "zero_event": False, "note": ""}
    assert C.apply_s_discordance(ok, disc)["low"] == -0.1
    zero = {"low": -0.11, "high": 0.11, "degenerate": False, "zero_event": True, "note": ""}
    assert not C.apply_s_discordance(zero, disc)["s_discordance_bound"]


# ------------------------------------------------------------------------------------- H1 synthetic blocks


def test_inert_load_gives_precise_bound(tmp_path):
    num, _ = analyze(load_block(write_block(tmp_path / "b", _inert_success())), n_boot=100)
    u = 1 - 0.05 ** (1 / 72)
    assert num["theta.s_discordance.used"] and num["theta.s_discordance.k"] == 0
    assert num["theta.s_discordance.N"] == 72
    assert (num["theta.ci_low"], num["theta.ci_high"]) == pytest.approx((-2 * u, 2 * u))
    assert num["theta.class"] == PRECISE and num["theta.point"] == 0
    # theta_distance (sequences follow outcomes) and SxD|E0 are inert too; S|D0,E0 has one bracket
    assert num["contrast.theta_distance.s_discordance.used"]
    assert num["contrast.theta_distance.class"] == PRECISE
    assert num["contrast.SxD_E0.s_discordance.bound"] == pytest.approx(2 * u)
    # E|D0,S0 is not S-involving: no discordance keys
    assert "contrast.E_D0S0.s_discordance.k" not in num


def test_one_flipped_unit_keeps_valid_result(tmp_path):
    x = _inert_success()
    x[0, IX["D0S1E1"], 0] = 1 - x[0, IX["D0S1E1"], 0]
    num, _ = analyze(load_block(write_block(tmp_path / "b", x)), n_boot=100)
    assert num["theta.s_discordance.k"] == 1 and not num["theta.s_discordance.used"]
    assert np.isfinite(num["theta.ci_low"]) and num["theta.ci_low"] < num["theta.ci_high"]
    assert num["theta.ci_low"] <= 0 <= num["theta.ci_high"]
    assert num["theta.p"] is not None and 0 < num["theta.p"] <= 1


# ---------------------------------------------------------------------------------------------- M3


def test_point_is_pair_estimate(tmp_path):
    rng = np.random.default_rng(H("calib", "sim", "test", "m3"))
    num, _ = analyze(load_block(write_block(tmp_path / "b", (rng.random((6, 8, 6)) < 0.5).astype(float))), n_boot=50)
    assert num["theta.ci_low"] <= num["theta.point"] <= num["theta.ci_high"]
    assert num["theta.point_allpairs"] == num["contrast.theta.point_allpairs"]
    assert (num["theta.ci_low"] + num["theta.ci_high"]) / 2 == pytest.approx(num["theta.point"])


# ---------------------------------------------------------------------------------------------- M4


def test_load_acceptance_pass_and_fail(tmp_path):
    x = _inert_success(4, 4)
    num, _ = analyze(load_block(write_block(tmp_path / "ok", x)), n_boot=20)
    assert num["load.accept.all"] and num["load.accept.s0_share_any_gt1"] == 0
    assert num["load.accept.min_loaded_share"] == 1.0
    add_claim_flags(num)
    assert num["claims.S_restricted"] is False

    def bump_s0(rows):
        for r in rows:
            if r["type"] == "step" and r["cell"] == {"D": 0, "S": 0, "E": 0} and r["task_id"] == "t00":
                r["serving"]["active_slots_samples"] = [1, 2, 1]

    num2, _ = analyze(load_block(write_block(tmp_path / "bad", x, mutate=bump_s0)), n_boot=20)
    assert num2["load.accept.s0_control_zero"] is False and num2["load.accept.all"] is False
    assert num2["load.accept.loaded_share_ge_0.8"] is True
    add_claim_flags(num2)
    assert num2["claims.S_restricted"] is True


# ---------------------------------------------------------------------------------------------- M1


def _full(sha: str) -> str | None:
    r = subprocess.run(["git", "rev-parse", "--verify", "--quiet", f"{sha}^{{commit}}"], capture_output=True, text=True)
    return r.stdout.strip() or None


def test_git_sha_rule():
    assert check_git_shas({"a" * 40}) == (["a" * 40], True, None)
    _, ok, issue = check_git_shas({"a" * 40 + "-dirty"})
    assert not ok and "dirty" in issue
    _, ok, issue = check_git_shas({"a" * 40, "b" * 40})
    assert not ok and "git_sha" in issue


@pytest.mark.skipif(not (_full("2e7e1fa") and _full("8d04f71")), reason="history commits not available")
def test_git_sha_rule_on_real_commits(tmp_path):
    same_a, same_b = _full("2e7e1fa"), _full("6afc709")  # docs-only commit: code/config identical
    shas, ok, issue = check_git_shas({same_a, same_b})
    assert ok and issue is None and shas == sorted([same_a, same_b])
    _, ok, _ = check_git_shas({_full("8d04f71"), _full("5043823")})  # analysis code changed
    assert not ok

    def two_shas(rows):
        for i, r in enumerate(rows):
            r["git_sha"] = same_a if i % 2 else same_b

    blk = load_block(write_block(tmp_path / "b", _inert_success(2, 4), mutate=two_shas))
    assert blk.provenance["code_identical"] and blk.provenance["git_shas"] == sorted([same_a, same_b])

    def dirty(rows):
        rows[0]["git_sha"] = same_a + "-dirty"

    with pytest.raises(IntegrityError, match="dirty"):
        load_block(write_block(tmp_path / "d", _inert_success(2, 4), mutate=dirty))
