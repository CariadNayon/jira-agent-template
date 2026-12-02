import pytest


@pytest.fixture(autouse=True)
def _isolated_local_dir(tmp_path, monkeypatch):
    """Tests laufen wie auf Databricks (Nutzer aus Headern); lokale Tests entfernen DATABRICKS_APP_NAME selbst.

    Lokale Ablage (.local/) und JIRA_TOKEN aus .env werden nie benutzt."""
    from jira_agent import credentials
    from jira_agent.state import logout

    monkeypatch.setenv("DATABRICKS_APP_NAME", "jira-agent-test")
    monkeypatch.setenv("JIRA_AGENT_LOCAL_DIR", str(tmp_path / ".local"))
    monkeypatch.delenv("JIRA_TOKEN", raising=False)
    credentials._local_env_token_off.clear()
    logout("local")
    yield
    credentials._local_env_token_off.clear()
    logout("local")
