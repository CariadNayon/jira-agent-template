"""Lokale Entwicklung ohne Databricks: Dateiablage, simulierter Katalog, JIRA_TOKEN aus .env, eigene App-Namen."""
import json

import pytest
from fastapi.testclient import TestClient

from jira_agent import registry
from jira_agent.state import logout


@pytest.fixture
def local_client(monkeypatch):
    monkeypatch.setenv("JIRA_AGENT_LOCAL_MODE", "1")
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


def test_local_catalog_versions_and_owner(local_client, tmp_path, monkeypatch):
    monkeypatch.setattr(registry, "enabled", lambda: True)
    assert local_client.put("/jira/api/skills/bugs", json=SKILL).status_code == 200

    first = local_client.post("/jira/api/registry/skills/bugs/publish", json={}).json()
    assert (first["version"], first["unchanged"]) == (1, False)
    again = local_client.post("/jira/api/registry/skills/bugs/publish", json={}).json()
    assert again["unchanged"] is True
    local_client.put("/jira/api/skills/bugs", json={**SKILL, "anleitung": "Neue Anleitung für offene Bugs."})
    assert local_client.post("/jira/api/registry/skills/bugs/publish", json={}).json()["version"] == 2
    assert "(local)" in local_client.get("/jira/api/registry").json()["location"]

    catalog = tmp_path / ".local" / "catalog.json"
    rows = json.loads(catalog.read_text(encoding="utf-8"))
    rows.append({**rows[0], "skill_name": "fremd", "owner": "someone@example.com"})
    catalog.write_text(json.dumps(rows), encoding="utf-8")
    denied = local_client.post("/jira/api/registry/skills/fremd/remove", json={})
    assert denied.status_code == 409

    removed = local_client.post("/jira/api/registry/skills/bugs/remove", json={}).json()
    assert removed["removed"] is True
    remaining = {r["skill_name"] for r in json.loads(catalog.read_text(encoding="utf-8"))}
    assert remaining == {"fremd"}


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



def test_local_mode_sends_no_traces_to_databricks(monkeypatch):
    import mlflow

    from agent_server.agent import configure_tracing

    calls = []
    monkeypatch.setattr(mlflow.openai, "autolog", lambda *a, **k: calls.append("autolog"))
    monkeypatch.setattr(mlflow.tracing, "disable", lambda: calls.append("disable"))
    monkeypatch.delenv("DATABRICKS_APP_NAME", raising=False)
    monkeypatch.delenv("DATABRICKS_RUNTIME_VERSION", raising=False)

    monkeypatch.setenv("JIRA_AGENT_LOCAL_MODE", "1")
    assert configure_tracing() is False
    monkeypatch.setenv("JIRA_AGENT_LOCAL_MODE", "0")
    assert configure_tracing() is True
    assert calls == ["disable", "autolog"]


def test_local_team_key_error_explains_expired_databricks_login(monkeypatch):
    from jira_agent import llm

    def expired(*_):
        raise ValueError("default auth: cannot get access token: refresh token is invalid")

    monkeypatch.setenv("JIRA_AGENT_LOCAL_MODE", "1")
    monkeypatch.setenv("DATABRICKS_CONFIG_PROFILE", "myprofile")
    monkeypatch.delenv("DATABRICKS_APP_NAME", raising=False)
    monkeypatch.delenv("DATABRICKS_RUNTIME_VERSION", raising=False)
    monkeypatch.delenv("AZURE_OPENAI_KEY", raising=False)
    monkeypatch.setattr(llm, "get_app_secret", expired)
    monkeypatch.setattr(llm, "_central_key", {})
    with pytest.raises(RuntimeError, match="databricks auth login --profile myprofile"):
        llm.central_key({})

