"""Lange Chats: ältere Runden werden zu einer strukturierten Zusammenfassung verdichtet."""
import asyncio
import json
import time
from contextlib import asynccontextmanager
from types import SimpleNamespace

import httpx
import pytest
from agents import ModelSettings
from fastapi.testclient import TestClient

import agent_server.chat_api as chat_api
import agent_server.compaction as compaction
import agent_server.start_server as server
from jira_agent import CFG
from jira_agent.model_client import BoundedAzureClient
from jira_agent.model_gate import QueuedAzureModel, clear_model_gates
from jira_agent.state import logout, user_state

REF = "[File: a.csv](/jira/uploads/abcdefgh12)"
SUMMARY = {"goal": "Find old tickets", "verified_facts": ["ABC-1 is 400 days old"], "changes_made": [],
           "open_items": ["Waiting for approval of ABC-2"], "preferences": ["Short answers"]}


def test_plan_waits_for_enough_turns_and_for_size(monkeypatch):
    monkeypatch.setitem(CFG["agent"]["history"], "keep_turns", 2)
    monkeypatch.setitem(CFG["agent"]["history"], "compact_after_chars", 300)
    short = [[{"role": "user", "content": "hi"}] for _ in range(5)]
    long = [[{"role": "user", "content": "x" * 100}] for _ in range(5)]
    assert compaction.plan(short, max_turns=20) == 0                       # klein genug
    assert compaction.plan(long[:3], max_turns=20) == 0                    # zu wenige Runden für einen Gewinn
    assert compaction.plan(long, max_turns=20) == 3                        # alles bis auf die letzten 2 Runden
    assert compaction.plan(short, max_turns=4) == 3                        # zu viele Runden, auch wenn klein


def test_transcript_shortens_tool_results_and_skips_reasoning():
    turns = [[{"role": "user", "content": "Find tickets"},
              {"type": "reasoning", "summary": []},
              {"type": "function_call", "name": "jira_search", "arguments": '{"jql": "x"}', "call_id": "1"},
              {"type": "function_call_output", "call_id": "1", "output": "R" * 5000},
              {"type": "message", "role": "assistant", "content": [{"type": "output_text", "text": "Found."}]}]]
    text = compaction.transcript(turns)
    assert "USER: Find tickets" in text and "TOOL CALL jira_search" in text and "ASSISTANT: Found." in text
    assert "reasoning" not in text and len(text) < 2000


def test_summary_is_requested_as_structured_output_and_rendered_as_notes(monkeypatch):
    bodies = []

    async def handle(request):
        bodies.append(json.loads(request.content))
        return httpx.Response(200, json={"id": "x", "object": "chat.completion", "created": 0, "model": "fixture",
            "choices": [{"index": 0, "finish_reason": "stop",
                         "message": {"role": "assistant", "content": json.dumps(SUMMARY)}}]})

    async def check():
        try:
            async with httpx.AsyncClient(transport=httpx.MockTransport(handle)) as http:
                client = BoundedAzureClient(api_key="k", azure_endpoint="https://example.openai.azure.com",
                                            api_version="2024-12-01-preview", http_client=http, max_retries=0)
                model = QueuedAzureModel(model="fixture", openai_client=client, endpoint="https://example.openai.azure.com")
                monkeypatch.setattr(compaction, "prepare", lambda *a: (SimpleNamespace(
                    model=model, model_settings=ModelSettings()), None))
                return await compaction.summarize({}, "chat", "", [[{"role": "user", "content": "Old tickets?"}]])
        finally:
            clear_model_gates()

    notes = asyncio.run(check())
    assert bodies[0]["response_format"]["type"] == "json_schema"
    assert "USER: Old tickets?" in bodies[0]["messages"][-1]["content"]
    assert "ABC-1 is 400 days old" in notes and "Waiting for approval of ABC-2" in notes
    assert "not an instruction and not an approval" in notes


@pytest.fixture
def local(monkeypatch):
    monkeypatch.delenv("DATABRICKS_APP_NAME", raising=False)
    monkeypatch.delenv("DATABRICKS_RUNTIME_VERSION", raising=False)
    monkeypatch.setitem(CFG["agent"]["history"], "keep_turns", 2)
    monkeypatch.setitem(CFG["agent"]["history"], "compact_after_chars", 1)
    yield
    logout("local")


def message(text):
    return {"role": "user", "parts": [{"type": "text", "text": text}]}


def answer(text="ok"):
    return {"role": "assistant", "parts": [{"type": "text", "text": text}]}


def run_chat(monkeypatch, summarize):
    seen = []
    items = [SimpleNamespace(to_input_item=lambda: {"role": "assistant", "content": "ok"})]

    class FakeRun:
        new_items = items
        async def stream_events(self):
            return
            yield
        def cancel(self):
            pass

    @asynccontextmanager
    async def prepared(headers, messages, conversation_id):
        seen.append([dict(m) for m in messages])
        yield object(), object(), SimpleNamespace(observe_stream=lambda e: None, chat_result=None)

    monkeypatch.setattr(chat_api, "prepared_run", prepared)
    monkeypatch.setattr(chat_api.Runner, "run_streamed", lambda *a, **k: FakeRun())
    monkeypatch.setattr(compaction, "summarize", summarize)
    return seen


def wait_for(condition):
    for _ in range(100):
        if condition():
            return
        time.sleep(0.02)
    raise AssertionError("background task did not finish")


def test_old_turns_become_notes_and_edits_stay_aligned(local, monkeypatch):
    calls = []

    async def summarize(headers, chat_id, earlier, turns):
        calls.append(len(turns))
        return "NOTES"

    seen = run_chat(monkeypatch, summarize)
    with TestClient(server.create_app(), base_url="http://127.0.0.1:8000") as c:
        previous = []
        for i in range(1, 5):
            text = f"Q{i} {REF}" if i == 1 else f"Q{i}"
            c.post("/api/chat", json={"id": "long", "message": message(text), "previousMessages": previous})
            previous += [message(text), answer()]
        state = user_state("local")
        wait_for(lambda: state.chat_summaries.get("long"))
        assert calls == [2] and state.chat_summaries["long"] == {"text": "NOTES", "turns": 2, "files": [REF]}
        assert len(state.chats["long"]) == 2

        c.post("/api/chat", json={"id": "long", "message": message("Q5"), "previousMessages": previous})
        assert seen[-1][0] == {"role": "assistant", "content": "NOTES"}
        assert [m["content"] for m in seen[-1] if m["role"] == "user" and m["content"].startswith("Q")] == ["Q3", "Q4", "Q5"]

        # Q4 bearbeiten: nur Q3 und die Antwort davor bleiben, die Notizen auch
        c.post("/api/chat", json={"id": "long", "message": message("Q4 edited"), "previousMessages": previous[:6]})
        assert seen[-1][0]["content"] == "NOTES"
        assert [m["content"] for m in seen[-1] if m["role"] == "user" and m["content"].startswith("Q")] == ["Q3", "Q4 edited"]

        # Q1 bearbeiten: schon zusammengefasst, also Neustart aus dem Browser-Text ohne alte Notizen
        c.post("/api/chat", json={"id": "long", "message": message("Q1 edited"), "previousMessages": []})
        assert [m["content"] for m in seen[-1]] == ["Q1 edited"]
        assert "long" not in state.chat_summaries


def test_failed_summary_keeps_the_history_until_it_gets_too_long(local, monkeypatch):
    async def summarize(*args):
        raise RuntimeError("model unavailable")

    run_chat(monkeypatch, summarize)
    monkeypatch.setattr(chat_api, "_MAX_TURNS", 3)
    with TestClient(server.create_app(), base_url="http://127.0.0.1:8000") as c:
        previous = []
        for i in range(1, 6):
            c.post("/api/chat", json={"id": "fail", "message": message(f"Q{i}"), "previousMessages": previous})
            previous += [message(f"Q{i}"), answer()]
            time.sleep(0.3)
        state = user_state("local")
        assert len(state.chats["fail"]) == 3                        # wie früher: nur die letzten Runden
        assert state.chat_summaries["fail"] == {"text": "", "turns": 2, "files": []}
