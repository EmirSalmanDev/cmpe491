from dataclasses import dataclass, field

from agentvar.agent.loop import MAX_TOOL_ATTEMPTS, parse_action, render_system_prompt, run_agent
from agentvar.env.task import Call, Task
from agentvar.serving.client import InfraError, LLMResult


@dataclass
class Spec:
    name: str
    description: str = "d"
    parameters: dict = field(default_factory=lambda: {"type": "object", "properties": {}})


SPECS = [Spec("noop"), Spec("bump")]


class FakeEnv:
    def __init__(self, fault_first: bool = False):
        self.state = {"x": 0}
        self.n_faults = 0
        self.fault_first = fault_first
        self.calls: list[Call] = []

    def step(self, call):
        self.calls.append(call)
        if self.fault_first and len(self.calls) == 1:
            self.n_faults += 1
            return {"error": "transient", "retryable": True}, {"fault": True, "eligible": True, "virtual_time": 1}
        if call.tool == "bump":
            self.state = {"x": self.state["x"] + 1}
        return {"ok": True}, {"fault": False, "eligible": True, "virtual_time": len(self.calls)}


class FakeClient:
    def __init__(self, texts, raise_at=None):
        self.texts = list(texts)
        self.prompts = []
        self.seeds = []
        self.raise_at = raise_at

    def apply_template(self, messages):
        return "\n".join(f"{m['role']}:{m['content']}" for m in messages)

    def complete(self, prompt, decoding, seed, json_schema=None):
        if self.raise_at is not None and len(self.prompts) == self.raise_at:
            raise InfraError("down")
        self.prompts.append(prompt)
        self.seeds.append(seed)
        text = self.texts.pop(0) if self.texts else '{"tool":"noop","args":{}}'
        return LLMResult(text, 5, 10, "eos", [], 0, "h" * 64)


def task(target=1):
    return Task(
        task_id="t",
        domain="files",
        difficulty="easy",
        instruction="bump once",
        initial_state=lambda: {"x": 0},
        verify=lambda f, i: (f["x"] == i["x"] + target, {"x": f["x"]}),
        oracle=[Call("bump")],
        broken_solutions={},
    )


def run(texts, env=None, raise_at=None):
    rows = []
    client = FakeClient(texts, raise_at)
    env = env or FakeEnv()
    res = run_agent(
        task(), env, client, tool_specs=SPECS, decoding="D0", seed_for_call=lambda k: 100 + k, log_step=rows.append
    )
    return res, rows, client, env


def test_parse_action():
    assert parse_action(' {"tool":"a","args":{"k":1}} ')[0] == Call("a", {"k": 1})
    assert parse_action('{"tool":"a"}')[0] is None
    assert parse_action('{"tool":"a","args":{},"x":1}')[0] is None
    assert parse_action("not json")[1].startswith("invalid JSON")


def test_success_path_and_logging():
    res, rows, client, _ = run(['{"tool":"bump","args":{}}', '{"tool":"finish","args":{}}'])
    assert res.outcome == "success" and res.n_tool_attempts == 1 and res.n_llm_calls == 2
    assert res.action_sequence == ['{"args":{},"tool":"bump"}']
    assert [r["llm_call_idx"] for r in rows] == [0, 1]
    assert client.seeds == [100, 101]
    assert rows[1]["tool_call"]["name"] == "finish" and rows[1]["observation"] is None
    # history uses canonical action JSON
    assert 'assistant:{"args":{},"tool":"bump"}' in client.prompts[1]


def test_fail_verifier():
    res, *_ = run(['{"tool":"noop","args":{}}', '{"tool":"finish","args":{}}'])
    assert res.outcome == "fail_verifier"


def test_parse_retries_then_fail_parse():
    res, rows, *_ = run(["bad", "bad", "bad"])
    assert res.outcome == "fail_parse" and res.n_llm_calls == 3 and res.n_tool_attempts == 0
    assert [r["parse"]["retries"] for r in rows] == [0, 1, 2]


def test_parse_retry_resets_after_success():
    res, *_ = run(["bad", "bad", '{"tool":"bump","args":{}}', "bad", "bad", '{"tool":"finish","args":{}}'])
    assert res.outcome == "success"


def test_tool_budget():
    res, rows, _, env = run(['{"tool":"noop","args":{}}'] * 20)
    assert res.outcome == "fail_budget" and res.stop_reason == "tool_attempts"
    assert res.n_tool_attempts == MAX_TOOL_ATTEMPTS
    assert len(env.calls) == MAX_TOOL_ATTEMPTS  # the 13th tool call is logged but never executed
    assert res.n_llm_calls == MAX_TOOL_ATTEMPTS + 1 and rows[-1]["observation"] is None


def test_finish_allowed_after_budget_exhausted():
    texts = ['{"tool":"noop","args":{}}'] * 11 + ['{"tool":"bump","args":{}}', '{"tool":"finish","args":{}}']
    res, *_ = run(texts)
    assert res.n_tool_attempts == MAX_TOOL_ATTEMPTS and res.outcome == "success"


def test_llm_call_budget():
    texts = (["bad", "bad", '{"tool":"noop","args":{}}'] * 11)[:40]
    res, *_ = run(texts)
    assert res.outcome == "fail_budget" and res.stop_reason == "llm_calls" and res.n_llm_calls == 30


def test_fault_counts_as_attempt():
    res, rows, _, env = run(
        ['{"tool":"bump","args":{}}', '{"tool":"bump","args":{}}', '{"tool":"finish","args":{}}'],
        env=FakeEnv(fault_first=True),
    )
    assert res.outcome == "success" and res.n_tool_attempts == 2 and res.faults_injected == 1
    assert rows[0]["observation"]["fault"] is True


def test_infra_error():
    res, *_ = run(['{"tool":"bump","args":{}}'], raise_at=1)
    assert res.outcome == "infra_error" and res.infra_error


def test_system_prompt_fixed_order():
    s = render_system_prompt(SPECS)
    assert s.index('"name":"noop"') < s.index('"name":"bump"')
    assert "{tools}" not in s


def test_sanity_compare_groups_by_cell():
    from agentvar.runner.sanity import compare

    def ep(rep, D, actions):
        return {
            "type": "episode",
            "run_id": f"t-D{D}-{rep}",
            "task_id": "t",
            "rep": rep,
            "cell": {"D": D, "S": 0, "E": 0},
            "action_sequence_canonical": actions,
            "outcome": "success",
        }

    rows = [ep(0, 0, ["a"]), ep(1, 0, ["a"]), ep(0, 1, ["b"])]
    rep = compare(rows)
    assert set(rep) == {"t/D0S0E0", "t/D1S0E0"}
    assert rep["t/D0S0E0"]["identical_actions"] and rep["t/D0S0E0"]["reps"] == [0, 1]
    rows.append(ep(1, 1, ["c"]))
    assert not compare(rows)["t/D1S0E0"]["identical_actions"]
