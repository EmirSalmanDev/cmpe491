import numpy as np
import pytest
from scipy import stats

from agentvar.analysis.confirmatory import intervals as iv
from agentvar.analysis.confirmatory.metrics import true_theta
from agentvar.seeds import H


def _a_case() -> np.ndarray:
    # task 1: pair 1 (reps 0,1) differs only in S1E1 (+1 weight), pair 2 agrees -> contrasts [1, 0]
    x = np.ones((2, 4, 4), dtype=bool)
    x[0, 3, 1] = False
    return x


def test_method_a_hand():
    res = iv.interval(_a_case(), "A")
    # point 0.25; a_1 = var([1,0])/2 = 0.25, a_2 = 0 -> se = 0.5/2; Satterthwaite df = 1
    half = stats.t.ppf(0.975, 1) * 0.25
    assert res.point == pytest.approx(0.25)
    assert (res.low, res.high) == pytest.approx((0.25 - half, 0.25 + half))
    assert not res.zero_event and not res.degenerate


def test_method_a_degenerate_flag():
    x = np.ones((2, 4, 4), dtype=bool)
    x[0, 3, [1, 3]] = False  # pair contrasts [1, 1]: zero variance but events observed
    res = iv.interval(x, "A")
    assert res.degenerate and res.low == res.high == pytest.approx(0.5)
    assert iv.classify(res.low, res.high, 0.1, res.degenerate) == iv.INCONCLUSIVE


def test_method_b_hand():
    # one task, all successes: CP lower for k=r=4 at alpha_each=0.05/4 is (alpha_each/2)^(1/4); upper 1
    x = np.ones((1, 4, 4), dtype=bool)
    gmin, gmax = iv._cp_g_table(4, 0.05 / 4)
    lo = (0.05 / 8) ** 0.25
    assert gmax[4] == pytest.approx(0.5) and lo < 0.5
    assert gmin[4] == pytest.approx(0.0)
    res = iv.interval(x, "B")
    assert (res.low, res.high) == pytest.approx((-1.0, 1.0))
    # k=2 of 4: interval contains 0.5 -> upper 0.5; lower = min g at the CP endpoints
    lo2 = stats.beta.ppf(0.05 / 8, 2, 3)
    assert gmin[2] == pytest.approx(2 * lo2 * (1 - lo2))


@pytest.mark.parametrize("value", [False, True])
def test_zero_events_all0_all1(value):
    n, r = 24, 4
    x = np.full((n, 4, r), value)
    h = 2 * (1 - (0.05 / 4) ** (1 / (n * (r // 2))))
    for m in ("A", "C", "TB"):
        res = iv.interval(x, m, seed=H("calib", "sim", "test", "zero"))
        assert res.zero_event
        assert (res.low, res.high) == pytest.approx((-h, h))
        assert res.high - res.low > 0
        assert "NOT evidence of no effect" in res.note
    b = iv.interval(x, "B")
    assert b.high - b.low > 0
    # h ~ 0.175 > 0.10: zero observed disagreement is NOT a precise bound at delta 0.10
    assert iv.classify(-h, h, 0.10) == iv.INCONCLUSIVE
    assert iv.zero_event_theta_bound(n, r) == pytest.approx(h)


def test_zero_event_upper_hand():
    assert iv.zero_event_upper(1, 0.05) == pytest.approx(0.95)
    assert iv.zero_event_upper(100, 0.05) == pytest.approx(1 - 0.05**0.01)


def test_classify_cases():
    assert iv.classify(0.01, 0.2, 0.1) == iv.INFORMATIVE
    assert iv.classify(-0.3, -0.01, 0.1) == iv.INFORMATIVE
    assert iv.classify(-0.05, 0.08, 0.1) == iv.PRECISE
    assert iv.classify(-0.05, 0.12, 0.1) == iv.INCONCLUSIVE


def test_bootstrap_determinism_and_seed_required():
    rng = np.random.default_rng(H("calib", "sim", "test", "boot_data"))
    x = rng.random((24, 4, 4)) < 0.5
    s = H("calib", "sim", "test", "boot", 1)
    for m in ("C", "TB"):
        a, b = iv.interval(x, m, seed=s), iv.interval(x, m, seed=s)
        assert a == b
        assert a.low < a.point < a.high
        with pytest.raises(ValueError):
            iv.interval(x, m)
    assert iv.SENSITIVITY_LABEL in iv.interval(x, "TB", seed=s).note
    with pytest.raises(ValueError):
        iv.interval(x, "Z")


def test_c_bootstrap_mean_matches_estimate():
    # rescaled estimator: bootstrap mean of theta* equals the observed theta in expectation
    rng = np.random.default_rng(H("calib", "sim", "test", "c_mean"))
    x = rng.random((24, 4, 6)) < 0.4
    samples = iv.rep_bootstrap_samples(x, 20000, H("calib", "sim", "test", "c_mean", 1))
    assert samples.mean() == pytest.approx(iv.interval(x, "B").point, abs=0.004)


def test_batch_matches_single():
    rng = np.random.default_rng(H("calib", "sim", "test", "batch"))
    xs = rng.random((5, 24, 4, 6)) < 0.3
    pa, la, ha, _ = iv.method_a_batch(xs)
    pb, lb, hb = iv.method_b_batch(xs)
    for j in range(5):
        a, b = iv.interval(xs[j], "A"), iv.interval(xs[j], "B")
        assert (a.point, a.low, a.high) == pytest.approx((pa[j], la[j], ha[j]))
        assert (b.point, b.low, b.high) == pytest.approx((pb[j], lb[j], hb[j]))


def test_known_p_coverage_b_and_a():
    # Known-p check: B is conservative by construction; A should be near nominal on a moderate panel.
    rng = np.random.default_rng(H("calib", "sim", "test", "coverage"))
    p = rng.uniform(0.2, 0.8, size=(24, 4))
    th = true_theta(p)
    xs = rng.random((400, 24, 4, 6)) < p[None, :, :, None]
    _, lb, hb = iv.method_b_batch(xs)
    assert ((lb <= th) & (th <= hb)).mean() == 1.0
    _, la, ha, _ = iv.method_a_batch(xs)
    assert ((la <= th) & (th <= ha)).mean() >= 0.90
