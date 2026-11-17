import numpy as np
import pytest

from agentvar.analysis.confirmatory.metrics import (
    levenshtein,
    mean_pairwise_distance,
    normalized_action_distance,
    task_mean_distances,
    theta,
    true_theta,
    true_v,
    v_cell,
    v_from_counts,
    v_ic,
)
from agentvar.seeds import H


def test_v_from_counts_hand():
    # 2k(r-k)/(r(r-1)): r=4,k=2 -> 8/12; k=1 -> 6/12; r=6,k=3 -> 18/30
    assert v_from_counts(2, 4) == pytest.approx(2 / 3)
    assert v_from_counts(1, 4) == pytest.approx(0.5)
    assert v_from_counts(3, 6) == pytest.approx(0.6)
    assert v_from_counts(0, 4) == 0 and v_from_counts(4, 4) == 0
    with pytest.raises(ValueError):
        v_from_counts(5, 4)
    with pytest.raises(ValueError):
        v_from_counts(0, 1)


def test_v_equals_fraction_of_disagreeing_pairs():
    x = np.array([1, 1, 0, 0])  # 4 of 6 pairs disagree
    assert v_ic(x.reshape(1, 1, 4))[0, 0] == pytest.approx(4 / 6)


def _hand_panel() -> np.ndarray:
    # cells: S0E0, S1E0, S0E1, S1E1
    t1 = [[1, 1, 1, 1], [1, 1, 1, 1], [1, 0, 1, 1], [1, 1, 0, 0]]  # v = 0, 0, 1/2, 2/3 -> c = 1/6
    t2 = [[0, 0, 0, 0], [1, 0, 0, 0], [0, 0, 0, 0], [0, 0, 0, 0]]  # v = 0, 1/2, 0, 0 -> c = -1/2
    return np.array([t1, t2], dtype=bool)


def test_theta_hand():
    x = _hand_panel()
    np.testing.assert_allclose(v_cell(x), [0, 0.25, 0.25, 1 / 3])
    assert theta(x) == pytest.approx(-1 / 6)


def test_theta_rejects_bad_shapes():
    with pytest.raises(ValueError):
        theta(np.zeros((2, 3, 4), dtype=bool))
    with pytest.raises(ValueError):
        theta(np.full((2, 4, 4), 2))


def test_true_theta_hand():
    p = np.array([[0.5, 0.5, 0.5, 0.5], [0.0, 0.0, 0.0, 0.5]])  # c = 0 and 0.5
    np.testing.assert_allclose(true_v([0.5, 0.1]), [0.5, 0.18])
    assert true_theta(p) == pytest.approx(0.25)


def test_v_unbiased_known_p():
    rng = np.random.default_rng(H("calib", "sim", "test", "v_unbiased"))
    for p, r in ((0.3, 4), (0.05, 6)):
        k = rng.binomial(r, p, size=400_000)
        assert v_from_counts(k, r).mean() == pytest.approx(2 * p * (1 - p), abs=0.003)


def test_theta_unbiased_known_p():
    rng = np.random.default_rng(H("calib", "sim", "test", "theta_unbiased"))
    p = rng.uniform(0.05, 0.95, size=(24, 4))
    est = [theta(rng.random((24, 4, 4)) < p[:, :, None]) for _ in range(4000)]
    se = np.std(est) / np.sqrt(len(est))
    assert abs(np.mean(est) - true_theta(p)) < 4 * se


def test_levenshtein_hand():
    assert levenshtein(list("kitten"), list("sitting")) == 3
    assert levenshtein(["a|{}", "b|{}", "c|{}"], ["a|{}", "c|{}"]) == 1
    assert levenshtein([], ["x"]) == 1
    assert normalized_action_distance(list("kitten"), list("sitting")) == pytest.approx(3 / 7)
    assert normalized_action_distance([], []) == 0.0
    assert normalized_action_distance(["a"], ["a"]) == 0.0


def test_mean_pairwise_distance_hand():
    seqs = [["a", "b"], ["a", "b"], ["a", "c"]]  # pair distances 0, 1/2, 1/2
    assert mean_pairwise_distance(seqs) == pytest.approx(1 / 3)
    np.testing.assert_allclose(task_mean_distances([seqs, [["x"], ["y"]]]), [1 / 3, 1.0])
    with pytest.raises(ValueError):
        mean_pairwise_distance([["a"]])
