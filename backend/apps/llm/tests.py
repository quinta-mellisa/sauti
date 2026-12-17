import httpx
import pytest

from apps.llm.providers import AIServerUnavailable, OllamaProvider, Role


def provider(handler):
    return OllamaProvider(base_url="http://vm:11434", retries=0, transport=httpx.MockTransport(handler))


def test_chat_returns_content_and_tool_calls():
    def handler(req):
        return httpx.Response(200, json={"message": {"content": "ok", "tool_calls": [
            {"function": {"name": "customer_balance", "arguments": {"customer": "Twiga"}}}]}})
    res = provider(handler).chat([{"role": "user", "content": "hi"}], role=Role.AGENT)
    assert res.content == "ok" and res.tool_calls == [{"name": "customer_balance", "arguments": {"customer": "Twiga"}}]


def test_chat_json_retries_once_on_bad_json():
    replies = iter(["not json", '{"a": 1}'])
    def handler(req):
        return httpx.Response(200, json={"message": {"content": next(replies)}})
    data, _ = provider(handler).chat_json([{"role": "user", "content": "x"}], schema={"type": "object"})
    assert data == {"a": 1}


def test_unreachable_server_gives_clear_error():
    def handler(req):
        raise httpx.ConnectError("down")
    with pytest.raises(AIServerUnavailable):
        provider(handler).chat([{"role": "user", "content": "hi"}])
