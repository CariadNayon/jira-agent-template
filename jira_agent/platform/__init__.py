"""Wo läuft die App? Alles Plattformspezifische (Anmeldung, Ablage, Remember) liegt in diesem Paket.

- local.py:      Entwicklung auf dem eigenen Rechner. Ein Nutzer "local", Ablage in .local/, kein Login.
- databricks.py: Databricks Apps. Nutzer aus den Headern der App, Ablage im persönlichen Workspace-Ordner.

Die Auswahl passiert automatisch: Databricks setzt DATABRICKS_APP_NAME, lokal fehlt die Variable.
Alle Adapter bieten dieselben Funktionen: identity(headers), settings_store(email, token),
skill_store(email, token). Ein Store hat load() und save(data).
"""
from __future__ import annotations

import os
from types import ModuleType


def on_databricks() -> bool:
    return bool(os.environ.get("DATABRICKS_APP_NAME") or os.environ.get("DATABRICKS_RUNTIME_VERSION"))


def current() -> ModuleType:
    from jira_agent.platform import databricks, local

    return databricks if on_databricks() else local


def local_mode_active() -> bool:
    return not on_databricks()
