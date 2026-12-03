"""Chat-API für die React-Oberfläche (AI SDK v6 UI-Message-Stream), ohne Node- oder MLflow-Server.

Lokal und auf Databricks identisch; nur die Identität kommt über jira_agent.platform aus den Headern.
Der vollständige Verlauf (inkl. Tool-Aufrufe für Bestätigungen) liegt pro Nutzer und Chat im Speicher.
"""
from __future__ import annotations

import asyncio
import json
import logging
import re
import weakref
from uuid import uuid4

from agents import Runner
from fastapi import APIRouter, HTTPException, Request
from fastapi.responses import JSONResponse, Response, StreamingResponse
from openai import APIError

from agent_server.execution import prepared_run
from agent_server.history import normalize_history_items, public_output_item
from jira_agent import CFG, platform
from jira_agent.llm import SetupError
from jira_agent.model_input import make_run_config
from jira_agent.state import user_state

router = APIRouter(prefix="/api")
_log = logging.getLogger("jira_agent.chat")
_CHAT_ID = re.compile(r"^[A-Za-z0-9_-]{1,128}$")
_MAX_TEXT = 100_000
_MAX_CHATS = 20             # pro Nutzer
_MAX_TURNS = 20             # pro Chat
_MAX_REPLAY = 40            # Nachrichten aus dem Browser, wenn der Server den Chat nicht mehr kennt
_MAX_TOOL_OUTPUT = 20_000   # Zeichen pro Tool-Karte im Browser
_NO_REPLAY = (" The agent was not restarted. "
              "If you already approved a Jira change, check its result before repeating that action.")
_locks: weakref.WeakValueDictionary = weakref.WeakValueDictionary()


def _identity(request: Request) -> tuple[str | None, str | None]:
    return platform.current().identity(request.headers)


@router.get("/session")
async def session(request: Request):
    email, _ = _identity(request)
    if not email:
        return {"user": None}
    name = "Local Developer" if email == "local" else email
    return {"user": {"email": email, "name": name, "preferredUsername": email}}


@router.get("/config")
async def config():
    return {"features": {"chatHistory": False, "feedback": False},
            "greeting": "What would you like to know?",
            "obo": {"missingScopes": []}}


@router.get("/history")
async def no_history():
    return Response(status_code=204)


@router.get("/chat/{conversation_id}/stream")
async def no_resume(conversation_id: str):
    # Keine automatische Wiederholung von möglicherweise ändernden Jira-Aktionen.
    return Response(status_code=204)


@router.get("/chat/{conversation_id}")
async def chat_info(conversation_id: str):
    raise HTTPException(404, "Chats are not stored.")


@router.get("/messages/{message_id}")
async def no_stored_messages(message_id: str):
    return Response(status_code=204)


@router.post("/feedback")
async def no_feedback():
    return Response(status_code=204)


def _text(message: object) -> str:
    if not isinstance(message, dict):
        return ""
    parts = message.get("parts")
    if not isinstance(parts, list):
        return ""
    return "\n".join(p["text"] for p in parts if isinstance(p, dict) and p.get("type") == "text"
                     and isinstance(p.get("text"), str)).strip()


def _replayed(previous: object) -> list[dict]:
    """Text-Verlauf aus dem Browser, falls der Server neu gestartet wurde (ohne Tool-Aufrufe)."""
    if not isinstance(previous, list):
        return []
    return [{"role": m["role"], "content": text} for m in previous[-_MAX_REPLAY:]
            if isinstance(m, dict) and m.get("role") in ("user", "assistant") and (text := _text(m))]


def _frame(data: dict) -> str:
    return "data: " + json.dumps(data, ensure_ascii=False, separators=(",", ":")) + "\n\n"


def _error_text(error: Exception) -> str:
    # Eigene Meldungen (fehlender Key, abgelaufener Anhang, Modell ausgelastet …) sind für Nutzer gedacht.
    if isinstance(error, (RuntimeError, ValueError, PermissionError, APIError)):
        return str(error)[:500] or type(error).__name__
    return f"Request failed ({type(error).__name__}). See the server log."


def _tool_input(arguments: object) -> object:
    if isinstance(arguments, str):
        try:
            return json.loads(arguments)
        except ValueError:
            return arguments
    return arguments


def _tool_output(output: object) -> object:
    if isinstance(output, str) and len(output) > _MAX_TOOL_OUTPUT:
        return output[:_MAX_TOOL_OUTPUT] + " …"
    return output


def ui_chunks(event, state: dict):
    """Übersetzt ein Agents-SDK-Stream-Ereignis in AI-SDK-Chunks (Text und Tool-Karten)."""
    if event.type == "raw_response_event":
        if getattr(event.data, "type", "") == "response.output_text.delta":
            delta = getattr(event.data, "delta", "")
            if isinstance(delta, str) and delta:
                if state.get("text_id") is None:
                    state["text_id"] = str(uuid4())
                    yield {"type": "text-start", "id": state["text_id"]}
                yield {"type": "text-delta", "id": state["text_id"], "delta": delta}
        return
    if event.type != "run_item_stream_event":
        return
    item = event.item
    if item.type == "tool_call_item":
        raw = item.raw_item
        call_id = getattr(raw, "call_id", None) or getattr(raw, "id", None)
        name = getattr(raw, "name", None)
        if not call_id or not name:
            return
        yield from close_text(state)
        yield {"type": "tool-input-available", "toolCallId": call_id, "toolName": name,
               "input": _tool_input(getattr(raw, "arguments", None)), "dynamic": True, "providerExecuted": True}
    elif item.type == "tool_call_output_item":
        output = public_output_item(item.to_input_item())
        if output.get("call_id"):
            yield {"type": "tool-output-available", "toolCallId": output["call_id"],
                   "output": _tool_output(output.get("output")), "dynamic": True, "providerExecuted": True}


def close_text(state: dict):
    if state.get("text_id") is not None:
        yield {"type": "text-end", "id": state.pop("text_id")}


@router.post("/chat")
async def chat(request: Request):
    email, _ = _identity(request)
    if not email:
        raise HTTPException(401, "Not signed in.")
    body = await request.json()
    if not isinstance(body, dict):
        raise HTTPException(400, "Expected a JSON object.")
    chat_id = body.get("id")
    if not isinstance(chat_id, str) or not _CHAT_ID.fullmatch(chat_id):
        raise HTTPException(400, "Invalid conversation ID.")
    message = body.get("message")
    text = _text(message) if isinstance(message, dict) and message.get("role") == "user" else ""
    if not text or len(text) > _MAX_TEXT:
        raise HTTPException(400, f"Expected a user message of at most {_MAX_TEXT} characters.")
    headers = dict(request.headers)
    lock = _locks.setdefault((email, chat_id), asyncio.Lock())

    async def events():
        async with lock:
            chats = user_state(email).chats
            previous = chats.get(chat_id)
            history = ([i for turn in previous for i in turn] if previous is not None
                       else _replayed(body.get("previousMessages")))
            user_item = {"role": "user", "content": text}
            messages = normalize_history_items([*history, user_item])
            state: dict = {}
            yield _frame({"type": "start", "messageId": str(uuid4())})
            run = None
            try:
                async with prepared_run(headers, messages, chat_id) as (agent, context, hooks):
                    run = Runner.run_streamed(agent, input=messages, context=context, hooks=hooks,
                                              run_config=make_run_config(), max_turns=CFG["agent"]["max_turns"])
                    hooks.chat_result = run
                    async for event in run.stream_events():
                        if event.type == "raw_response_event":
                            hooks.observe_stream({"type": getattr(event.data, "type", "")})
                        for chunk in ui_chunks(event, state):
                            yield _frame(chunk)
                    outputs = [public_output_item(item.to_input_item()) for item in run.new_items]
                    earlier = previous if previous is not None else ([history] if history else [])
                    turns = [*earlier, [user_item, *outputs]]
                    chats[chat_id] = turns[-_MAX_TURNS:]
                    chats.move_to_end(chat_id)
                    while len(chats) > _MAX_CHATS:
                        chats.popitem(last=False)
            except asyncio.CancelledError:
                if run is not None:
                    run.cancel()
                raise
            except SetupError as exc:
                _log.warning("Chat request failed: %s", exc)
                yield _frame({"type": "data-error", "data": str(exc)})
            except Exception as exc:
                _log.exception("Chat request failed")
                if run is not None:
                    run.cancel()
                for chunk in close_text(state):
                    yield _frame(chunk)
                yield _frame({"type": "data-error", "data": _error_text(exc) + _NO_REPLAY})
            for chunk in close_text(state):
                yield _frame(chunk)
            yield _frame({"type": "finish"})
            yield "data: [DONE]\n\n"

    return StreamingResponse(events(), media_type="text/event-stream",
                             headers={"Cache-Control": "no-cache, no-transform", "X-Accel-Buffering": "no",
                                      "x-vercel-ai-ui-message-stream": "v1"})


@router.post("/files/upload")
async def native_upload():
    return JSONResponse({"error": "Please use the paperclip to attach files."}, status_code=400)
