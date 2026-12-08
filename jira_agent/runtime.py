"""Baut pro Anfrage den Agenten mit Identität, Keys, Einstellungen und Rechten des angemeldeten Nutzers."""
from __future__ import annotations

import re
from datetime import datetime, timezone
from pathlib import Path
from typing import Mapping

from jira_agent import CFG
from jira_agent.adapter import RunContext, available_tools, build_function_tools
from jira_agent.jira_client import JiraClient
from jira_agent.llm import build_model
from jira_agent import platform
from jira_agent.skills import active_skill_invocation, skills_prompt, team_skills
from jira_agent.state import FileSink, UploadSink, UserState, user_state
from jira_agent.tools import ToolContext
from jira_agent.uploads import prepare_uploads

DEFAULT_SETTINGS = {
    "agent_name": "",
    "rules": CFG["agent"]["default_rules"].strip(),
    "llm_provider": CFG["llm"]["provider"],
    "azure_endpoint": "",
    "azure_deployment": "",
    "azure_api_version": "",
}

PROMPT_DIR = Path(__file__).resolve().parent / "prompts"


def _prompt(name: str) -> str:
    return (PROMPT_DIR / name).read_text(encoding="utf-8")


INSTRUCTIONS = _prompt("system.md")
JIRA_GUIDANCE = _prompt("jira.md").rstrip("\n")
UPLOAD_GUIDANCE = _prompt("uploads.md").rstrip("\n")


def capability_guidance(names: set[str]) -> str:
    sections = []
    if any(name.startswith('jira_') for name in names):
        sections.append(JIRA_GUIDANCE)
    if names.intersection({'read_uploaded_file', 'read_pdf_pages', 'analyze_uploaded_table'}):
        sections.append(UPLOAD_GUIDANCE)
    return '\n'.join(sections)



def default_agent_name(display_name: str | None) -> str:
    """'Lenz, Nayon' -> 'Nayon’s Jira Agent', 'Klaus Meier' -> 'Klaus’ Jira Agent', ohne Namen -> 'Jira Agent'."""
    name = re.sub(r"\(.*?\)", "", display_name or "").strip()
    first = name.split(",", 1)[1].strip() if "," in name else name
    first = first.split()[0] if first.split() else ""
    if not first:
        return "Jira Agent"
    suffix = "’" if first[-1].lower() == "s" else "’s"
    return f"{first}{suffix} Jira Agent"


def agent_name(state: UserState, settings: dict) -> str:
    return (settings.get("agent_name") or "").strip() or default_agent_name(state.jira_display_name)


def identity(headers: Mapping[str, str]) -> tuple[str | None, str | None]:
    return platform.current().identity(headers)


def _load(kind: str, email: str, token: str | None):
    if not email:
        return {}
    try:
        store = getattr(platform.current(), kind)(email, token)
        return store.load() if store is not None else {}
    except Exception:
        return {}


def load_settings(state: UserState, email: str, token: str | None) -> dict:
    if state.settings is None:
        state.settings = {**DEFAULT_SETTINGS, **_load("settings_store", email, token)}
    return state.settings


def last_user_text(messages: list[dict]) -> str:
    for m in reversed(messages):
        if m.get("role") == "user":
            c = m.get("content")
            if isinstance(c, str):
                return c
            if isinstance(c, list):
                return " ".join(p.get("text", "") for p in c if isinstance(p, dict))
    return ""


def load_personal_skills(state: UserState, email: str, token: str | None) -> dict:
    if state.skills is None:
        state.skills = _load("skill_store", email, token)
    return state.skills


def all_skills(state: UserState, email: str, token: str | None) -> dict:
    """Persönliche und Team-Skills; bei gleichem Namen gilt der Team-Skill."""
    return {**load_personal_skills(state, email, token), **team_skills()}


def prepare(headers: Mapping[str, str], messages: list[dict], conversation_id: str = ""):
    """Liefert (agent, run_context) für Runner.run(agent, messages, context=run_context)."""
    from agents import Agent

    email, token = identity(headers)
    if not email:
        # Ohne Nutzerkennung teilen sich alle Aufrufer den Zustand "local" – nur lokal zulässig.
        if platform.on_databricks():
            raise PermissionError("Request rejected: missing user identity (x-forwarded-email).")
        email = "local"
    state = user_state(email)
    from jira_agent.credentials import restore_jira
    restore_jira(state, email, token)
    settings = load_settings(state, email, token)
    uploads, prepared = prepare_uploads(email, messages, conversation_id,
                                        images_enabled=CFG["llm"].get("supports_images", False))
    messages[:] = prepared
    uploaded = uploads.list()
    tool_ctx = ToolContext(
        jira=JiraClient(CFG["jira"]["base_url"], state.creds["jira_token"]) if state.creds.get("jira_token") else None,
        files=FileSink(email),
        uploads=uploads if uploaded else None,
        enabled_tools=CFG["agent"].get("enabled_tools"),
        vision=bool(CFG["llm"].get("supports_images", False)),
    )
    user_text = last_user_text(messages)
    # An expensive all-project Change Request aggregation must not be offered for
    # generic personal-work follow-ups. Hide it unless explicitly requested.
    if not re.search(r'\bchange[ -]?requests?\b|\bCRs\b', user_text, re.I):
        tool_ctx.enabled_tools = [
            t.name for t in available_tools(tool_ctx)
            if t.name != "jira_breakdown_change_requests"
        ]
    tools = available_tools(tool_ctx)
    tool_names = {t.name for t in tools}
    available_skills = all_skills(state, email, token)
    skill_request = active_skill_invocation(messages, available_skills)
    instructions = INSTRUCTIONS.format(
        name=agent_name(state, settings),
        tool_names=", ".join(t.name for t in tools),
        guidance=capability_guidance(tool_names),
        rules=settings["rules"] or "(none)",
        jira=f"connected as {state.jira_user}" if tool_ctx.jira else
             "not connected; direct the user to Connect Jira or Settings → Connections",
        uploads=", ".join(f"{u['name']} (id: {u['id']})" for u in uploaded) or "(none)",
        today=datetime.now(timezone.utc).strftime("%Y-%m-%d"),
        skills=skills_prompt(available_skills, skill_request if skill_request is not None else user_text),
    )
    model = build_model(settings["llm_provider"], CFG["llm"], settings, state.creds)
    model_settings = getattr(model, '_jira_agent_model_settings', None)
    model_options = {'model_settings': model_settings} if model_settings is not None else {}
    agent = Agent(name="Jira Agent", instructions=instructions, model=model, tools=build_function_tools(tool_ctx), **model_options)
    return agent, RunContext(tool_ctx, state.secret, user_text, actions=state.actions,
                             conversation_id=f"{state.jira_user or ''}|{conversation_id}")
