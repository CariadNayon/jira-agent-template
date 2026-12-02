"""Deploy der App mit einem Befehl: uv run deploy

Prüft das Bundle (databricks.yml), lädt den Code hoch und startet die App neu.

Ohne weitere Angaben entsteht eine EIGENE App pro Person (agent-jira-<name>), damit niemand die gemeinsame
T1-App überschreibt. Die T1-App (app_name in databricks.yml) wird nur mit --main deployt.

    uv run deploy                              # eigene App agent-jira-<name>, Profil aus .env
    uv run deploy --with-local-skills          # zusätzlich lokale Skills (.local/skills.json) übernehmen
    uv run deploy --check                      # nur prüfen, nichts hochladen
    uv run deploy --var app_name=agent-test    # eigenen App-Namen festlegen
    uv run deploy --main                       # gemeinsame T1-App (nur App-Verantwortliche)
    uv run deploy --main --target prod         # T1-App in Produktion (GitHub Actions)
    uv run deploy --bind                       # bestehende App gleichen Namens übernehmen (einmalig)
"""
from __future__ import annotations

import argparse
import json
import os
import re
import shutil
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
APP_KEY = "agent_openai_agents_sdk"  # Ressourcen-Schlüssel in databricks.yml
PERSONAL_TARGET = "personal"         # eigener Bundle-Stand für eigene Apps (databricks.yml → targets)
_APP_NAME_MAX = 30


def personal_app_name(email: str) -> str:
    """'nayon.lenz@cariad.technology' -> 'agent-jira-nayon-lenz' (Databricks: a-z, 0-9, '-', höchstens 30 Zeichen)."""
    slug = re.sub(r"[^a-z0-9]+", "-", (email or "").split("@", 1)[0].lower()).strip("-")
    if not slug:
        raise ValueError("Could not derive an app name from the Databricks user.")
    return f"agent-jira-{slug}"[:_APP_NAME_MAX].rstrip("-")


def merge_skills(existing: dict, local: dict, team_names: set[str], limit: int) -> tuple[dict, list[str], list[str]]:
    """Lokale Skills ergänzen, ohne vorhandene zu überschreiben. Liefert (zusammengeführt, neu, übersprungen)."""
    merged, added, skipped = dict(existing), [], []
    for name, skill in local.items():
        if name in team_names:
            skipped.append(f"/{name} (Team-Skill gleichen Namens)")
        elif name in existing:
            same = all(existing[name].get(k) == skill.get(k) for k in ("beschreibung", "anleitung"))
            if not same:
                skipped.append(f"/{name} (in Databricks schon anders vorhanden)")
        elif len(merged) >= limit:
            skipped.append(f"/{name} (Höchstzahl {limit} erreicht)")
        else:
            merged[name] = skill
            added.append(name)
    return merged, added, skipped


def profile_from_env_file() -> str | None:
    env_file = ROOT / ".env"
    if not env_file.exists():
        return None
    for line in env_file.read_text(encoding="utf-8").splitlines():
        key, _, value = line.partition("=")
        if key.strip() == "DATABRICKS_CONFIG_PROFILE" and value.strip():
            return value.strip().strip('"').strip("'")
    return None


def run(cmd: list[str], env: dict) -> subprocess.CompletedProcess:
    print("\n> " + " ".join(cmd), flush=True)
    return subprocess.run(cmd, cwd=ROOT, env=env, text=True)


def current_user(env: dict) -> str:
    info = subprocess.run(["databricks", "current-user", "me", "-o", "json"],
                          cwd=ROOT, env=env, text=True, capture_output=True)
    if info.returncode != 0:
        sys.exit("Databricks-Anmeldung fehlt oder ist abgelaufen: databricks auth login --profile <name>")
    return json.loads(info.stdout).get("userName", "")


def sync_local_skills(profile: str | None, email: str) -> None:
    from databricks.sdk import WorkspaceClient
    from jira_agent.platform.databricks import PersonalSkillStore
    from jira_agent.platform.local import LocalSkillStore
    from jira_agent.skills import MAX_PERSONAL, team_skills

    local = LocalSkillStore().load()
    if not local:
        print("\nKeine lokalen Skills in .local/skills.json gefunden.")
        return
    store = PersonalSkillStore(WorkspaceClient(profile=profile) if profile else WorkspaceClient(), email)
    merged, added, skipped = merge_skills(store.load(), local, set(team_skills()), MAX_PERSONAL)
    if added:
        store.save(merged)
    print(f"\nLokale Skills übernommen: {', '.join('/' + n for n in added) or 'keine neuen'}")
    for item in skipped:
        print(f"  übersprungen: {item}")


def main() -> None:
    p = argparse.ArgumentParser(description="App deployen (eigene App pro Person, T1-App nur mit --main).")
    p.add_argument("--target", help="Bundle-Ziel aus databricks.yml (T1-App: dev/prod, eigene App: personal)")
    p.add_argument("--profile", help="Databricks-CLI-Profil (Standard: DATABRICKS_CONFIG_PROFILE aus .env)")
    p.add_argument("--var", action="append", default=[], metavar="NAME=WERT",
                   help="Variable aus databricks.yml überschreiben (mehrfach möglich)")
    p.add_argument("--main", action="store_true", help="die gemeinsame T1-App aus databricks.yml deployen")
    p.add_argument("--with-local-skills", action="store_true",
                   help="lokale Skills (.local/skills.json) in die persönlichen Skills in Databricks übernehmen")
    p.add_argument("--check", action="store_true", help="nur prüfen (bundle validate)")
    p.add_argument("--bind", action="store_true", help="bestehende App gleichen Namens an das Bundle binden")
    p.add_argument("--no-start", action="store_true", help="nur hochladen, App nicht neu starten")
    args = p.parse_args()

    if not shutil.which("databricks"):
        sys.exit("Databricks CLI fehlt: https://docs.databricks.com/aws/en/dev-tools/cli/install")

    sys.path.insert(0, str(ROOT))
    from jira_agent import BUNDLE

    env = dict(os.environ)
    profile = args.profile or os.environ.get("DATABRICKS_CONFIG_PROFILE") or profile_from_env_file()
    if profile:
        env["DATABRICKS_CONFIG_PROFILE"] = profile
    elif not os.environ.get("DATABRICKS_HOST"):
        print("Hinweis: kein Profil gefunden (.env fehlt) – mit --profile <name> angeben oder 'databricks auth login --profile <name>'.")

    overrides = dict(v.split("=", 1) for v in args.var)
    main_app = BUNDLE.get("app_name", "")
    email = ""
    if args.main:
        if overrides.get("app_name", main_app) != main_app:
            sys.exit("--main deployt immer die T1-App aus databricks.yml; --var app_name passt nicht dazu.")
        target = args.target or "dev"
        if target == PERSONAL_TARGET:
            sys.exit(f"Die T1-App wird nicht mit dem Ziel '{PERSONAL_TARGET}' deployt (dev oder prod).")
    else:
        target = args.target or PERSONAL_TARGET
        if target != PERSONAL_TARGET:
            sys.exit(f"Eigene Apps nutzen immer das Ziel '{PERSONAL_TARGET}'. Für die T1-App: --main.")
        if "app_name" not in overrides or args.with_local_skills:
            email = current_user(env)
        overrides.setdefault("app_name", personal_app_name(email))
        if overrides["app_name"] == main_app:
            sys.exit(f"'{main_app}' ist die gemeinsame T1-App. Eigene Apps brauchen einen anderen Namen; "
                     "die T1-App deployen nur App-Verantwortliche mit --main.")
    app_name = overrides.get("app_name", main_app)
    common = ["--target", target, *[f"--var={k}={v}" for k, v in overrides.items()]]
    kind = "T1-App" if args.main else "eigene App"
    print(f"App: {app_name} ({kind}) | Ziel: {target} | Profil: {profile or '(Standard)'}")

    if run(["databricks", "bundle", "validate", *common], env).returncode != 0:
        sys.exit("Prüfung fehlgeschlagen – siehe Meldung oben. Angemeldet? databricks auth login --profile <name>")
    if args.check:
        print("\nPrüfung OK.")
        return

    if args.bind:
        if run(["databricks", "bundle", "deployment", "bind", APP_KEY, app_name, "--auto-approve", *common],
               env).returncode != 0:
            sys.exit("Binden fehlgeschlagen – siehe Meldung oben.")

    if run(["databricks", "bundle", "deploy", *common], env).returncode != 0:
        sys.exit("Deploy fehlgeschlagen. Bei 'An app with the same name already exists': mit "
                 "--var app_name=<neuer-name> einen anderen Namen wählen oder, wenn es deine eigene App ist, --bind.")

    if not args.no_start:
        if run(["databricks", "bundle", "run", APP_KEY, *common], env).returncode != 0:
            sys.exit(f"Start fehlgeschlagen. Logs: databricks apps logs {app_name}")

    if args.with_local_skills:
        sync_local_skills(profile, email)

    info = subprocess.run(["databricks", "apps", "get", app_name, "-o", "json"],
                          cwd=ROOT, env=env, text=True, capture_output=True)
    url = json.loads(info.stdout).get("url") if info.returncode == 0 else None
    print(f"\nFertig. App: {url or app_name}")
    if not args.main:
        print("Jira-Token in der App unter 'Connect Jira' eintragen. Regeln, Name und Modell im Zahnrad setzen. "
              "Wer die App nutzen darf: Compute → Apps → " + app_name + " → Permissions.")


if __name__ == "__main__":
    main()
