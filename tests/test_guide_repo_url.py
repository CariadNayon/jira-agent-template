"""In-app guide points to the cariad.ghe.com source repository."""
from pathlib import Path


def test_guide_uses_github_clone_url():
    guide = (Path(__file__).resolve().parents[1] / "jira_agent/static/guide.html").read_text(encoding="utf-8")
    assert "git clone https://cariad.ghe.com/cc-techops/jira-agent-template.git" in guide
    assert "github.com/CariadNayon" not in guide
    assert "https://git.hub.vwgroup.com/v8ee318/jira_agent_template.git" not in guide
    assert "permission to read the repository" in guide
    assert "cd jira-agent-template" in guide
