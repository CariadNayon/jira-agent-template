"""Pre-flight for `start-app --local`: make sure everything a local start needs exists.

Checks (and fixes where possible): .env, JIRA_TOKEN, Node.js, Databricks CLI and a
valid Databricks login for the team AI key. Installs missing tools with winget on
Windows. Without an interactive terminal it only reports problems and never blocks.
"""

from __future__ import annotations

import getpass
import os
import platform
import re
import shutil
import subprocess
import sys
from pathlib import Path

from dotenv import dotenv_values, set_key

WORKSPACE_HOST = "https://adb-7405607647180981.1.azuredatabricks.net"
DEFAULT_PROFILE = "jira-agent"
MIN_CLI = (0, 296, 0)
NODE_WINGET = "OpenJS.NodeJS.LTS"
CLI_WINGET = "Databricks.DatabricksCLI"


def _say(mark: str, text: str) -> None:
    print(f"  {mark} {text}", flush=True)


def _version(text: str) -> tuple[int, int, int] | None:
    match = re.search(r"(\d+)\.(\d+)\.(\d+)", text or "")
    return tuple(int(part) for part in match.groups()) if match else None


def _output(cmd: list[str]) -> str:
    try:
        return subprocess.run(cmd, capture_output=True, text=True, timeout=60).stdout.strip()  # nosemgrep: dangerous-subprocess-use-audit
    except (OSError, subprocess.SubprocessError):
        return ""


def node_supported(version: tuple[int, int, int] | None) -> bool:
    """Vite needs Node.js 20.19+, 22.12+ or 23+."""
    if version is None:
        return False
    major, minor, _ = version
    return (major == 20 and minor >= 19) or (major == 22 and minor >= 12) or major >= 23


def _refresh_path() -> None:
    """Pick up PATH entries that winget just added (Windows registry)."""
    if platform.system() != "Windows":
        return
    import winreg

    entries = []
    for root, key in ((winreg.HKEY_LOCAL_MACHINE, r"SYSTEM\CurrentControlSet\Control\Session Manager\Environment"),
                      (winreg.HKEY_CURRENT_USER, "Environment")):
        try:
            with winreg.OpenKey(root, key) as handle:
                entries.append(os.path.expandvars(winreg.QueryValueEx(handle, "Path")[0]))
        except OSError:
            continue
    current = os.environ.get("PATH", "")
    known = {part.lower() for part in current.split(os.pathsep)}
    extra = [part for value in entries for part in value.split(os.pathsep) if part and part.lower() not in known]
    if extra:
        os.environ["PATH"] = os.pathsep.join([current, *extra])


def _winget(verb: str, package: str, label: str) -> bool:
    winget = shutil.which("winget") if platform.system() == "Windows" else None
    if not winget:
        return False
    _say("..", f"{'Installing' if verb == 'install' else 'Updating'} {label} with winget ...")
    result = subprocess.run(  # nosemgrep: dangerous-subprocess-use-audit
        [winget, verb, "--id", package, "-e", "--silent",
         "--accept-package-agreements", "--accept-source-agreements"],
    )
    _refresh_path()
    return result.returncode == 0


def ensure_env_file(root: Path) -> Path:
    env_file = root / ".env"
    if not env_file.exists():
        shutil.copy(root / ".env.example", env_file)
        _say("OK", ".env created from .env.example")
    return env_file


def ensure_jira_token(env_file: Path, interactive: bool) -> bool:
    if (dotenv_values(env_file).get("JIRA_TOKEN") or "").strip():
        return True
    if not interactive:
        _say("!!", "JIRA_TOKEN is empty in .env - enter it there (or use 'Connect Jira' in the app).")
        return False
    print("  Jira personal access token (Jira > Profile > Personal Access Tokens).")
    token = getpass.getpass("  Paste token (input hidden, Enter = skip): ").strip()
    if not token:
        _say("!!", "No Jira token - add JIRA_TOKEN to .env later.")
        return False
    set_key(str(env_file), "JIRA_TOKEN", token, quote_mode="never")
    os.environ["JIRA_TOKEN"] = token
    _say("OK", "Jira token saved to .env")
    return True


def ensure_node(interactive: bool) -> bool:
    node = shutil.which("node")
    if node and node_supported(_version(_output([node, "--version"]))):
        return True
    verb = "upgrade" if node else "install"
    if interactive and _winget(verb, NODE_WINGET, "Node.js"):
        node = shutil.which("node")
        if node and node_supported(_version(_output([node, "--version"]))):
            _say("OK", "Node.js ready")
            return True
    _say("!!", "Node.js 20.19+/22.12+ is required: https://nodejs.org (then open a new terminal).")
    return False


def ensure_databricks_cli(interactive: bool) -> str | None:
    cli = shutil.which("databricks")
    if not cli and interactive:
        _winget("install", CLI_WINGET, "Databricks CLI")
        cli = shutil.which("databricks")
    if not cli:
        _say("!!", "Databricks CLI missing: https://docs.databricks.com/aws/en/dev-tools/cli/install")
        return None
    version = _version(_output([cli, "--version"]))
    if interactive and version and version < MIN_CLI and _winget("upgrade", CLI_WINGET, "Databricks CLI"):
        cli = shutil.which("databricks") or cli
    return cli


def _profile_exists(name: str) -> bool:
    cfg = Path.home() / ".databrickscfg"
    return cfg.exists() and f"[{name}]" in cfg.read_text(encoding="utf-8", errors="replace").splitlines()


def login_valid(cli: str, profile: str) -> bool:
    try:
        return subprocess.run(  # nosemgrep: dangerous-subprocess-use-audit
            [cli, "auth", "token", "--profile", profile], capture_output=True, timeout=60
        ).returncode == 0
    except (OSError, subprocess.SubprocessError):
        return False


def ensure_databricks_login(env_file: Path, interactive: bool) -> bool:
    """A valid login is needed to read the team AI key (unless AZURE_OPENAI_KEY is set)."""
    cli = ensure_databricks_cli(interactive)
    if not cli:
        return False
    profile = (dotenv_values(env_file).get("DATABRICKS_CONFIG_PROFILE") or "").strip()
    # "DEFAULT" is the .env.example placeholder; only keep it if that profile works
    if not profile or (profile == "DEFAULT" and not login_valid(cli, "DEFAULT")):
        profile = DEFAULT_PROFILE
    if not login_valid(cli, profile):
        if not interactive:
            _say("!!", f"Databricks login expired - run: databricks auth login --profile {profile}")
            return False
        _say("..", f"Databricks login needed (profile '{profile}') - your browser opens ...")
        cmd = [cli, "auth", "login", "--profile", profile]
        if not _profile_exists(profile):
            cmd += ["--host", os.environ.get("DATABRICKS_HOST") or WORKSPACE_HOST]
        subprocess.run(cmd)  # nosemgrep: dangerous-subprocess-use-audit
        if not login_valid(cli, profile):
            _say("!!", f"Databricks login failed - run: databricks auth login --profile {profile}")
            return False
    if dotenv_values(env_file).get("DATABRICKS_CONFIG_PROFILE") != profile:
        set_key(str(env_file), "DATABRICKS_CONFIG_PROFILE", profile, quote_mode="never")
    os.environ["DATABRICKS_CONFIG_PROFILE"] = profile
    _say("OK", f"Databricks login valid (profile '{profile}')")
    return True


def run(root: Path, *, ui: bool = True, interactive: bool | None = None) -> None:
    """Check and prepare the local environment. Never raises for fixable problems."""
    if interactive is None:
        interactive = sys.stdin.isatty()
    print("Checking local setup ...", flush=True)
    env_file = ensure_env_file(root)
    ensure_jira_token(env_file, interactive)
    if ui and not ensure_node(interactive):
        raise SystemExit(1)
    if (dotenv_values(env_file).get("AZURE_OPENAI_KEY") or os.environ.get("AZURE_OPENAI_KEY") or "").strip():
        _say("OK", "Using AZURE_OPENAI_KEY from .env")
    else:
        ensure_databricks_login(env_file, interactive)
