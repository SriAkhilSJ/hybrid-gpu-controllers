import sys, os, json
sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), "..")))
os.environ.setdefault("HGC_OPENAI_BASE_URL", "http://example.test/v1")
os.environ.setdefault("HGC_OPENAI_API_KEY", "test-key")
os.environ.setdefault("HGC_FIXED_MODEL", "inkling-2-mini")
import httpx
from src.adapter.colibri import ColibriAdapter

def _mock(responses):
    def handler(request):
        # responses: dict path -> (status, body)
        key = (request.method, request.url.path)
        if key in responses:
            status, body = responses[key]
            return httpx.Response(status, json=body)
        return httpx.Response(404, json={"error": "not found"})
    return httpx.MockTransport(handler)

def test_health_ok():
    transport = _mock({("GET", "/v1/models"): (200, {"data": [{"id": "inkling-2-mini"}]})})
    a = ColibriAdapter()
    a._client = httpx.Client(transport=transport, base_url="http://example.test")
    # fix base_url handling: adapter builds full urls from base_url
    a.base_url = "http://example.test/v1"
    a._client = httpx.Client(transport=transport, base_url="http://example.test")
    h = a.health()
    assert h["ok"] is True

def test_chat():
    transport = _mock({("POST", "/v1/chat/completions"): (200, {"choices": [{"message": {"content": "hi"}}]})})
    a = ColibriAdapter()
    a.base_url = "http://example.test/v1"
    a._client = httpx.Client(transport=transport, base_url="http://example.test")
    out = a.chat([{"role": "user", "content": "hi"}])
    assert out["choices"][0]["message"]["content"] == "hi"

def test_model_fixed():
    a = ColibriAdapter(model="inkling-2-mini")
    assert a.model == "inkling-2-mini"
