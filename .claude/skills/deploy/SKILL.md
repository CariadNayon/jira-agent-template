---
name: deploy
description: "Jira-Agent nach Databricks deployen bzw. neu starten. Verwenden bei: 'deploy', 'hochladen', 'veröffentlichen', 'App aktualisieren', 'App already exists', Fehler nach dem Deploy, Logs ansehen."
---

# Deployen

**Standard: eigene App.** `uv run deploy` legt pro Person eine eigene App an (`agent-jira-<name>` aus dem Databricks-Nutzer) bzw. aktualisiert sie. Sie nutzt das Bundle-Ziel `personal`, damit die gemeinsame T1-App (`app_name` in `databricks.yml`) nie überschrieben wird. Die T1-App deployen nur App-Verantwortliche mit `uv run deploy --main` (bzw. `--main --target prod`). **Nie** `--main` vorschlagen, wenn der Nutzer „meine App“ deployen will.

Secret und Warehouse stehen **nur** in `databricks.yml` unter `variables`. Eigener App-Name: `uv run deploy --var app_name=agent-jira-…` (a-z, 0-9, Bindestrich, max. 30 Zeichen).

Optionen: `--profile <name>`, `--with-local-skills`, `--var NAME=WERT`, `--no-start`, `--bind`, `--check`, `--main`, `--target`.

## Ablauf

1. **Profil ermitteln**: `.env` lesen (`DATABRICKS_CONFIG_PROFILE`). Fehlt es → Skill **einrichten** (nur Databricks-Teil).
2. **Anmeldung prüfen**: `databricks auth profiles` – steht beim Profil `Valid: NO`:
   `databricks auth login --profile <profil>` (öffnet den Browser; Nutzer meldet sich an).
3. **Tests**: `uv run pytest tests -q` – nur bei Grün weiter.
4. **Prüfen ohne Upload**: `uv run deploy --check`
5. **Deployen**: `uv run deploy` – lädt hoch, startet die App neu und zeigt am Ende die URL.
   Hat der Nutzer lokal Skills gebaut (`.local/skills.json`), fragen, ob sie mit sollen → `uv run deploy --with-local-skills` (ergänzt nur, überschreibt nichts; gilt für alle Apps des Nutzers).
6. Dem Nutzer sagen: Seite mit **Strg+Shift+R** neu laden; Jira-Token in der App unter „Connect Jira“ eintragen; Regeln/Name/Modell im Zahnrad (lokale Einstellungen werden nicht übertragen); wer die App nutzen darf: **Compute → Apps → <Name> → Permissions**.

## Fehler

| Meldung | Lösung |
|---|---|
| `An app with the same name already exists` | Nutzer fragen: ist es seine eigene App → `uv run deploy --bind`; sonst anderen Namen: `--var app_name=…`. Nie die T1-App binden. |
| `… ist die gemeinsame T1-App` | Eigene App braucht einen anderen Namen; `--var app_name` weglassen oder ändern. |
| `cannot configure default credentials` / Profil ungültig | `databricks auth login --profile <profil>` |
| Secret/Warehouse nicht gefunden oder keine Rechte | Der Nutzer braucht Zugriff auf Secret Scope (MANAGE) und Warehouse (CAN_MANAGE). Das läuft über eine Gruppe – Ansprechpartner: Nayon Lenz (nayon.lenz@cariad.technology). |
| App startet nicht / Fehler im Chat | Logs: `databricks apps logs <app_name> --profile <profil>` |

## GitHub Actions

`.github/workflows/deploy.yml` führt `uv run deploy --main --target prod` aus (T1-App, manuell über den Actions-Tab). Voraussetzungen stehen oben in der Datei.
