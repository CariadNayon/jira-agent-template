"""Prüfung vor dem lokalen Start: .env, JIRA_TOKEN und AZURE_OPENAI_KEY.

Fehlt .env, wird sie aus .env.example angelegt. Fehlende Werte werden im Terminal verdeckt abgefragt
und nur in .env geschrieben (nie ausgegeben). Ohne interaktives Terminal wird nur gewarnt.
"""
from __future__ import annotations

import getpass
import os
import shutil
import subprocess
import sys
from pathlib import Path

import yaml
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


def key_vault_key(root: Path) -> str:
    """Team-Key per Azure CLI aus dem Key Vault holen (nur lokal, nur im Speicher). Leer bei Fehler."""
    try:
        cfg = yaml.safe_load((root / "jira_agent" / "config.yaml").read_text(encoding="utf-8"))
        vault = cfg["llm"]["key_vault"]
        az = shutil.which("az")
        if not az:
            return ""
        result = subprocess.run(
            [az, "keyvault", "secret", "show", "--vault-name", vault["name"], "--name", vault["secret"],
             "--query", "value", "-o", "tsv"],
            capture_output=True, text=True, timeout=30, shell=False)
    except Exception:
        return ""
    return result.stdout.strip() if result.returncode == 0 else ""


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


def run(root: Path, *, interactive: bool | None = None) -> None:
    if interactive is None:
        interactive = sys.stdin.isatty()
    print("Checking local setup ...", flush=True)
    env_file = ensure_env_file(root)
    for name in FIELDS:
        ensure_value(env_file, name, interactive, root)
