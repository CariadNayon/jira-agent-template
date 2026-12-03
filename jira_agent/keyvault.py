"""Azure-Anmeldung und Team-Key aus dem Key Vault (nur lokal, über die Azure CLI `az`).

Der Key wird nur zurückgegeben und im Speicher gehalten; er wird nie geloggt oder in Dateien geschrieben.
"""
from __future__ import annotations

import logging
import os
import shutil
import subprocess

_log = logging.getLogger(__name__)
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
            _log.warning("Azure sign-in: 'az' (Azure CLI) not found on PATH.")
            return False
        cmd = [az, "login", "--only-show-errors"] + (["--tenant", tenant] if tenant else [])
        # Ohne Tastatur: keine Subscription-Abfrage (sonst wartet az im Hintergrund ewig).
        env = {**os.environ, "AZURE_CORE_LOGIN_EXPERIENCE_V2": "off"}
        result = subprocess.run(cmd, capture_output=True, text=True, timeout=timeout, shell=False,
                                stdin=subprocess.DEVNULL, env=env)
        if result.returncode != 0:
            _log.warning("Azure sign-in failed: %s", (result.stderr or "").strip()[:300])
            # Der Windows-Anmelde-Broker (WAM) scheitert manchmal mit "NoNetwork": dann normale Browser-Anmeldung.
            _log.info("Azure sign-in: retrying in the browser without the Windows broker.")
            env["AZURE_CORE_ENABLE_BROKER_ON_WINDOWS"] = "false"
            result = subprocess.run(cmd, capture_output=True, text=True, timeout=timeout, shell=False,
                                    stdin=subprocess.DEVNULL, env=env)
            if result.returncode != 0:
                _log.warning("Azure sign-in retry failed: %s", (result.stderr or "").strip()[:300])
        return result.returncode == 0
    except subprocess.TimeoutExpired:
        _log.warning("Azure sign-in timed out after %s s.", timeout)
        return False
    except Exception as e:
        _log.warning("Azure sign-in failed: %s", type(e).__name__)
        return False


def azure_logout(timeout: int = 60) -> bool:
    """`az logout`: meldet die Azure CLI auf diesem Rechner ab. True bei Erfolg."""
    try:
        az = shutil.which("az")
        if not az:
            return False
        return subprocess.run([az, "logout"], capture_output=True, text=True, timeout=timeout, shell=False,
                              stdin=subprocess.DEVNULL).returncode == 0
    except Exception:
        return False
