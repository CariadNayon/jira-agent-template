"""Lokale Ablage für die Entwicklung (uv run start-app --local).

Ersetzt den persönlichen Workspace-Ordner und den Skill-Katalog in Unity Catalog durch JSON-Dateien im
Projektordner `.local/` (steht in .gitignore). Gespeichert werden nur Einstellungen und Skills, niemals Keys
oder Tokens; diese kommen lokal aus `.env`. In Databricks wird dieses Modul nicht benutzt.
"""
from __future__ import annotations

import json
import os
import threading
from datetime import datetime, timezone
from pathlib import Path

from jira_agent.registry import RegistryError, content_hash
from jira_agent.settings_store import sanitize
from jira_agent.skills import personal_skills_from_json, personal_skills_to_json

_ROOT = Path(__file__).resolve().parent.parent
_lock = threading.Lock()


def local_dir() -> Path:
    return Path(os.environ.get("JIRA_AGENT_LOCAL_DIR") or _ROOT / ".local")


def _read(name: str, default):
    path = local_dir() / name
    try:
        return json.loads(path.read_text(encoding="utf-8"))
    except FileNotFoundError:
        return default
    except (OSError, ValueError):
        return default


def _write(name: str, data) -> None:
    folder = local_dir()
    folder.mkdir(parents=True, exist_ok=True)
    tmp = folder / f".{name}.tmp"
    tmp.write_text(json.dumps(data, ensure_ascii=False, indent=2), encoding="utf-8")
    os.replace(tmp, folder / name)


class LocalSettingsStore:
    """Gegenstück zu SettingsStore: .local/settings.json."""

    def load(self) -> dict:
        raw = _read("settings.json", {})
        return sanitize(raw) if isinstance(raw, dict) else {}

    def save(self, settings: dict) -> None:
        with _lock:
            _write("settings.json", sanitize(settings))


class LocalSkillStore:
    """Gegenstück zu PersonalSkillStore: .local/skills.json."""

    def load(self) -> dict[str, dict]:
        return personal_skills_from_json(_read("skills.json", []))

    def save(self, skills: dict[str, dict]) -> None:
        with _lock:
            _write("skills.json", personal_skills_to_json(skills))


class LocalSkillRegistry:
    """Gegenstück zu registry.SkillRegistry: .local/catalog.json mit denselben Regeln (Versionen, Besitzer)."""

    FILE = "catalog.json"

    def _rows(self) -> list[dict]:
        rows = _read(self.FILE, [])
        return [r for r in rows if isinstance(r, dict)] if isinstance(rows, list) else []

    def _of(self, rows: list[dict], name: str) -> list[dict]:
        return sorted((r for r in rows if r.get("skill_name") == name), key=lambda r: int(r.get("version", 0)))

    @staticmethod
    def _summary(row: dict) -> dict:
        return {"name": row["skill_name"], "version": int(row["version"]), "beschreibung": row["description"],
                "owner": row["owner"], "created_at": row["created_at"], "quelle": "katalog"}

    def _state(self, rows: list[dict], name: str) -> dict | None:
        versions = self._of(rows, name)
        return versions[-1] if versions else None

    def list_latest(self) -> list[dict]:
        rows = self._rows()
        names = sorted({r.get("skill_name") for r in rows if r.get("skill_name")})
        latest = [self._state(rows, n) for n in names]
        return [self._summary(r) for r in latest if r and r.get("status") == "published"]

    def get(self, name: str, version: int | None = None) -> dict | None:
        rows = self._rows()
        state = self._state(rows, name)
        if not state or state.get("status") != "published":
            return None
        wanted = int(version if version is not None else state["version"])
        for row in self._of(rows, name):
            if int(row["version"]) == wanted and row.get("status") == "published":
                return {**self._summary(row), "anleitung": row["instructions"]}
        return None

    def publish(self, skill: dict, owner: str) -> dict:
        name, description, instructions = skill["name"], skill["beschreibung"], skill["anleitung"]
        digest = content_hash(name, description, instructions)
        with _lock:
            rows = self._rows()
            state = self._state(rows, name)
            if state and state.get("owner") != owner:
                raise RegistryError(f"/{name} is already published by {state['owner']}. Please choose another name.")
            latest = self.get(name)
            if latest and content_hash(name, latest["beschreibung"], latest["anleitung"]) == digest:
                return {**latest, "unchanged": True}
            rows.append({"skill_name": name, "version": (int(state["version"]) if state else 0) + 1,
                         "description": description, "instructions": instructions, "content_sha256": digest,
                         "owner": owner, "created_at": datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M:%S"),
                         "status": "published"})
            _write(self.FILE, rows)
        return self.get(name)

    def remove(self, name: str, owner: str) -> dict:
        with _lock:
            rows = self._rows()
            state = self._state(rows, name)
            if not state:
                raise RegistryError(f"/{name} is not in the catalog.")
            if state.get("owner") != owner:
                raise RegistryError(f"Only {state['owner']} can remove /{name} from the catalog.")
            _write(self.FILE, [r for r in rows if not (r.get("skill_name") == name and r.get("owner") == owner)])
        return {"name": name, "removed": True, "hidden": False}
