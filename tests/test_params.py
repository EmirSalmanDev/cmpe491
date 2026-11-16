from agentvar.serving.params import (
    DECODING,
    action_schema,
    build_completion_request,
    canonical_json,
)


def test_decoding_levels_differ_only_in_temperature_and_top_p():
    a = build_completion_request("p", "D0", 1)
    b = build_completion_request("p", "D1", 1)
    diff = {k for k in a if a[k] != b[k]}
    assert diff == {"temperature", "top_p"}
    assert a["temperature"] == 0.0 and b["temperature"] == DECODING["D1"]["temperature"]


def test_cache_prompt_always_false_and_samplers_fixed():
    for d in ("D0", "D1"):
        r = build_completion_request("p", d, 7)
        assert r["cache_prompt"] is False
        assert r["samplers"] == ["top_k", "top_p", "min_p", "temperature"]


def test_seed_range_and_unknown_decoding():
    import pytest

    with pytest.raises(ValueError):
        build_completion_request("p", "D0", -1)
    with pytest.raises(ValueError):
        build_completion_request("p", "D2", 1)  # type: ignore[arg-type]


def test_canonical_json_sorted_and_compact():
    assert canonical_json({"b": 1, "a": {"d": 2, "c": "ı"}}) == '{"a":{"c":"ı","d":2},"b":1}'


def test_action_schema_includes_finish():
    s = action_schema(["read_file"])
    assert s["properties"]["tool"]["enum"] == ["read_file", "finish"]
    r = build_completion_request("p", "D0", 1, json_schema=s)
    assert r["json_schema"] == s
