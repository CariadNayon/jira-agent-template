"""Databricks Apps: Nutzer aus den Headern der App, Ablage im persönlichen Workspace-Ordner (mit Nutzerrechten).

Pfad: /Users/<email>/.jira-agent/ (settings.json, skills.json, credentials/). Gespeichert werden nur Felder
ohne Geheimnisse; gemerkte Jira-Tokens liegen ausschließlich verschlüsselt dort (jira_agent/credentials.py).
Das Databricks-SDK wird nur hier und erst bei Bedarf importiert.
"""
from __future__ import annotations

import io
import json
import re
from typing import Mapping

from jira_agent.settings_store import sanitize
from jira_agent.skills import personal_skills_from_json, personal_skills_to_json

NAME = "databricks"
_EMAIL_RE = re.compile(r"[\w.+\-]+@[\w\-]+(\.[\w\-]+)+")


def identity(headers: Mapping[str, str] | None) -> tuple[str | None, str | None]:
    h = {k.lower(): v for k, v in (headers or {}).items()}
    return h.get("x-forwarded-email"), h.get("x-forwarded-access-token")


def user_client(token: str):
    """WorkspaceClient mit den Rechten des angemeldeten Nutzers (User Authorization der App)."""
    from databricks.sdk import WorkspaceClient

    return WorkspaceClient(token=token, auth_type="pat")


def user_folder(email: str) -> str:
    if not _EMAIL_RE.fullmatch(email or ""):
        raise ValueError("Invalid user identity.")
    return f"/Users/{email}/.jira-agent"


class _WorkspaceJson:
    def __init__(self, client, path: str):
        self.w = client
        self.path = path

    def read(self, default):
        from databricks.sdk.errors import NotFound, ResourceDoesNotExist

        try:
            with self.w.workspace.download(self.path) as f:
                return json.loads(f.read().decode("utf-8"))
        except (NotFound, ResourceDoesNotExist):
            return default

    def write(self, data) -> None:
        from databricks.sdk.service.workspace import ImportFormat

        body = json.dumps(data, ensure_ascii=False, indent=2).encode("utf-8")
        self.w.workspace.mkdirs(self.path.rsplit("/", 1)[0])
        self.w.workspace.upload(self.path, io.BytesIO(body), format=ImportFormat.AUTO, overwrite=True)


class SettingsStore(_WorkspaceJson):
    def __init__(self, client, email: str):
        super().__init__(client, user_folder(email) + "/settings.json")

    def load(self) -> dict:
        raw = self.read({})
        return sanitize(raw) if isinstance(raw, dict) else {}

    def save(self, settings: dict) -> None:
        self.write(sanitize(settings))


class PersonalSkillStore(_WorkspaceJson):
    def __init__(self, client, email: str):
        super().__init__(client, user_folder(email) + "/skills.json")

    def load(self) -> dict[str, dict]:
        return personal_skills_from_json(self.read([]))

    def save(self, skills: dict[str, dict]) -> None:
        self.write(personal_skills_to_json(skills))


def settings_store(email: str, token: str | None) -> SettingsStore | None:
    return SettingsStore(user_client(token), email) if token else None


def skill_store(email: str, token: str | None) -> PersonalSkillStore | None:
    return PersonalSkillStore(user_client(token), email) if token else None
