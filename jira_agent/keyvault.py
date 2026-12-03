"""Azure-Anmeldung und Team-Key aus dem Key Vault (nur lokal, über die Azure CLI `az`).

Der Key wird nur zurückgegeben und im Speicher gehalten; er wird nie geloggt oder in Dateien geschrieben.
"""
from __future__ import annotations

import shutil
import subprocess

HELP_CONTACT = "nayon.lenz@cariad.technology"


def fetch_team_key(vault: dict) -> str:
    """Key per `az keyvault secret show` holen. Leer bei jedem Fehler (kein az, nicht angemeldet, keine Rechte)."""
    try:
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


def azure_login(tenant: str, timeout: int = 180) -> bool:
    """`az login` ausführen (öffnet den Browser auf diesem Rechner). True bei Erfolg."""
    try:
        az = shutil.which("az")
        if not az:
            return False
        cmd = [az, "login", "--only-show-errors"] + (["--tenant", tenant] if tenant else [])
        return subprocess.run(cmd, capture_output=True, text=True, timeout=timeout, shell=False).returncode == 0
    except Exception:
        return False
