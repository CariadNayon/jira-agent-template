"""Lokale Entwicklung ohne Databricks: Dateiablage, JIRA_TOKEN aus .env, eigene App-Namen."""
import json

import pytest
from fastapi.testclient import TestClient

from jira_agent.state import logout


@pytest.fixture
def local_client(monkeypatch):
    monkeypatch.delenv("DATABRICKS_APP_NAME", raising=False)
    monkeypatch.delenv("DATABRICKS_RUNTIME_VERSION", raising=False)
    from fastapi import FastAPI

    from jira_agent.web import install
    app = FastAPI()
    install(app)
    with TestClient(app, base_url="http://127.0.0.1:8000") as c:
        yield c


SKILL = {"beschreibung": "Zeigt offene Bugs", "anleitung": "Suche offene Bugs und fasse sie zusammen."}
JSON = {"content-type": "application/json"}


def _skill_names(client) -> list[str]:
    return [s["name"] for s in client.get("/jira/api/skills").json()]


def test_settings_and_skills_survive_restart(local_client, tmp_path):
    saved = local_client.post("/jira/api/settings", json={"agent_name": "Mein Agent", "rules": "Kurz antworten"})
    assert saved.json()["saved"] is True
    assert local_client.put("/jira/api/skills/bugs", json=SKILL).status_code == 200
    assert (tmp_path / ".local" / "skills.json").exists()

    logout("local")  # wie ein Neustart: Speicher leer, Dateien bleiben
    me = local_client.get("/jira/api/me").json()
    assert me["settings"]["rules"] == "Kurz antworten"
    assert "bugs" in _skill_names(local_client)

    assert local_client.delete("/jira/api/skills/bugs", headers=JSON).status_code == 200
    logout("local")
    assert "bugs" not in _skill_names(local_client)


def test_jira_token_from_env_connects_until_disconnect(local_client, monkeypatch):
    from jira_agent.jira_client import JiraClient
    calls = []

    def myself(self):
        calls.append(1)
        return {"name": "jdoe", "displayName": "Jane Doe"}

    monkeypatch.setattr(JiraClient, "myself", myself)
    monkeypatch.setattr(JiraClient, "check_user", staticmethod(lambda name: name))
    monkeypatch.setenv("JIRA_TOKEN", "secret-token")

    me = local_client.get("/jira/api/me").json()
    assert me["has_jira_token"] is True
    assert "secret-token" not in json.dumps(me)

    assert local_client.delete("/jira/api/credentials", headers=JSON).status_code == 200
    assert local_client.get("/jira/api/me").json()["has_jira_token"] is False
    assert len(calls) == 1


def test_personal_app_name():
    from scripts.deploy import personal_app_name
    assert personal_app_name("nayon.lenz@cariad.technology") == "agent-jira-nayon-lenz"
    long_name = personal_app_name("maximilian.mustermann-schmidt@example.com")
    assert len(long_name) <= 30 and not long_name.endswith("-")
    with pytest.raises(ValueError):
        personal_app_name("@example.com")


def test_merge_skills_never_overwrites():
    from scripts.deploy import merge_skills
    existing = {"a": {"beschreibung": "x", "anleitung": "alt"}}
    local = {"a": {"beschreibung": "x", "anleitung": "neu"}, "team": {}, "b": {"beschreibung": "y", "anleitung": "z"},
             "c": {"beschreibung": "y", "anleitung": "z"}}
    merged, added, skipped = merge_skills(existing, local, {"team"}, limit=2)
    assert merged["a"]["anleitung"] == "alt"
    assert added == ["b"]
    assert len(skipped) == 3



def test_missing_team_key_names_the_env_variable(monkeypatch):
    from jira_agent import llm

    monkeypatch.delenv("AZURE_OPENAI_KEY", raising=False)
    with pytest.raises(RuntimeError, match="AZURE_OPENAI_KEY"):
        llm.central_key({})
    monkeypatch.setenv("AZURE_OPENAI_KEY", " team-key ")
    assert llm.central_key({}) == "team-key"


def test_team_provider_falls_back_to_session_key(monkeypatch):
    from jira_agent import llm

    monkeypatch.delenv("AZURE_OPENAI_KEY", raising=False)
    assert llm.central_key({}, {"azure_key": " session-key "}) == "session-key"
    monkeypatch.setenv("AZURE_OPENAI_KEY", "team-key")
    assert llm.central_key({}, {"azure_key": "session-key"}) == "team-key"


def test_azure_login_loads_team_key_into_memory_only(local_client, monkeypatch):
    import jira_agent.web as web
    monkeypatch.delenv("AZURE_OPENAI_KEY", raising=False)
    me = local_client.get("/jira/api/me").json()
    assert me["azure_login_available"] is True and me["azure_key_ready"] is False

    logins = []
    monkeypatch.setattr(web, "fetch_team_key", lambda vault: "team-key" if logins else "")
    monkeypatch.setattr(web, "azure_login", lambda tenant: logins.append(tenant) or True)
    res = local_client.post("/jira/api/azure-login", headers=JSON)
    assert res.status_code == 200 and "team-key" not in res.text
    assert logins and logins[0]
    me = local_client.get("/jira/api/me").json()
    assert me["azure_key_ready"] is True and "team-key" not in json.dumps(me)


def test_azure_login_failure_names_the_contact(local_client, monkeypatch):
    import jira_agent.web as web
    monkeypatch.setattr(web, "fetch_team_key", lambda vault: "")
    monkeypatch.setattr(web, "azure_login", lambda tenant: False)
    res = local_client.post("/jira/api/azure-login", headers=JSON)
    assert res.status_code == 502 and "nayon.lenz@cariad.technology" in res.json()["detail"]


def test_azure_login_not_available_on_databricks():
    from fastapi import FastAPI

    from jira_agent.web import install
    app = FastAPI()
    install(app)
    with TestClient(app, base_url="http://127.0.0.1:8000") as c:
        assert c.post("/jira/api/azure-login", headers=JSON).status_code == 404


def test_azure_login_uses_key_even_if_az_reports_an_error(local_client, monkeypatch):
    import jira_agent.web as web
    monkeypatch.delenv("AZURE_OPENAI_KEY", raising=False)
    logins = []
    monkeypatch.setattr(web, "fetch_team_key", lambda vault: "team-key" if logins else "")
    monkeypatch.setattr(web, "azure_login", lambda tenant: logins.append(1) or False)
    assert local_client.post("/jira/api/azure-login", headers=JSON).status_code == 200


def test_azure_login_retries_without_windows_broker(monkeypatch):
    import subprocess

    import jira_agent.keyvault as kv
    envs = []

    def fake_run(cmd, **kw):
        envs.append(kw["env"].get("AZURE_CORE_ENABLE_BROKER_ON_WINDOWS"))
        code = 0 if len(envs) == 2 else 1
        return subprocess.CompletedProcess(cmd, code, "", "NoNetwork")

    monkeypatch.setattr(kv.shutil, "which", lambda name: "az")
    monkeypatch.setattr(kv.subprocess, "run", fake_run)
    assert kv.azure_login("tenant") is True
    assert envs[0] != "false" and envs[1] == "false"


def test_azure_disconnect_removes_key_and_signs_out(local_client, monkeypatch):
    import jira_agent.web as web
    monkeypatch.setenv("AZURE_OPENAI_KEY", "team-key")
    signed_out = []
    monkeypatch.setattr(web, "azure_logout", lambda: signed_out.append(1) or True)
    assert local_client.get("/jira/api/me").json()["azure_key_ready"] is True
    res = local_client.delete("/jira/api/azure-login")
    assert res.status_code == 200 and res.json()["az_signed_out"] is True and signed_out
    assert local_client.get("/jira/api/me").json()["azure_key_ready"] is False


def test_azure_disconnect_not_available_on_databricks():
    from fastapi import FastAPI

    from jira_agent.web import install
    app = FastAPI()
    install(app)
    with TestClient(app, base_url="http://127.0.0.1:8000") as c:
        assert c.delete("/jira/api/azure-login").status_code == 404
