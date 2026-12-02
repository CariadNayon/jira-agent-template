import pytest


@pytest.fixture(autouse=True)
def _isolated_local_dir(tmp_path, monkeypatch):
    """Lokale Ablage (.local/) und JIRA_TOKEN aus .env nie in Tests benutzen."""
    from jira_agent import credentials
    from jira_agent.state import logout

    monkeypatch.setenv("JIRA_AGENT_LOCAL_DIR", str(tmp_path / ".local"))
    monkeypatch.delenv("JIRA_TOKEN", raising=False)
    credentials._local_env_token_off.clear()
    logout("local")
    yield
    credentials._local_env_token_off.clear()
    logout("local")
