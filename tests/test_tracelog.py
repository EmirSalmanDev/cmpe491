import pytest
from pydantic import ValidationError

from agentvar.tracelog.schema import SCHEMA_VERSION, Cell, EpisodeRow, ModelInfo, Seeds, ServerInfo
from agentvar.tracelog.writer import JsonlWriter, config_hash, read_jsonl


def _ep(**kw):
    base = dict(
        run_id="r",
        config_hash="c",
        git_sha="g",
        model=ModelInfo(name="m", file_sha256="s", quant="Q8_0"),
        server=ServerInfo(commit="x", flags_hash="f"),
        domain="calib",
        block=0,
        cell=Cell(D=0, S=0, E=0),
        task_id="t",
        difficulty="easy",
        rep=0,
        seeds=Seeds(decode_call=None, env=1, bg=2),
        outcome="success",
        success=True,
        n_tool_attempts=1,
        n_llm_calls=2,
        total_tokens=10,
        prompt_tokens_total=100,
        faults_injected=0,
        action_sequence_canonical=["a"],
        verifier_details={},
        stop_reason="finish",
        system_prompt_sha256="s",
        json_schema_sha256="j",
        wall_ms=1.0,
    )
    base.update(kw)
    return EpisodeRow(**base)


def test_episode_row_roundtrip(tmp_path):
    p = tmp_path / "x.jsonl"
    with JsonlWriter(p) as w:
        w.write(_ep())
        w.write(_ep(rep=1))
    rows = read_jsonl(p)
    assert [r["rep"] for r in rows] == [0, 1]
    assert rows[0]["schema_version"] == SCHEMA_VERSION and rows[0]["type"] == "episode"
    # canonical: sorted keys
    line = p.read_text().splitlines()[0]
    assert line.index('"action_sequence_canonical"') < line.index('"block"')


def test_append_only(tmp_path):
    p = tmp_path / "x.jsonl"
    with JsonlWriter(p) as w:
        w.write({"a": 1})
    with JsonlWriter(p) as w:
        w.write({"a": 2})
    assert [r["a"] for r in read_jsonl(p)] == [1, 2]


def test_schema_rejects_bad_outcome_and_extra():
    with pytest.raises(ValidationError):
        _ep(outcome="crashed")
    with pytest.raises(ValidationError):
        Cell(D=0, S=0, E=0, X=1)


def test_config_hash_canonical(tmp_path):
    a, b = tmp_path / "a.yaml", tmp_path / "b.yaml"
    a.write_text("x: 1\ny: [1, 2]\n")
    b.write_text("y:\n  - 1\n  - 2\nx: 1  # comment\n")
    assert config_hash(a) == config_hash(b)
