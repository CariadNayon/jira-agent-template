"""Tests für die Schutzmechanismen des Jira-Agenten (ohne Databricks- oder Jira-Verbindung)."""
import pytest

from jira_agent import state as state_mod
from jira_agent.adapter import RunContext, execute
from jira_agent.tools import Tool, ToolContext

def _write_tool(calls):
    return Tool("jira_comment", "", {}, ("issue_key",), lambda ctx, **kw: calls.append(kw) or {"status": "OK"},
                write=True)


def test_write_tool_requires_code_from_user_message():
    calls = []
    t = _write_tool(calls)
    rc = RunContext(ToolContext(), b"secret", "kommentiere ABC-1")
    first = execute(t, rc, {"issue_key": "ABC-1"})
    assert first["status"] == "BESTAETIGUNG_NOETIG" and not calls

    code = first["code"]
    # Modell schickt den Code, der Nutzer hat ihn aber nicht bestätigt.
    assert execute(t, rc, {"issue_key": "ABC-1", "confirmation_code": code})["status"] == "BESTAETIGUNG_NOETIG"
    # Bestätigter Code gilt nicht für andere Argumente.
    rc_ok = RunContext(ToolContext(), b"secret", f"ja {code.lower()}", actions=rc.actions)
    assert execute(t, rc_ok, {"issue_key": "ABC-2", "confirmation_code": code})["status"] == "BESTAETIGUNG_NOETIG"
    assert not calls

    assert execute(t, rc_ok, {"issue_key": "ABC-1", "confirmation_code": code}) == {"status": "OK"}
    assert calls == [{"issue_key": "ABC-1"}]


def test_session_expires_absolutely_and_is_purged(monkeypatch):
    now = [1_000_000.0]
    monkeypatch.setattr(state_mod.time, "time", lambda: now[0])
    monkeypatch.setattr(state_mod, "_users", {})
    s = state_mod.user_state("a@x.de")
    s.creds["jira_token"] = "t"
    state_mod.user_state("b@x.de")
    for st in state_mod._users.values():
        st.created = now[0]

    now[0] += state_mod._CRED_TTL - 1
    assert state_mod.user_state("a@x.de").creds  # regelmäßige Zugriffe verlängern nicht
    now[0] += 2
    assert not state_mod.user_state("a@x.de").creds
    assert "b@x.de" not in state_mod._users


def test_prepare_rejects_missing_identity_in_app(monkeypatch):
    from jira_agent.runtime import prepare

    monkeypatch.setenv("DATABRICKS_APP_NAME", "agent-jira-v2")
    with pytest.raises(PermissionError):
        prepare({}, [])

