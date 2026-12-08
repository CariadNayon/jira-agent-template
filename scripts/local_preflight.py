"""Prüfung vor dem lokalen Start: .env, JIRA_TOKEN und AZURE_OPENAI_KEY.

Fehlt .env, wird sie aus .env.example angelegt. Fehlende Werte werden im Terminal verdeckt abgefragt
und nur in .env geschrieben (nie ausgegeben). Ohne interaktives Terminal wird nur gewarnt.
"""
from __future__ import annotations

import getpass
import os
import shutil
import sys
import threading
from pathlib import Path

import yaml
from dotenv import dotenv_values, set_key

from jira_agent.keyvault import fetch_team_key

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


def key_vault_key(root: Path) -> str:
    """Team-Key per Azure CLI aus dem Key Vault holen (nur lokal, nur im Speicher). Leer bei Fehler."""
    try:
        cfg = yaml.safe_load((root / "jira_agent" / "config.yaml").read_text(encoding="utf-8"))
        return fetch_team_key(cfg["llm"]["key_vault"])
    except Exception:
        return ""


def ensure_value(env_file: Path, name: str, interactive: bool, root: Path | None = None) -> bool:
    if (dotenv_values(env_file).get(name) or os.environ.get(name) or "").strip():
        _say("OK", f"{name} set")
        return True
    if name == "AZURE_OPENAI_KEY" and root is not None:
        value = key_vault_key(root)
        if value:
            os.environ[name] = value
            _say("OK", f"{name} loaded from Azure Key Vault")
            return True
        _say("!!", "Could not load the key from Azure Key Vault (run: az login --tenant "
                   "c5f6f6e0-4c59-4aa1-bcd7-033f5f211b1c, or ask for access)")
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


def _has_value(env_file: Path, name: str) -> bool:
    return bool((dotenv_values(env_file).get(name) or os.environ.get(name) or "").strip())


def load_key_in_background(root: Path, name: str = "AZURE_OPENAI_KEY") -> None:
    """Team-Key im Hintergrund holen, damit der Start nicht auf die langsame Azure CLI wartet (nur im Speicher)."""
    def work() -> None:
        value = key_vault_key(root)
        if value and not (os.environ.get(name) or "").strip():
            os.environ[name] = value
            _say("OK", f"{name} loaded from Azure Key Vault")
        elif not value:
            _say("!!", f"Could not load {name} from Azure Key Vault - use 'Sign in to Azure' or 'Set AI key' in the app.")
    _say("..", f"{name} is loaded from Azure Key Vault in the background")
    threading.Thread(target=work, name="key-vault-key", daemon=True).start()


def run(root: Path, *, interactive: bool | None = None, background_key: bool = False) -> None:
    if interactive is None:
        interactive = sys.stdin.isatty()
    print("Checking local setup ...", flush=True)
    env_file = ensure_env_file(root)
    for name in FIELDS:
        if background_key and name == "AZURE_OPENAI_KEY" and not _has_value(env_file, name) and shutil.which("az"):
            load_key_in_background(root, name)
            continue
        ensure_value(env_file, name, interactive, root)
