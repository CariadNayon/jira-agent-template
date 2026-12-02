"""Prüfung vor dem lokalen Start: .env, JIRA_TOKEN und AZURE_OPENAI_KEY.

Fehlt .env, wird sie aus .env.example angelegt. Fehlende Werte werden im Terminal verdeckt abgefragt
und nur in .env geschrieben (nie ausgegeben). Ohne interaktives Terminal wird nur gewarnt.
"""
from __future__ import annotations

import getpass
import os
import shutil
import sys
from pathlib import Path

from dotenv import dotenv_values, set_key

FIELDS = {
    "JIRA_TOKEN": ("Jira personal access token (Jira > Profile > Personal Access Tokens)",
                   "or use 'Connect Jira' in the app"),
    "AZURE_OPENAI_KEY": ("Azure OpenAI key (from your team lead or the Azure portal)",
                         "or use 'Set AI key' in the app"),
}


def _say(mark: str, text: str) -> None:
    print(f"  {mark} {text}", flush=True)


def ensure_env_file(root: Path) -> Path:
    env_file = root / ".env"
    if not env_file.exists():
        shutil.copy(root / ".env.example", env_file)
        _say("OK", ".env created from .env.example")
    return env_file


def ensure_value(env_file: Path, name: str, interactive: bool) -> bool:
    if (dotenv_values(env_file).get(name) or os.environ.get(name) or "").strip():
        _say("OK", f"{name} set")
        return True
    prompt, alternative = FIELDS[name]
    if not interactive:
        _say("!!", f"{name} is empty in .env - add it there ({alternative}).")
        return False
    print(f"  {prompt}")
    value = getpass.getpass("  Paste it (input hidden, Enter = skip): ").strip()
    if not value:
        _say("!!", f"No {name} - add it to .env later ({alternative}).")
        return False
    set_key(str(env_file), name, value, quote_mode="never")
    os.environ[name] = value
    _say("OK", f"{name} saved to .env")
    return True


def run(root: Path, *, interactive: bool | None = None) -> None:
    if interactive is None:
        interactive = sys.stdin.isatty()
    print("Checking local setup ...", flush=True)
    env_file = ensure_env_file(root)
    for name in FIELDS:
        ensure_value(env_file, name, interactive)
