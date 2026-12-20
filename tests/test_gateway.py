import sys, os, json, threading
sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), "..")))
import httpx
from src.gateway.server import GatewayApp, GatewayResponse, make_server

MODEL = "inkling-2-mini-colibri"


def _ok_route(calls):
    def route(messages, model, extra):
        calls.append({"messages": messages, "model": model, "extra": extra})
        return {
            "ok": True, "target": "codespace", "attempts": 1, "failover_used": True,
            "response": {"id": "chatcmpl-1", "object": "chat.completion", "model": model,
                         "choices": [{"index": 0, "message": {"role": "assistant", "content": "hi"},
                                      "finish_reason": "stop"}]},
        }
    return route


def test_models_lists_only_fixed_model():
    app = GatewayApp(model=MODEL, env={})
    r = app.models()
    assert r.status == 200
    assert [m["id"] for m in r.body["data"]] == [MODEL]
    assert r.body["data"][0]["root"] == MODEL


def test_chat_rejects_different_model_without_calling_router():
    calls = []
    app = GatewayApp(model=MODEL, env={}, route_fn=_ok_route(calls))
    r = app.chat({"model": "gpt-4o-mini", "messages": [{"role": "user", "content": "hi"}]})
    assert r.status == 400
    assert r.body["error"]["code"] == "model_not_found"
    assert calls == []


def test_chat_rejects_stream_until_supported():
    app = GatewayApp(model=MODEL, env={}, route_fn=_ok_route([]))
    r = app.chat({"model": MODEL, "stream": True,
                  "messages": [{"role": "user", "content": "hi"}]})
    assert r.status == 400
    assert r.body["error"]["code"] == "stream_unsupported"


def test_chat_validates_messages_and_json():
    app = GatewayApp(model=MODEL, env={}, route_fn=_ok_route([]))
    assert app.chat({"model": MODEL, "messages": []}).body["error"]["code"] == "invalid_messages"
    assert app.chat(["not", "an", "object"]).body["error"]["code"] == "invalid_json"


def test_chat_success_returns_openai_shape_and_failover_headers():
    calls = []
    app = GatewayApp(model=MODEL, env={}, route_fn=_ok_route(calls))
    r = app.chat({
        "model": MODEL,
        "messages": [{"role": "user", "content": "hi"}],
        "temperature": 0.2, "max_tokens": 16, "unknown_option": "drop-me",
    })
    assert r.status == 200
    assert r.body["object"] == "chat.completion"
    assert r.body["choices"][0]["message"]["content"] == "hi"
    assert r.headers["X-HGC-Target"] == "codespace"
    assert r.headers["X-HGC-Attempts"] == "1"
    assert r.headers["X-HGC-Failover"] == "true"
    assert calls[0]["model"] == MODEL
    assert calls[0]["extra"] == {"temperature": 0.2, "max_tokens": 16}


def test_chat_defaults_missing_model_to_fixed():
    calls = []
    app = GatewayApp(model=MODEL, env={}, route_fn=_ok_route(calls))
    r = app.chat({"messages": [{"role": "user", "content": "hi"}]})
    assert r.status == 200
    assert calls[0]["model"] == MODEL


def test_chat_router_exhausted_returns_503_openai_error():
    def failing_route(messages, model, extra):
        return {"ok": False, "model": model, "attempts": 3,
                "reason": f"no reachable endpoint serving fixed model '{model}'", "probes": []}
    app = GatewayApp(model=MODEL, env={}, route_fn=failing_route)
    r = app.chat({"model": MODEL, "messages": [{"role": "user", "content": "hi"}]})
    assert r.status == 503
    assert r.body["error"]["code"] == "no_endpoint_serving_model"
    assert MODEL in r.body["error"]["message"]


def test_gateway_auth_when_key_configured():
    app = GatewayApp(model=MODEL, api_key="test-secret", env={}, route_fn=_ok_route([]))
    assert app.authorize({}).status == 401
    assert app.authorize({"Authorization": "Bearer wrong"}).status == 401
    assert app.authorize({"Authorization": "Bearer test-secret"}) is None


def test_health_includes_last_check_and_targets():
    app = GatewayApp(model=MODEL, env={"HGC_OPENAI_BASE_URL": "http://col.test/v1"},
                     route_fn=_ok_route([]), last_status_fn=lambda: {"ok": True, "active": "primary"})
    r = app.health()
    assert r.status == 200
    assert r.body["model"] == MODEL
    assert r.body["last_check"]["active"] == "primary"
    names = [t["name"] for t in r.body["configured_targets"]]
    assert "openai-endpoint" in names and "local-colibri" in names


def test_dashboard_is_html_shell():
    app = GatewayApp(model=MODEL, api_key="k", env={}, route_fn=_ok_route([]))
    r = app.dashboard()
    assert r.status == 200
    assert r.content_type.startswith("text/html")
    assert "Hybrid AI Automation" in r.body
    assert "/v1/chat/completions" in r.body


def test_http_server_roundtrip_models_and_chat():
    calls = []
    app = GatewayApp(model=MODEL, api_key="k", env={}, route_fn=_ok_route(calls))
    server = make_server(app, host="127.0.0.1", port=0)
    port = server.server_address[1]
    t = threading.Thread(target=server.serve_forever, daemon=True)
    t.start()
    try:
        base = f"http://127.0.0.1:{port}"
        with httpx.Client(trust_env=False, timeout=5.0) as c:
            assert c.get(f"{base}/v1/models").status_code == 401
            h = {"Authorization": "Bearer k"}
            m = c.get(f"{base}/v1/models", headers=h)
            assert m.status_code == 200
            assert m.json()["data"][0]["id"] == MODEL
            page = c.get(f"{base}/")
            assert page.status_code == 200
            assert page.headers["content-type"].startswith("text/html")
            assert "Hybrid AI Automation" in page.text
            r = c.post(f"{base}/v1/chat/completions", headers=h,
                       json={"model": MODEL, "messages": [{"role": "user", "content": "hi"}]})
            assert r.status_code == 200
            assert r.headers["x-hgc-target"] == "codespace"
            assert r.json()["choices"][0]["message"]["content"] == "hi"
            bad = c.post(f"{base}/v1/chat/completions", headers=h,
                         json={"model": "other", "messages": [{"role": "user", "content": "hi"}]})
            assert bad.status_code == 400
    finally:
        server.shutdown()
        server.server_close()
