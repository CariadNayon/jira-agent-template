"""The guide stays short: local start, own deploy, and hover info points."""
import re
from html.parser import HTMLParser
from pathlib import Path

GUIDE = Path(__file__).resolve().parents[1] / "jira_agent/static/guide.html"


class GuideParser(HTMLParser):
    def __init__(self):
        super().__init__(convert_charrefs=True)
        self.ids = set()
        self.tips = []

    def handle_starttag(self, tag, attrs):
        attributes = dict(attrs)
        if "id" in attributes:
            assert attributes["id"] not in self.ids, f"Duplicate guide id: {attributes['id']}"
            self.ids.add(attributes["id"])
        if "info" in (attributes.get("class") or "").split():
            self.tips.append(attributes.get("data-tip") or "")


def test_develop_chapter_uses_local_start_and_own_deploy():
    html = GUIDE.read_text(encoding="utf-8")
    section = html.split('<section class="part" id="ai-development">', 1)[1].split('<section class="part" id="skills-guide">', 1)[0]
    for text in ("git clone https://cariad.ghe.com/cc-techops/jira-agent-template.git", "uv run start-app",
                 "http://127.0.0.1:8000", "start-app --reload", "Use Azure key", "git checkout -b &lt;yourname&gt;-agent",
                 "git push -u origin &lt;yourname&gt;-agent", "Never push to <code>main</code>", "24/7"):
        assert text in section
    for removed in ("Genie Code", "Deploy with another source", "start-local", "start-app --local", "Node.js,"):
        assert removed not in html


def test_guide_anchors_are_unique_and_links_resolve():
    html = GUIDE.read_text(encoding="utf-8")
    parser = GuideParser()
    parser.feed(html)
    for anchor in ("start", "jira-token", "ai-development", "ai-run", "ai-deploy", "skills-guide",
                   "zugriffe", "remember-tokens-setup", "nutzen"):
        assert anchor in parser.ids
    for target in re.findall(r'href="#([^"]+)"', html):
        assert target in parser.ids, target
    assert parser.tips and all(tip.strip() for tip in parser.tips)
