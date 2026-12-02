"""Lokale Entwicklung: ein Nutzer "local", Einstellungen und Skills als JSON in `.local/` (steht in .gitignore).

Gespeichert werden nur Einstellungen und Skills, niemals Keys oder Tokens; diese kommen lokal aus `.env`.
Der Server bindet lokal nur an 127.0.0.1, daher gibt es keine Anmeldung.
"""
from __future__ import annotations

import json
import os
import threading
from pathlib import Path
from typing import Mapping

from jira_agent.settings_store import sanitize
from jira_agent.skills import personal_skills_from_json, personal_skills_to_json

NAME = "local"
_ROOT = Path(__file__).resolve().parents[2]
_lock = threading.Lock()


def local_dir() -> Path:
    return Path(os.environ.get("JIRA_AGENT_LOCAL_DIR") or _ROOT / ".local")


def _read(name: str, default):
    try:
        return json.loads((local_dir() / name).read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return default


def _write(name: str, data) -> None:
    folder = local_dir()
    folder.mkdir(parents=True, exist_ok=True)
    tmp = folder / f".{name}.tmp"
    tmp.write_text(json.dumps(data, ensure_ascii=False, indent=2), encoding="utf-8")
    os.replace(tmp, folder / name)


class LocalSettingsStore:
    def load(self) -> dict:
        raw = _read("settings.json", {})
        return sanitize(raw) if isinstance(raw, dict) else {}

    def save(self, settings: dict) -> None:
        with _lock:
            _write("settings.json", sanitize(settings))


class LocalSkillStore:
    def load(self) -> dict[str, dict]:
        return personal_skills_from_json(_read("skills.json", []))

    def save(self, skills: dict[str, dict]) -> None:
        with _lock:
            _write("skills.json", personal_skills_to_json(skills))


def identity(headers: Mapping[str, str] | None) -> tuple[str, None]:
    # Weitergeleitete Header werden lokal nie vertraut.
    return "local", None


def settings_store(email: str, token: str | None) -> LocalSettingsStore:
    return LocalSettingsStore()


def skill_store(email: str, token: str | None) -> LocalSkillStore:
    return LocalSkillStore()
