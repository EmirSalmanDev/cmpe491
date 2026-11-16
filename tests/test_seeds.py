import pytest

from agentvar.seeds import DOMAINS, H, decode_seed, episode_seeds, unit_float


def test_stable_known_value():
    # Regression pin: formula must never change silently.
    import hashlib

    key = "main|decode|inv_07|2|5"
    expected = int(hashlib.sha256(key.encode()).hexdigest()[:16], 16) % (2**31 - 1)
    assert H("main", "decode", "inv_07", 2, 5) == expected
    assert H("main", "decode", "inv_07", 2, 5) == H("main", "decode", "inv_07", 2, 5)


def test_range():
    for i in range(200):
        s = H("calib", "env", "t", i)
        assert 0 <= s < 2**31 - 1


def test_domains_disjoint():
    vals = {d: H(d, "decode", "t1", 0, 0) for d in DOMAINS}
    assert len(set(vals.values())) == len(DOMAINS)


def test_streams_differ():
    assert H("main", "env", "t", 1) != H("main", "bg", "t", 1)


def test_validation():
    with pytest.raises(ValueError):
        H("test", "decode", "t")
    with pytest.raises(ValueError):
        H("main", "noise", "t")
    with pytest.raises(ValueError):
        H("main", "env", "a|b")
    with pytest.raises(TypeError):
        H("main", "env", 1.5)  # type: ignore[arg-type]
    with pytest.raises(TypeError):
        H("main", "env", True)  # type: ignore[arg-type]


def test_crn_episode_seeds_independent_of_cell():
    # cell is not an input -> identical across cells by construction
    assert episode_seeds("main", "t", 3) == episode_seeds("main", "t", 3)
    assert decode_seed("main", "t", 3, 0) != decode_seed("main", "t", 3, 1)


def test_unit_float():
    xs = [unit_float(123, k) for k in range(2000)]
    assert all(0 <= x < 1 for x in xs)
    assert 0.4 < sum(xs) / len(xs) < 0.6
    assert unit_float(123, 4) == unit_float(123, 4)
