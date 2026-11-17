import json
from pathlib import Path

import numpy as np
import pytest
from scipy import stats
from synth_block import write_block

from agentvar.analysis.confirmatory import contrasts as C
from agentvar.analysis.confirmatory import intervals as iv
from agentvar.analysis.confirmatory.classify import INCONCLUSIVE, INFORMATIVE, PRECISE, classify_result
from agentvar.analysis.confirmatory.divergence import category, first_diff, token_divergence
from agentvar.analysis.confirmatory.load import CELLS8, IntegrityError, load_block
from agentvar.analysis.confirmatory.metrics import true_theta
from agentvar.analysis.confirmatory.report_tables import macro_name
from agentvar.analysis.confirmatory.run import analyze, main, seed_domain
from agentvar.seeds import H

ROOT = Path(__file__).resolve().parents[1]
I11 = CELLS8.index("D0S1E1")


def _hand_success() -> np.ndarray:
    x = np.ones((2, 8, 4))
    x[0, I11, 1] = 0  # task 0, D0S1E1 reps [1,0,1,1]
    return x


# ------------------------------------------------------------------------------------------- hand case


def test_hand_case_end_to_end(tmp_path):
    write_block(tmp_path / "blk", _hand_success())
    num = main(["--data", str(tmp_path / "blk"), "--out", str(tmp_path / "out"), "--n-boot", "200"])
    # U-statistic: v(D0S1E1, task0) = 2*3*1/12 = 0.5 -> theta = 0.25
    assert num["theta.point"] == pytest.approx(0.25)
    # method A: task0 pair contrasts [1, 0], task1 [0, 0] -> point 0.25, se 0.25, df 1
    half = stats.t.ppf(0.975, 1) * 0.25
    assert (num["theta.ci_low"], num["theta.ci_high"]) == pytest.approx((0.25 - half, 0.25 + half))
    assert num["theta.p"] == pytest.approx(2 * stats.t.sf(1.0, 1))
    assert num["theta.class"] == INCONCLUSIVE == num["classification"]
    assert num["cells.D0S1E1.V"] == pytest.approx(0.25)
    assert num["cells.D0S1E1.success"] == pytest.approx(7 / 8)
    # outputs exist and are consistent
    saved = json.loads((tmp_path / "out" / "numbers.json").read_text())
    assert saved["theta.point"] == pytest.approx(0.25)
    macros = (tmp_path / "out" / "macros.tex").read_text()
    assert "\\newcommand{\\thetaPoint}{0.250}" in macros
    for t in ("table1_cells", "table2_contrasts", "table3_sensitivity"):
        assert (tmp_path / "out" / "tables" / f"{t}.tex").read_text().startswith("%")
    # divergence: the discordant pair category is counted in D0S1E1 (3 of 6 pairs per task 0, 12 pairs total)
    assert num["divergence.D0S1E1.share_discordant_outcome"] == pytest.approx(3 / 12)


def test_hand_case_secondary_and_holm(tmp_path):
    x = np.ones((2, 8, 4))
    x[0, CELLS8.index("D1S0E0"), [1, 3]] = 0  # pair contrasts for D|S0,E0: task0 [1, 1]
    x[1, CELLS8.index("D1S0E0"), 1] = 0  # task1 [1, 0]
    blk = load_block(write_block(tmp_path / "b", x))
    num, _ = analyze(blk, n_boot=100)
    # pairs: task0 c=[1,1] (s2=0), task1 c=[1,0] (s2=.5): point .75, se = sqrt(0 + .25)/2, df 1
    assert num["contrast.D_S0E0.point"] == pytest.approx(0.75)
    assert num["contrast.D_S0E0.se"] == pytest.approx(0.25)
    assert num["contrast.D_S0E0.p"] == pytest.approx(2 * stats.t.sf(3.0, 1))
    # U-stat: task0 v=2*2*2/12=2/3, task1 v=0.5 -> 7/12
    assert num["contrast.D_S0E0.point_allpairs"] == pytest.approx(7 / 12)
    # SxD|E0 has D1S0E0 with weight -1 -> mirror
    assert num["contrast.SxD_E0.point_allpairs"] == pytest.approx(-7 / 12)
    # Holm over 5: three secondary contrasts are zero-event (p=1), theta_distance identical sequences per outcome
    assert num["holm.n_rejected"] == 0
    assert num["contrast.D_S0E0.p_holm"] == pytest.approx(min(1.0, 5 * num["contrast.D_S0E0.p"]))


def test_holm_hand():
    h = C.holm({"a": 0.01, "b": 0.04, "c": 0.03, "d": float("nan"), "e": 0.5})
    assert h["a"]["reject"] and h["a"]["p_holm"] == pytest.approx(0.05)
    assert not h["c"]["reject"] and h["c"]["p_holm"] == pytest.approx(0.12)
    assert h["b"]["p_holm"] == pytest.approx(0.12)  # monotone: max(0.12, 3*0.04)
    assert h["e"]["p_holm"] == 1.0 and not h["d"]["reject"]
    h2 = C.holm({"a": 0.001, "b": 0.012, "c": 0.02})
    assert [h2[k]["reject"] for k in "abc"] == [True, True, True]


# ----------------------------------------------------------------------------------- generic method parity


def test_generic_methods_match_intervals_module():
    rng = np.random.default_rng(H("calib", "sim", "test", "parity"))
    x4 = rng.random((24, 4, 6)) < 0.4
    x8 = np.zeros((24, 8, 6))
    x8[:, :4] = x4
    m, w = C.success_pair_matrix(x8), C.CONTRASTS["theta"][1]
    a, ref = C.method_a(m, w), iv.interval(x4, "A")
    assert (a["point_pairs"], a["low"], a["high"]) == pytest.approx((ref.point, ref.low, ref.high))
    c = C.method_c(m, w, seed=7, n_boot=400)
    assert (c["low"], c["high"]) == pytest.approx(
        tuple(np.quantile(iv.rep_bootstrap_samples(x4, 400, 7), [0.025, 0.975]))
    )
    b, bref = C.method_b(x8, w), iv.interval(x4, "B")
    assert (b["low"], b["high"], b["point"]) == pytest.approx((bref.low, bref.high, bref.point))
    assert C.contrast_point(C.cell_values(m), w)[0] == pytest.approx(bref.point)


def test_method_a_p_value_known_p_null():
    # Known-p check: under theta=0 the method-A two-sided p-value rejects at ~5% (allow MC slack).
    rng = np.random.default_rng(H("calib", "sim", "test", "a_null"))
    p = np.tile(rng.uniform(0.2, 0.8, size=(24, 1)), (1, 8))
    w = C.CONTRASTS["theta"][1]
    rej = [C.method_a(C.success_pair_matrix(rng.random((24, 8, 6)) < p[:, :, None]), w)["p_value"] < 0.05
           for _ in range(400)]  # fmt: skip
    assert 0.01 <= np.mean(rej) <= 0.10


# --------------------------------------------------------------------------------- larger known-p recovery


def test_planted_theta_recovered(tmp_path):
    rng = np.random.default_rng(H("calib", "sim", "test", "planted"))
    p = np.full((24, 8), 0.97)
    p[:, I11] = 0.5
    truth = true_theta(p[:, :4])
    x = (rng.random((24, 8, 6)) < p[:, :, None]).astype(float)
    num, _ = analyze(load_block(write_block(tmp_path / "b", x)), n_boot=300)
    assert num["theta.point"] == pytest.approx(truth, abs=0.12)
    assert num["theta.ci_low"] <= truth <= num["theta.ci_high"]
    assert num["theta.class"] == INFORMATIVE
    assert num["sensitivity.theta.C.low"] > 0 and num["sensitivity.theta.B.low"] <= truth


def test_distance_contrast_and_pair_statistic(tmp_path):
    # D0S1E1 runs take different paths in rep 1 only; others identical -> theta_distance > 0
    x = np.zeros((2, 8, 4))
    seqs = [[[["a", "b"] for _ in range(4)] for _ in CELLS8] for _ in range(2)]
    seqs[0][I11][1] = ["a", "c"]
    num, _ = analyze(load_block(write_block(tmp_path / "b", x, seqs)), n_boot=100)
    # U-stat: task0 D0S1E1 mean distance = 3 pairs of 0.5 out of 6 = 0.25 -> theta_distance = 0.125
    assert num["contrast.theta_distance.point_allpairs"] == pytest.approx(0.125)
    # A uses pair (0,1) distance 0.5 and (2,3) 0 -> pair contrasts [0.5, 0] -> point 0.125
    assert num["contrast.theta_distance.point"] == pytest.approx(0.125)
    assert num["theta.zero_event"]  # outcomes all fail: V has zero events


# --------------------------------------------------------------------------------------------- zero events


@pytest.mark.parametrize("value", [0.0, 1.0])
def test_zero_event_block(tmp_path, value):
    x = np.full((24, 8, 6), value)
    num, _ = analyze(load_block(write_block(tmp_path / "b", x)), n_boot=100)
    u = min(1 - (0.05 / 4) ** (1 / (24 * 3)), 0.5)
    assert num["theta.zero_event"] and num["theta.point"] == 0
    assert (num["theta.ci_low"], num["theta.ci_high"]) == pytest.approx((-2 * u, 2 * u))
    assert num["theta.ci_high"] > 0.1 and num["theta.class"] == INCONCLUSIVE
    assert "NOT evidence of no effect" in num["theta.note"]
    assert num["theta.p"] == 1.0
    for m in ("C", "TB"):
        assert num[f"sensitivity.theta.{m}.zero_event"]
    assert num["sensitivity.theta.B.high"] - num["sensitivity.theta.B.low"] > 0
    # two-cell contrast: bound [-U2, U2] with Bonferroni over 2 cells
    u2 = 1 - (0.05 / 2) ** (1 / 72)
    assert (num["contrast.S_D0E0.ci_low"], num["contrast.S_D0E0.ci_high"]) == pytest.approx((-u2, u2))


def test_zero_event_bound_is_capped_for_v():
    m = C.success_pair_matrix(np.ones((2, 8, 2)))
    a = C.method_a(m, C.CONTRASTS["theta"][1], cell_max=0.5)
    assert a["zero_event"] and (a["low"], a["high"]) == pytest.approx((-1.0, 1.0))


# --------------------------------------------------------------------------------------- missing units


def test_missing_units_counted_not_dropped(tmp_path):
    rng = np.random.default_rng(H("calib", "sim", "test", "missing"))
    x = (rng.random((4, 8, 6)) < 0.5).astype(float)
    i00 = CELLS8.index("D0S0E0")
    blk = load_block(
        write_block(tmp_path / "b", x, drop={(0, i00, 0)}, infra_only={(1, I11, 3)}, infra_then_ok={(2, i00, 5)})
    )
    assert blk.counts["units_expected"] == 4 * 8 * 6
    assert blk.counts["units_missing"] == 2
    assert blk.counts["units_missing_not_run"] == 1 and blk.counts["units_missing_infra_error_final"] == 1
    assert blk.counts["infra_error_rows"] == 3 + 1
    assert blk.episodes[("t02", "D0S0E0", 5)]["attempt"] == 1  # last non-infra attempt kept
    assert {m["reason"] for m in blk.missing_units} == {"not_run", "infra_error_final"}
    x_arr = blk.array("success")
    assert np.isnan(x_arr[0, i00, 0]) and np.isnan(x_arr[1, I11, 3])
    num, _ = analyze(blk, n_boot=100)
    assert num["n.units_missing"] == 2
    assert num["contrast.theta.pairs_dropped"] == 2  # (t00, D0S0E0, pair 0) and (t01, D0S1E1, pair 1)
    assert num["contrast.theta.pairs_unusable"] == 2
    assert num["contrast.theta.n_tasks_used"] == 4
    assert np.isfinite(num["theta.ci_low"])


def test_odd_r_not_estimable_for_a():
    m = C.success_pair_matrix(np.random.default_rng(0).random((4, 8, 3)) < 0.5)
    a = C.method_a(m, C.CONTRASTS["theta"][1])
    if not a["zero_event"]:
        assert not a["estimable"] and np.isnan(a["low"]) and "not estimable" in a["note"]
        assert classify_result(a) == INCONCLUSIVE
    assert a["rep_dropped_odd_r"]


# ------------------------------------------------------------------------------------------- integrity


@pytest.mark.parametrize(
    "mutation, msg",
    [
        (lambda rows: rows[0].update(schema_version=1), "schema_version"),
        (lambda rows: rows[0].update(config_hash="x"), "config_hash"),
        (lambda rows: rows[-1].update(git_sha="y"), "git_sha"),
        (lambda rows: rows[0].update(domain="pilot"), "domain"),
        (lambda rows: rows[0]["seeds"].update(env=1), "seeds"),
    ],
)
def test_integrity_assertions(tmp_path, mutation, msg):
    write_block(tmp_path / "b", _hand_success(), mutate=mutation)
    with pytest.raises(IntegrityError, match=msg):
        load_block(tmp_path / "b")


def test_unexpected_unit_rejected(tmp_path):
    d = write_block(tmp_path / "b", _hand_success())
    sched = json.loads((d / "schedule.json").read_text())[1:]
    (d / "schedule.json").write_text(json.dumps(sched))
    with pytest.raises(IntegrityError, match="unexpected"):
        load_block(d)


# ------------------------------------------------------------------------------------------- divergence


def test_divergence_hand():
    assert first_diff(["a", "b"], ["a", "c"]) == 1
    assert first_diff(["a"], ["a", "b"]) == 1
    assert first_diff(["a"], ["a"]) is None

    def st(text, alt_lp=-2.0):
        return {"completion": {"top_logprobs": [[t, -0.1, [[t, -0.1], ["#", alt_lp]]] for t in text]}}

    d = token_divergence([st("xy"), st("ab")], [st("xy"), st("ac", -3.0)])
    assert d["first_div_call"] == 1 and d["first_div_token"] == 1 and d["first_div_token_global"] == 3
    assert d["gap_a"] == pytest.approx(1.9) and d["gap_b"] == pytest.approx(2.9)
    assert token_divergence([st("xy")], [st("xy")])["first_div_call"] is None
    assert category(True, True, True) == "same_path_both_success"
    assert category(False, False, False) == "both_fail_diff_path"
    assert category(True, False, True) == "discordant_outcome"


def test_load_evidence_and_divergence_in_numbers(tmp_path):
    seqs = [[[["a", "b"] for _ in range(4)] for _ in CELLS8] for _ in range(2)]
    seqs[0][I11][1] = ["a", "c"]
    num, _ = analyze(load_block(write_block(tmp_path / "b", np.zeros((2, 8, 4)), seqs)), n_boot=50)
    assert num["load.D0.S1E1.loaded_share"] == 1.0 and num["load.D0.S0E0.loaded_share"] == 0.0
    assert num["load.D0.S1E1.mean_active"] == pytest.approx(11 / 3)
    assert num["load.D0.S1_E1_minus_E0.mean_active"] == pytest.approx(0.0)
    # D0S1E1: 3 of 12 pairs diverge at tool index 1, call 1, token 0 (global position len("a") = 1)
    assert num["divergence.D0S1E1.share_tool_divergent"] == pytest.approx(3 / 12)
    assert num["divergence.D0S1E1.median_first_div_tool"] == 1
    assert num["divergence.D0S1E1.median_first_div_token"] == 1
    assert num["divergence.D0S1E1.median_gap_pre_grammar"] == pytest.approx(1.9)
    assert num["divergence.gap_label"] == "pre-grammar distribution"


# ------------------------------------------------------------------------------------- outputs & classes


def test_macro_names_letters_only():
    assert macro_name("theta.ci_low") == "thetaCiLow"
    assert macro_name("cells.D0S1E0.V") == "cellsDZeroSOneEZeroV"
    assert macro_name("load.D0.S1_E1_minus_E0.mean_active") == "loadDZeroSOneEOneMinusEZeroMeanActive"


def test_classify_result():
    assert classify_result({"low": 0.01, "high": 0.2}) == INFORMATIVE
    assert classify_result({"low": -0.05, "high": 0.05}) == PRECISE
    assert classify_result({"low": float("nan"), "high": float("nan")}) == INCONCLUSIVE
    assert classify_result({"low": 0.1, "high": 0.1, "degenerate": True}) == INCONCLUSIVE


def test_determinism_and_seed_domain(tmp_path):
    rng = np.random.default_rng(H("calib", "sim", "test", "det"))
    d = write_block(tmp_path / "b", (rng.random((6, 8, 6)) < 0.5).astype(float))
    main(["--data", str(d), "--out", str(tmp_path / "o1"), "--n-boot", "200"])
    main(["--data", str(d), "--out", str(tmp_path / "o2"), "--n-boot", "200"])
    assert (tmp_path / "o1" / "numbers.json").read_text() == (tmp_path / "o2" / "numbers.json").read_text()
    assert seed_domain("main") == "main" and seed_domain("pilot") == "calib"


@pytest.mark.skipif(not (ROOT / "runs" / "pilot" / "episodes.jsonl").exists(), reason="pilot block not present")
def test_pilot_block_end_to_end(tmp_path):
    num = main(["--data", str(ROOT / "runs" / "pilot"), "--out", str(tmp_path / "pa"), "--n-boot", "200"])
    assert num["meta.domain"] == "pilot" and num["meta.r"] == 3
    assert num["theta.class"] in (INFORMATIVE, PRECISE, INCONCLUSIVE)
    assert num["contrast.theta.n_tasks_used"] == num["meta.n_tasks"]
