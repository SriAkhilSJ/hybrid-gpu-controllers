import sys, os, json
sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), "..")))
import httpx
from src.automation import supervisor as S
from src.router import endpoints as E

MODEL = "inkling-2-mini-colibri"


def _client(handler):
    return httpx.Client(transport=httpx.MockTransport(handler))


def test_check_endpoints_failover_chain_reports_active_and_ready():
    def handler(req):
        url = str(req.url)
        if "down.test" in url:
            raise httpx.ConnectError("connection refused")
        if "wrong.test" in url:
            return httpx.Response(200, json={"data": [{"id": "some-other-model"}]})
        return httpx.Response(200, json={"data": [{"id": MODEL}]})

    env = {
        "HGC_OPENAI_BASE_URL": "http://primary-down.test/v1",
        "HGC_ENDPOINTS": json.dumps([
            {"name": "codespace-primary", "base_url": "http://down.test/v1", "kind": "cloud-workspace"},
            {"name": "colab-secondary", "base_url": "http://wrong.test/v1", "kind": "notebook"},
            {"name": "kaggle-tertiary", "base_url": "http://good.test/v1", "kind": "notebook"},
        ]),
    }
    st = S.check_endpoints(env=env, model=MODEL, client_factory=lambda: _client(handler))
    assert st["ok"] is True
    assert st["active"] == "kaggle-tertiary"
    assert st["active_index"] == 3  # primary, codespace-primary, colab-secondary skipped
    names = [c["name"] for c in st["checks"]]
    assert st["ready"] == ["kaggle-tertiary", "local-colibri"]
    assert names[:4] == ["openai-endpoint", "codespace-primary", "colab-secondary", "kaggle-tertiary"]


def test_check_endpoints_all_unavailable():
    def handler(req):
        return httpx.Response(503, text="upstream down")

    env = {"HGC_OPENAI_BASE_URL": "http://a.test/v1"}
    st = S.check_endpoints(env=env, model=MODEL, client_factory=lambda: _client(handler))
    assert st["ok"] is False
    assert st["active"] is None
    assert st["ready"] == []
    assert all(c.get("ok") is False for c in st["checks"])


def test_status_file_roundtrip(tmp_path):
    status = S.check_endpoints(env={"HGC_OPENAI_BASE_URL": "http://a.test/v1"}, model=MODEL,
                               client_factory=lambda: _client(lambda req: httpx.Response(503)))
    p = S.write_status(status, data_dir=tmp_path)
    assert p.name == S.STATUS_FILENAME
    back = S.read_status(data_dir=tmp_path)
    assert back["model"] == MODEL
    assert back["ok"] is False


def test_health_monitor_cycle_updates_latest_and_calls_hook():
    seen = []
    env = {"HGC_OPENAI_BASE_URL": "http://a.test/v1"}
    mon = S.HealthMonitor(interval=1, env=env, model=MODEL,
                          on_cycle=lambda st: seen.append(st["active"]),
                          client_factory=lambda: _client(
                              lambda req: httpx.Response(200, json={"data": [{"id": MODEL}]})))
    st = mon.check_once()
    assert st["ok"] is True
    assert mon.latest is st
    assert "openai-endpoint" in seen[0]
    mon.stop()
    assert mon.stop_event.is_set()
