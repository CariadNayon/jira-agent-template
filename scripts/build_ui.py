"""Die Chat-Oberfläche EINMAL bauen (nur für Entwickler der Oberfläche, braucht Node.js 20.19+/22.12+).

    uv run build-ui

Holt die getestete Databricks-Chat-UI (FRONTEND_REVISION), wendet die Jira-Anpassungen an
(scripts/frontend_*.py), baut nur den Browser-Teil und legt ihn nach jira_agent/static/chat/.
Das Ergebnis wird committet – Nutzer der App brauchen danach kein Node.js.
"""
from __future__ import annotations

import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
SOURCE = ROOT / "e2e-chatbot-app-next"
TARGET = ROOT / "jira_agent" / "static" / "chat"
REPO = "https://github.com/databricks/app-templates.git"


def fetch_source(dest: Path = SOURCE) -> None:
    from scripts.frontend_source import FRONTEND_REVISION
    if dest.exists():
        return
    print(f"Lade Chat-Oberfläche {FRONTEND_REVISION[:12]} ...", flush=True)
    with tempfile.TemporaryDirectory(prefix="frontend-source-", dir=ROOT) as temporary:
        checkout = Path(temporary) / "app-templates"
        for cmd, cwd in ((["git", "clone", "--filter=blob:none", "--sparse", REPO, str(checkout)], None),
                         (["git", "checkout", "--detach", FRONTEND_REVISION], checkout),
                         (["git", "sparse-checkout", "set", "e2e-chatbot-app-next"], checkout)):
            subprocess.run(cmd, cwd=cwd, check=True, capture_output=True)
        (checkout / "e2e-chatbot-app-next").rename(dest)


def npm(*args: str) -> None:
    exe = shutil.which("npm")
    if not exe:
        sys.exit("Node.js fehlt (nur zum Bauen der Oberfläche nötig): https://nodejs.org")
    print("> npm " + " ".join(args), flush=True)
    subprocess.run([exe, *args], cwd=SOURCE, check=True)


def publish(dist: Path, target: Path = TARGET) -> None:
    if not (dist / "index.html").is_file():
        raise SystemExit(f"Build unvollständig: {dist / 'index.html'} fehlt.")
    if target.exists():
        shutil.rmtree(target)
    shutil.copytree(dist, target)


def main() -> None:
    sys.path.insert(0, str(ROOT))
    from scripts.frontend_source import prepare_frontend
    fetch_source()
    prepare_frontend(SOURCE)
    if not (SOURCE / "node_modules").is_dir() or "--clean" in sys.argv:
        npm("ci")
    npm("run", "build:client")
    publish(SOURCE / "client" / "dist")
    print(f"Fertig: {TARGET.relative_to(ROOT)} (bitte mit committen).")


if __name__ == "__main__":
    main()
