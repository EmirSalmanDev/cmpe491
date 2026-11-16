import json
import threading
import time
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

from agentvar.serving.load import N_BG_CLIENTS, BackgroundLoad, load_pool, make_schedule
from agentvar.serving.telemetry import SlotSampler, count_processing, wait_idle


def test_pool_fixed():
    pool = load_pool()
    assert len(pool) >= 200
    assert len({p["id"] for p in pool}) == len(pool)
    words = [p["approx_words"] for p in pool]
    assert min(words) < 60 and max(words) > 900


def test_schedule_deterministic_and_rate():
    ids = [f"bg{i:03d}" for i in range(240)]
    a = make_schedule(123, 0.5, 2000, ids)
    assert a == make_schedule(123, 0.5, 2000, ids)
    assert a != make_schedule(124, 0.5, 2000, ids)
    assert {x.client for x in a} == set(range(N_BG_CLIENTS))
    per_client = len(a) / N_BG_CLIENTS
    assert 850 < per_client < 1150  # ~ rate * horizon
    assert all(x.nominal_s == 0 for x in a if x.j == 0)


def test_count_processing():
    assert count_processing([{"is_processing": True}, {"is_processing": False}, {}]) == 1


class _Fake(BaseHTTPRequestHandler):
    busy = 0
    lock = threading.Lock()

    def log_message(self, *a):
        pass

    def do_GET(self):
        with _Fake.lock:
            n = _Fake.busy
        body = json.dumps([{"id": i, "is_processing": i < n} for i in range(4)]).encode()
        self.send_response(200)
        self.end_headers()
        self.wfile.write(body)

    def do_POST(self):
        self.rfile.read(int(self.headers["Content-Length"]))
        with _Fake.lock:
            _Fake.busy += 1
        time.sleep(0.15)
        with _Fake.lock:
            _Fake.busy -= 1
        body = json.dumps({"content": "x", "tokens_predicted": 3, "tokens_evaluated": 10}).encode()
        self.send_response(200)
        self.end_headers()
        self.wfile.write(body)


def test_background_load_and_sampler(tmp_path):
    srv = ThreadingHTTPServer(("127.0.0.1", 0), _Fake)
    threading.Thread(target=srv.serve_forever, daemon=True).start()
    url = f"http://127.0.0.1:{srv.server_address[1]}"
    pool = {"p": {"id": "p", "n_predict": 8}}
    sched = make_schedule(1, 20.0, 0.6, ["p"])
    bg = BackgroundLoad(url, sched, pool, {"p": "PROMPT"}, tmp_path / "bg.jsonl", "run")
    bg.start()
    time.sleep(0.1)
    with SlotSampler(url, interval=0.02) as s:
        time.sleep(0.3)
    assert max(s.samples) >= 2
    drain = bg.stop()
    assert drain >= 0 and bg.inflight == 0
    rows = [json.loads(line) for line in (tmp_path / "bg.jsonl").read_text().splitlines()]
    assert rows and all(r["error"] is None and r["queue_wait_ms"] >= 0 for r in rows)
    assert wait_idle(url, timeout_s=5) >= 0
    srv.shutdown()


def test_closed_schedule():
    ids = [f"bg{i:03d}" for i in range(240)]
    a = make_schedule(7, None, 0, ids, mode="closed")
    assert a == make_schedule(7, None, 0, ids, mode="closed")
    assert all(x.nominal_s == 0.0 for x in a)
    assert {x.client for x in a} == set(range(N_BG_CLIENTS))
    import pytest

    with pytest.raises(ValueError):
        make_schedule(7, None, 0, ids, mode="burst")


def test_closed_load_keeps_three_inflight(tmp_path):
    srv = ThreadingHTTPServer(("127.0.0.1", 0), _Fake)
    threading.Thread(target=srv.serve_forever, daemon=True).start()
    url = f"http://127.0.0.1:{srv.server_address[1]}"
    sched = make_schedule(1, None, 0, ["p"], mode="closed")
    bg = BackgroundLoad(
        url, sched, {"p": {"id": "p", "n_predict": 8}}, {"p": "P"}, tmp_path / "bg.jsonl", "r", closed=True
    )
    bg.start()
    time.sleep(0.4)
    inflight = []
    for _ in range(10):
        inflight.append(bg.inflight)
        time.sleep(0.05)
    bg.stop()
    assert min(inflight) >= 2 and max(inflight) == 3
    rows = [json.loads(line) for line in (tmp_path / "bg.jsonl").read_text().splitlines()]
    assert all(r["queue_wait_ms"] is None for r in rows)
    srv.shutdown()


def test_exhausted_flag(tmp_path):
    srv = ThreadingHTTPServer(("127.0.0.1", 0), _Fake)
    threading.Thread(target=srv.serve_forever, daemon=True).start()
    url = f"http://127.0.0.1:{srv.server_address[1]}"
    sched = make_schedule(1, 20.0, 0.05, ["p"])  # tiny schedule -> runs out
    bg = BackgroundLoad(url, sched, {"p": {"id": "p", "n_predict": 8}}, {"p": "P"}, tmp_path / "bg.jsonl", "r")
    bg.start()
    time.sleep(0.6)
    bg.stop()
    assert bg.exhausted
    srv.shutdown()
