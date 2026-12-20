import sys, os, json
sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), "..")))
import httpx
from src.router import endpoints as E

MODEL = "inkling-2-mini-colibri"


def _client(handler):
    return httpx.Client(transport=httpx.MockTransport(handler))


def test_discover_targets_orders_and_dedups():
    env = {
        "HGC_OPENAI_BASE_URL": "https://x-8000.app.github.dev/v1",
        "HGC_ENDPOINTS": '[{"name":"local-colibri","base_url":"http://127.0.0.1:8000/v1"}]',
    }
    ts = E.discover_targets(env)
    urls = [t.base_url for t in ts]
    assert urls[0] == "https://x-8000.app.github.dev/v1"
    assert urls.count("http://127.0.0.1:8000/v1") == 1


def test_probe_ok_and_model_present():
    def handler(req):
        return httpx.Response(200, json={"data": [{"id": MODEL}]})
    with _client(handler) as c:
        p = E.probe(c, E.EndpointTarget("x", "http://x.test/v1"), MODEL)
    assert p["ok"] and p["model_present"]


def test_select_skips_wrong_model_no_substitution():
    def handler(req):
        if "wrong" in str(req.url):
            return httpx.Response(200, json={"data": [{"id": "another-model"}]})
        return httpx.Response(200, json={"data": [{"id": MODEL}]})
    targets = [E.EndpointTarget("wrong", "http://wrong.test/v1"),
               E.EndpointTarget("good", "http://good.test/v1")]
    with _client(handler) as c:
        t, log = E.select_target(c, targets, MODEL)
    assert t.name == "good"
    assert log[0]["model_present"] is False


def test_route_chat_success():
    def handler(req):
        if req.url.path.endswith("/models"):
            return httpx.Response(200, json={"data": [{"id": MODEL}]})
        return httpx.Response(200, json={"choices": [{"message": {"content": "hi"}}]})
    res = E.route_chat([{"role": "user", "content": "hi"}], MODEL,
                       env={"HGC_OPENAI_BASE_URL": "http://col.test/v1"},
                       max_retries=1, backoff=0,
                       client_factory=lambda: _client(handler))
    assert res["ok"] and res["model"] == MODEL
    assert res["response"]["choices"][0]["message"]["content"] == "hi"


def test_route_chat_fails_over_on_dispatch_error_same_attempt():
    posts = []

    def handler(req):
        if req.url.path.endswith("/models"):
            return httpx.Response(200, json={"data": [{"id": MODEL}]})
        body = json.loads(req.content)
        posts.append({"url": str(req.url), "body": body})
        if "first.test" in str(req.url):
            return httpx.Response(500, json={"error": "boom"})
        return httpx.Response(200, json={"choices": [{"message": {"content": "from-second"}}]})

    env = {"HGC_OPENAI_BASE_URL": "http://first.test/v1"}
    res = E.route_chat([{"role": "user", "content": "hi"}], MODEL,
                       env=env, max_retries=1, backoff=0, extra={"temperature": 0.1},
                       client_factory=lambda: _client(handler))
    assert res["ok"] is True
    assert res["target"] == "local-colibri"
    assert res["attempts"] == 1
    assert res["failover_used"] is True
    assert "openai-endpoint" in res["skipped"]
    assert [p["url"] for p in posts] == [
        "http://first.test/v1/chat/completions",
        "http://127.0.0.1:8000/v1/chat/completions",
    ]
    assert posts[1]["body"]["model"] == MODEL
    assert posts[1]["body"]["temperature"] == 0.1


def test_route_chat_extra_cannot_override_model_or_messages():
    seen = []

    def handler(req):
        if req.url.path.endswith("/models"):
            return httpx.Response(200, json={"data": [{"id": MODEL}]})
        seen.append(json.loads(req.content))
        return httpx.Response(200, json={"choices": [{"message": {"content": "ok"}}]})

    E.route_chat([{"role": "user", "content": "real"}], MODEL,
                 env={"HGC_OPENAI_BASE_URL": "http://only.test/v1"},
                 max_retries=1, backoff=0,
                 extra={"model": "evil", "messages": [], "max_tokens": 5},
                 client_factory=lambda: _client(handler))
    assert seen[0]["model"] == MODEL
    assert seen[0]["messages"] == [{"role": "user", "content": "real"}]
    assert seen[0]["max_tokens"] == 5


def test_route_chat_no_endpoint_serving_model():
    def handler(req):
        return httpx.Response(200, json={"data": [{"id": "different"}]})
    res = E.route_chat([{"role": "user", "content": "hi"}], MODEL,
                       env={"HGC_OPENAI_BASE_URL": "http://col.test/v1"},
                       max_retries=2, backoff=0,
                       client_factory=lambda: _client(handler))
    assert res["ok"] is False
    assert MODEL in res["reason"]
    assert res["attempts"] == 2
