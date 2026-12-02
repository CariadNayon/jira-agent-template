"""Der Plattform-Adapter wird automatisch gewählt: lokal ohne Anmeldung, auf Databricks mit Nutzer-Headern."""
import pytest

from jira_agent import platform
from jira_agent.runtime import identity

HEADERS = {"X-Forwarded-Email": "real@company.test", "X-Forwarded-Access-Token": "obo-token"}


def test_local_identity_ignores_spoofed_headers(monkeypatch):
    monkeypatch.delenv("DATABRICKS_APP_NAME", raising=False)
    monkeypatch.delenv("DATABRICKS_RUNTIME_VERSION", raising=False)
    assert platform.local_mode_active()
    assert identity(HEADERS) == ("local", None)


@pytest.mark.parametrize("marker", ["DATABRICKS_APP_NAME", "DATABRICKS_RUNTIME_VERSION"])
def test_databricks_uses_forwarded_user(monkeypatch, marker):
    monkeypatch.setenv(marker, "hosted")
    assert platform.current().NAME == "databricks"
    assert identity(HEADERS) == ("real@company.test", "obo-token")
    assert identity({"X-Forwarded-Email": "real@company.test"}) == ("real@company.test", None)


def test_databricks_storage_needs_user_token(monkeypatch):
    from jira_agent.platform import databricks

    assert databricks.settings_store("real@company.test", None) is None
    assert databricks.skill_store("real@company.test", None) is None
    with pytest.raises(ValueError):
        databricks.user_folder("../../etc")
