import sys, os
sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), "..")))
from src.app import launcher as L


class FakeProc:
    def poll(self):
        return None


def test_gateway_base_host_port_and_loopback_mapping():
    assert L.gateway_base("127.0.0.1", 8787) == "http://127.0.0.1:8787"
    assert L.gateway_base("0.0.0.0", 9000) == "http://127.0.0.1:9000"


def test_launch_reuses_running_gateway_and_opens_dashboard():
    opened, spawned = [], []
    res = L.launch(host="127.0.0.1", port=8787,
                   health_fn=lambda base: True,
                   spawn_fn=lambda: spawned.append(True) or FakeProc(),
                   open_fn=lambda url: opened.append(url) or True)
    assert res["ok"] is True and res["started"] is False
    assert spawned == []
    assert opened == ["http://127.0.0.1:8787/"]


def test_launch_starts_when_down_then_opens_dashboard():
    opened, spawned = [], []
    res = L.launch(host="127.0.0.1", port=8788,
                   health_fn=lambda base: False,
                   spawn_fn=lambda: spawned.append(True) or FakeProc(),
                   wait_fn=lambda base, proc, timeout: True,
                   open_fn=lambda url: opened.append(url) or True)
    assert res["ok"] is True and res["started"] is True
    assert spawned == [True]
    assert opened == ["http://127.0.0.1:8788/"]


def test_launch_failure_does_not_open_browser():
    opened = []
    res = L.launch(host="127.0.0.1", port=8789,
                   health_fn=lambda base: False,
                   spawn_fn=lambda: FakeProc(),
                   wait_fn=lambda base, proc, timeout: False,
                   open_fn=lambda url: opened.append(url) or True)
    assert res["ok"] is False
    assert "did not answer" in res["reason"]
    assert opened == []


def test_launch_spawn_error_is_reported():
    def boom():
        raise OSError("no python")
    res = L.launch(host="127.0.0.1", port=8790, health_fn=lambda base: False,
                   spawn_fn=boom, open_fn=lambda url: True)
    assert res["ok"] is False
    assert "spawn failed" in res["reason"]
