import json

import numpy as np
import pytest

from agentvar.analysis.confirmatory.metrics import true_theta
from agentvar.analysis.sim import calibrate as cal


@pytest.mark.parametrize("target", cal.TARGETS)
def test_scenarios_hit_exact_theta(target):
    base = cal.beta_panel(2.0, 2.0)
    panels = {"main": base, **cal.rare_panels(base)}
    for pn, b in panels.items():
        s, e = cal.MAIN_EFFECTS[pn]
        p, th, ok = cal.build_scenario(b, s, e, target)
        assert ok
        assert th == pytest.approx(target, abs=1e-9)
        assert true_theta(p) == pytest.approx(th)
        assert np.all((p >= 0) & (p <= 1))


def test_theta_monotone_in_t():
    b = cal.beta_panel(2.0, 2.0)
    ts = np.linspace(cal.T_MIN, cal.T_MAX, 101)
    th = [true_theta(cal.cells_for_t(b, 0.1, 0.3, t)) for t in ts]
    assert np.all(np.diff(th) >= -1e-12)


def test_crn_coupling_shares_uniform():
    p = np.tile(np.array([[0.2, 0.2, 0.2, 0.2]]), (24, 1))
    x = cal.simulate(p, 6, "crn", 123)
    assert (x == x[:, :1, :]).all()  # equal p in all cells -> identical outcomes under CRN
    y = cal.simulate(p, 6, "indep", 123)
    assert not (y == y[:, :1, :]).all()


def test_rare_panels_are_rare():
    rp = cal.rare_panels(cal.beta_panel(2.0, 2.0))
    near = np.minimum(rp["rare_extreme"], 1 - rp["rare_extreme"])
    assert np.median(near) < 0.05


def test_p_file_validation(tmp_path):
    f = tmp_path / "p.json"
    f.write_text(json.dumps({"source": "x", "p": [0.5] * 23}))
    with pytest.raises(ValueError):
        cal.load_p_file(f)
    f.write_text(json.dumps({"source": "pilot", "p": [0.5] * 24}))
    p, src = cal.load_p_file(f)
    assert src == "pilot" and p.shape == (24,)


def test_cli_end_to_end_tiny(tmp_path):
    out = tmp_path / "sim"
    payload = cal.main(["--n-sim", "4", "--n-boot", "20", "--out", str(out)])
    assert payload["label"].startswith("PLACEHOLDER")
    data = json.loads(out.with_suffix(".json").read_text())
    assert set(data["recommendation"]) >= {"r4", "r6", "rule"}
    assert data["recommendation"]["r4"]["primary"] in cal.PRIMARY_CANDIDATES
    row = data["results"]["crn"]["r4"]["main"]["t+0.10"]["C"]
    assert 0 <= row["coverage"] <= 1
    assert "PLACEHOLDER" in out.with_suffix(".md").read_text()
    pf = tmp_path / "p.json"
    pf.write_text(json.dumps({"source": "pilot-test", "p": list(np.linspace(0.1, 0.9, 24))}))
    payload2 = cal.main(["--p-file", str(pf), "--n-sim", "2", "--n-boot", "10", "--out", str(tmp_path / "s2")])
    assert "pilot-test" in payload2["label"] and "PLACEHOLDER" not in payload2["label"]


def test_inert_scenario_exact_and_rule():
    b = np.linspace(0.1, 0.9, 24)
    assert true_theta(cal.inert_cells(b, 0.0)) == 0.0
    x = cal.simulate_inert(b, 6, 0.0, 1)
    assert (x[:, 1] == x[:, 0]).all() and (x[:, 3] == x[:, 2]).all()  # S1 == S0 at every rep
    res = cal.run_inert(b, 6, "inert", 0.0, 20)
    u = 1 - 0.05 ** (1 / 72)
    assert res["A"]["p_degenerate"] == 1.0 and res["A"]["p_precise_d0.10"] == 0.0
    assert res["A_S"]["p_s_bound_used"] == 1.0 and res["A_S"]["coverage"] == 1.0
    assert res["A_S"]["median_width"] == pytest.approx(4 * u)
    assert res["A_S"]["p_precise_d0.10"] == 1.0


def test_inert_flip_marginals():
    b = np.array([0.3, 0.7])
    p = cal.inert_cells(b, 0.1)
    np.testing.assert_allclose(p[:, 0], [0.0, 1.0])
    np.testing.assert_allclose(p[:, 1], [0.1, 0.9])
    np.testing.assert_allclose(p[:, 3], [0.3 * 0.9 + 0.7 * 0.1, 0.7 * 0.9 + 0.3 * 0.1])
