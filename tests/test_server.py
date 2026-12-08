"""Server ohne MLflow/Node: Chat-Stream für die React-Oberfläche, Schutz lokal, Identität je Plattform."""
import json
from contextlib import asynccontextmanager
from types import SimpleNamespace

import pytest
from fastapi.testclient import TestClient

import agent_server.chat_api as chat_api
import agent_server.start_server as server
from jira_agent.llm import central_key
from jira_agent.state import logout, user_state


@pytest.fixture
def local(monkeypatch):
    monkeypatch.delenv("DATABRICKS_APP_NAME", raising=False)
    monkeypatch.delenv("DATABRICKS_RUNTIME_VERSION", raising=False)
    yield
    logout("local")


def frames(response) -> list:
    return [json.loads(line[6:]) for line in response.text.splitlines()
            if line.startswith("data: ") and line != "data: [DONE]"]


class FakeRun:
    def __init__(self, events, items):
        self._events, self.new_items, self.cancelled = events, items, False

    async def stream_events(self):
        for event in self._events:
            yield event

    def cancel(self):
        self.cancelled = True


def fake_turn(monkeypatch, seen: list):
    call = SimpleNamespace(call_id="call-1", name="jira_search", arguments='{"jql": "project = X"}')
    output = {"type": "function_call_output", "call_id": "call-1", "output": "1 issue"}
    events = [
        SimpleNamespace(type="raw_response_event", data=SimpleNamespace(type="response.output_text.delta", delta="Let me ")),
        SimpleNamespace(type="run_item_stream_event", item=SimpleNamespace(type="tool_call_item", raw_item=call)),
        SimpleNamespace(type="run_item_stream_event",
                        item=SimpleNamespace(type="tool_call_output_item", to_input_item=lambda: output)),
        SimpleNamespace(type="raw_response_event", data=SimpleNamespace(type="response.output_text.delta", delta="Found 1.")),
    ]
    items = [SimpleNamespace(to_input_item=lambda: {"type": "function_call", "call_id": "call-1", "name": "jira_search",
                                                    "arguments": "{}"}),
             SimpleNamespace(to_input_item=lambda: output),
             SimpleNamespace(to_input_item=lambda: {"role": "assistant", "content": "Found 1."})]

    @asynccontextmanager
    async def prepared(headers, messages, conversation_id):
        seen.append((headers.get("x-forwarded-email"), [dict(m) for m in messages], conversation_id))
        yield object(), object(), SimpleNamespace(observe_stream=lambda e: None, chat_result=None)

    monkeypatch.setattr(chat_api, "prepared_run", prepared)
    monkeypatch.setattr(chat_api.Runner, "run_streamed", lambda *a, **k: FakeRun(events, items))


def message(text):
    return {"role": "user", "parts": [{"type": "text", "text": text}, {"type": "file", "url": "data:x"}]}


def test_chat_streams_text_and_tool_cards_and_keeps_tool_history(local, monkeypatch):
    seen = []
    fake_turn(monkeypatch, seen)
    with TestClient(server.create_app(), base_url="http://127.0.0.1:8000") as c:
        first = c.post("/api/chat", json={"id": "chat-1", "message": message("Show my tickets")})
        second = c.post("/api/chat", json={"id": "chat-1", "message": message("yes ABC123"),
                                           "previousMessages": [message("ignored, server knows the chat")]})
    kinds = [f["type"] for f in frames(first)]
    assert kinds == ["start", "text-start", "text-delta", "text-end", "tool-input-available",
                     "tool-output-available", "text-start", "text-delta", "text-end", "finish"]
    tool = frames(first)[4]
    assert tool["toolName"] == "jira_search" and tool["input"] == {"jql": "project = X"} and tool["dynamic"]
    assert first.headers["x-vercel-ai-ui-message-stream"] == "v1"
    replay = seen[1][1]
    assert replay[0] == {"role": "user", "content": "Show my tickets"}
    assert any(i.get("type") == "function_call_output" for i in replay)       # approvals need the tool history
    assert replay[-1] == {"role": "user", "content": "yes ABC123"}
    assert seen[0][2] == "chat-1"


def test_editing_an_earlier_message_drops_the_replaced_turns(local, monkeypatch):
    seen = []
    fake_turn(monkeypatch, seen)
    answer = {"role": "assistant", "parts": [{"type": "text", "text": "Found 1."}]}
    with TestClient(server.create_app(), base_url="http://127.0.0.1:8000") as c:
        c.post("/api/chat", json={"id": "chat-edit", "message": message("First")})
        c.post("/api/chat", json={"id": "chat-edit", "message": message("Second"),
                                  "previousMessages": [message("First"), answer]})
        assert c.delete("/api/messages/m-2/trailing").status_code == 204
        c.post("/api/chat", json={"id": "chat-edit", "message": message("Second, corrected"),
                                  "previousMessages": [message("First"), answer]})
        c.post("/api/chat", json={"id": "chat-edit", "message": message("Third"),
                                  "previousMessages": [message("First"), answer, message("Second, corrected"), answer]})
    edited = [m.get("content") for m in seen[2][1] if m.get("role") == "user"]
    assert edited == ["First", "Second, corrected"]
    assert [m.get("content") for m in seen[3][1] if m.get("role") == "user"] == ["First", "Second, corrected", "Third"]


def test_unknown_chat_uses_text_history_from_the_browser(local, monkeypatch):
    seen = []
    fake_turn(monkeypatch, seen)
    previous = [message("Earlier question"), {"role": "assistant", "parts": [{"type": "text", "text": "Earlier answer"}]}]
    with TestClient(server.create_app(), base_url="http://127.0.0.1:8000") as c:
        c.post("/api/chat", json={"id": "chat-2", "message": message("Next"), "previousMessages": previous})
    assert seen[0][1] == [{"role": "user", "content": "Earlier question"},
                          {"role": "assistant", "content": "Earlier answer"}, {"role": "user", "content": "Next"}]


def test_chat_errors_are_shown_without_crashing_the_stream(local, monkeypatch):
    @asynccontextmanager
    async def failing(headers, messages, conversation_id):
        raise RuntimeError("Model busy")
        yield
    monkeypatch.setattr(chat_api, "prepared_run", failing)
    with TestClient(server.create_app(), base_url="http://127.0.0.1:8000") as c:
        r = c.post("/api/chat", json={"id": "chat-3", "message": message("hi")})
    errors = [f for f in frames(r) if f["type"] == "data-error"]
    assert "Model busy" in errors[0]["data"] and "not restarted" in errors[0]["data"]
    assert frames(r)[-1]["type"] == "finish"


def test_content_filter_error_is_shown_as_a_short_message():
    from openai import BadRequestError
    import httpx
    response = httpx.Response(400, request=httpx.Request("POST", "https://x.invalid"))
    error = BadRequestError("Error code: 400 - {'code': 'content_filter'}", response=response,
                            body={"code": "content_filter", "message": "filtered"})
    text = chat_api._error_text(error)
    assert "content filter" in text and "Error code" not in text


def test_missing_key_is_a_short_message_without_traceback(local, monkeypatch, caplog):
    monkeypatch.delenv("AZURE_OPENAI_KEY", raising=False)

    @asynccontextmanager
    async def failing(headers, messages, conversation_id):
        central_key({})
        yield
    monkeypatch.setattr(chat_api, "prepared_run", failing)
    with TestClient(server.create_app(), base_url="http://127.0.0.1:8000") as c:
        r = c.post("/api/chat", json={"id": "chat-4", "message": message("hi")})
    errors = [f for f in frames(r) if f["type"] == "data-error"]
    assert "AZURE_OPENAI_KEY" in errors[0]["data"] and "not restarted" not in errors[0]["data"]
    assert frames(r)[-1]["type"] == "finish"
    assert not any(rec.exc_info for rec in caplog.records)


def test_chats_are_separated_per_databricks_user(monkeypatch):
    seen = []
    fake_turn(monkeypatch, seen)
    app = server.create_app()           # conftest: DATABRICKS_APP_NAME is set
    with TestClient(app) as c:
        assert c.post("/api/chat", json={"id": "x", "message": message("hi")}).status_code == 401
        assert c.get("/api/session").json() == {"user": None}
        alice = {"x-forwarded-email": "alice@example.com", "x-forwarded-access-token": "t"}
        c.post("/api/chat", json={"id": "shared", "message": message("alice")}, headers=alice)
        c.post("/api/chat", json={"id": "shared", "message": message("bob")},
               headers={"x-forwarded-email": "bob@example.com", "x-forwarded-access-token": "t"})
    assert seen[1][0] == "bob@example.com" and seen[1][1] == [{"role": "user", "content": "bob"}]
    assert "shared" in user_state("alice@example.com").chats
    logout("alice@example.com")
    logout("bob@example.com")


def test_invalid_chat_requests_are_rejected(local):
    with TestClient(server.create_app(), base_url="http://127.0.0.1:8000") as c:
        assert c.post("/api/chat", json={"id": "../x", "message": message("hi")}).status_code == 400
        assert c.post("/api/chat", json={"id": "abc", "message": {}}).status_code == 400
        assert c.get("/api/chat/any/stream").status_code == 204


def test_local_server_blocks_other_sites_and_hosts(local):
    with TestClient(server.create_app(), base_url="http://127.0.0.1:8000") as c:
        assert c.post("/api/feedback", json={}, headers={"origin": "https://evil.example"}).status_code == 403
        assert c.post("/api/feedback", data={"a": "b"}).status_code == 415
        assert c.post("/api/feedback", json={}, headers={"origin": "http://127.0.0.1:8000"}).status_code == 204
    with TestClient(server.create_app(), base_url="http://attacker.example") as c:
        assert c.get("/health").status_code == 400


def test_serves_prebuilt_ui_with_jira_additions(local, monkeypatch, tmp_path):
    (tmp_path / "assets").mkdir()
    (tmp_path / "index.html").write_text(
        '<html><head><link rel="icon" type="image/x-icon" href="/favicon.ico" /></head><body>Chat</body></html>',
        encoding="utf-8")
    (tmp_path / "assets" / "index.js").write_text("console.log(1)", encoding="utf-8")
    monkeypatch.setattr(server, "UI_DIR", tmp_path)
    with TestClient(server.create_app(), base_url="http://localhost:8000") as c:
        for path in ("/", "/chat/abc"):
            page = c.get(path)
            assert page.status_code == 200 and "/jira/static/ui.js" in page.text
            assert "/jira/static/img/favicon.svg" in page.text and "/favicon.ico" not in page.text
            assert "content-security-policy" in page.headers
        icon = c.get("/jira/static/img/favicon.svg")
        assert icon.status_code == 200 and icon.headers["content-type"] == "image/svg+xml"
        assert c.get("/assets/index.js").status_code == 200
        assert c.get("/assets/missing.js").status_code == 404
        assert c.get("/..%2F..%2Fpyproject.toml").status_code in (200, 404) and "[project]" not in \
            c.get("/..%2F..%2Fpyproject.toml").text


def test_bind_host_is_loopback_locally(local, monkeypatch):
    assert server.bind_host() == "127.0.0.1"
    monkeypatch.setenv("DATABRICKS_APP_NAME", "app")
    assert server.bind_host() == "0.0.0.0"


def test_more_than_one_worker_is_refused():
    with pytest.raises(SystemExit):
        server.require_single_worker(["--workers", "2"])
    server.require_single_worker(["--workers=1"])
