"""App starten – lokal und auf Databricks derselbe Befehl:

    uv run start-app            # lokal: http://127.0.0.1:8000 (Databricks wird automatisch erkannt)
    uv run start-app --port 8001
    uv run start-app --reload   # bei Code-Änderungen neu starten (zum Weiterentwickeln empfohlen)
    uv run start-app --no-browser

Lokal prüft der Start vorher .env, JIRA_TOKEN und AZURE_OPENAI_KEY (fehlende Werte werden verdeckt abgefragt).
"""
from __future__ import annotations

import argparse
import contextlib
import os
import socket
import sys
import threading
import time
import webbrowser
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent


def port_free(port: int) -> bool:
    with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as s:
        s.settimeout(1)
        return s.connect_ex(("127.0.0.1", port)) != 0


def open_browser_when_ready(port: int, timeout: float = 90) -> None:
    """Öffnet die App im Browser, sobald der Server antwortet (im Hintergrund)."""
    def wait_and_open() -> None:
        deadline = time.monotonic() + timeout
        while time.monotonic() < deadline:
            if not port_free(port):
                with contextlib.suppress(Exception):
                    webbrowser.open(f"http://127.0.0.1:{port}")
                return
            time.sleep(0.5)
    threading.Thread(target=wait_and_open, daemon=True).start()


def main(argv: list[str] | None = None) -> None:
    for stream in (sys.stdout, sys.stderr):      # alte Windows-Codepages
        with contextlib.suppress(AttributeError, ValueError):
            stream.reconfigure(errors="replace")
    argv = sys.argv[1:] if argv is None else argv
    parser = argparse.ArgumentParser(description="Jira-Agent starten (lokal oder auf Databricks).")
    parser.add_argument("--local", action="store_true", help=argparse.SUPPRESS)   # früher nötig, jetzt automatisch
    parser.add_argument("--port", type=int)
    parser.add_argument("--reload", action="store_true", help="bei Code-Änderungen neu starten")
    parser.add_argument("--no-browser", action="store_true", help="Browser nicht automatisch öffnen")
    parser.add_argument("--workers", default="1", help=argparse.SUPPRESS)
    args = parser.parse_args(argv)

    from dotenv import dotenv_values
    from jira_agent.platform import on_databricks
    from agent_server.start_server import main as serve, require_single_worker

    require_single_worker(argv)
    server_args = (["--port", str(args.port)] if args.port else []) + (["--reload"] if args.reload else [])
    if on_databricks():
        serve(server_args)
        return
    from scripts import local_preflight
    local_preflight.run(ROOT, background_key=True)
    for name, value in dotenv_values(ROOT / ".env").items():   # leere Zeilen dürfen den Key-Vault-Key nicht löschen
        if value:
            os.environ[name] = value
    port = args.port or 8000
    if not port_free(port):
        sys.exit(f"Port {port} ist belegt – läuft die App schon? Sonst: uv run start-app --port {port + 1}")
    print(f"\nJira-Agent: http://127.0.0.1:{port}  (beenden mit Strg+C)\n", flush=True)
    if not args.no_browser:
        open_browser_when_ready(port)
    serve(server_args)


if __name__ == "__main__":
    main()
