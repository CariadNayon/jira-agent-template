"""Erlaubte Felder der persönlichen Einstellungen. Keys und Tokens werden nie gespeichert.

Die Ablage selbst übernimmt der Plattform-Adapter (jira_agent/platform/).
"""
from __future__ import annotations

ALLOWED = {
    "agent_name": str,
    "rules": str,
    "llm_provider": str,
    "azure_endpoint": str,
    "azure_deployment": str,
    "azure_api_version": str,
}
AGENT_NAME_MAX = 40


def sanitize(settings: dict) -> dict:
    out = {key: settings[key] for key, typ in ALLOWED.items() if isinstance(settings.get(key), typ)}
    if "agent_name" in out:
        out["agent_name"] = " ".join(out["agent_name"].split())[:AGENT_NAME_MAX]
    return out