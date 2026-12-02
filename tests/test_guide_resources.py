"""Guide and bundle agree about the app's deployed resource bindings and rights."""
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]
GONE = ("sql-warehouse", "experiment", "MLFLOW", "WAREHOUSE_ID", "catalog.")


def test_onboarding_lists_all_required_resources_and_scope():
    guide = (ROOT / "jira_agent/static/guide.html").read_text(encoding="utf-8")
    section = guide.split('id="infrastructure-guide"', 1)[1].split('<section class="part"', 1)[0]
    for name in ("secret", "jira-token-key", "secret-2"):
        assert f"<code>{name}</code>" in section
    assert "workspace.workspace" in section
    assert "Post-deployment smoke test" in guide
    assert "Break down my open tickets" in guide
    for gone in GONE:
        assert gone not in section


def test_bundle_needs_only_secrets_and_workspace_scope():
    bundle = (ROOT / "databricks.yml").read_text(encoding="utf-8")
    app = (ROOT / "app.yaml").read_text(encoding="utf-8")
    for binding in ("secret", "jira-token-key"):
        assert binding in bundle and binding in app
    for gone in GONE:
        assert gone not in bundle and gone not in app
    assert "- workspace.workspace" in bundle
