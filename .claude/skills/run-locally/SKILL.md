---
name: run-locally
description: "Jira-Agent lokal starten und testen. Verwenden bei: 'lokal starten', 'run locally', 'start server', 'localhost', 'testen', Fehler beim lokalen Start."
---

# Lokal starten und testen

## Tests (immer zuerst)

```bash
uv run pytest tests -q
```

Läuft ohne Databricks, Jira oder Modell (FakeJira/FakeSql aus `jira_agent/testing.py`).

## App starten

```bash
uv run start-app --local
```

Chat unter http://localhost:8000, dieselbe Oberfläche wie die Live-App. Vor dem Start prüft `--local` automatisch: `.env` (wird angelegt), `JIRA_TOKEN` (verdeckte Abfrage, Enter überspringt), Node.js und Databricks CLI (Windows: Installation/Update per `winget`) und den Databricks-Login (öffnet bei Bedarf den Browser, schreibt das Profil in `.env`; entfällt mit `AZURE_OPENAI_KEY` in `.env`). Abfragen gibt es nur in einem echten Terminal – fehlt etwas, den Nutzer den Befehl **selbst** starten lassen. Tokens nie in den Chat.

Lokal liegen Einstellungen, eigene Skills und der simulierte Skill-Katalog in `.local/` (JSON, nicht in Git). Tabellen/SQL sind lokal ausgeblendet, es werden keine Traces an MLflow gesendet, der Chatverlauf hält nur bis zum Neustart. Beim Deploy stellt sich alles automatisch auf Databricks um.

Der erste Start baut die Oberfläche (`npm ci` + `npm run build`, einige Minuten). Danach wird der Build wiederverwendet, solange sich im Ordner `e2e-chatbot-app-next` nichts ändert (Start in ca. 20–30 s). Neu bauen erzwingen: `uv run start-app --local --rebuild-frontend`.

Nur das Backend (zur Fehlersuche): `uv run start-app --local --no-ui`.

Optionen (werden an den Server durchgereicht):

```bash
uv run start-server --reload      # Neustart bei Code-Änderungen
uv run start-server --port 8001   # anderer Port
```

Immer nur **1 Worker** – `--workers` > 1 wird abgelehnt (Sitzungsdaten liegen im Speicher).

## API direkt testen

```bash
curl -X POST http://localhost:8000/invocations -H "Content-Type: application/json" \
  -d '{ "input": [{ "role": "user", "content": "Welche Tabellen sind freigegeben?" }] }'
```

## Probleme

| Problem | Lösung |
|---|---|
| Port belegt | `--port 8001` oder alten Prozess beenden |
| „Jira rejected JIRA_TOKEN from .env“ | Token in `.env` erneuern, Server neu starten |
| „set AZURE_OPENAI_KEY in .env“ | Key in `.env` eintragen oder im Browser „Set AI key“ |
| „Team AI key could not be loaded … Databricks login expired“ | `databricks auth login --profile <profil>`, dann neue Chat-Nachricht (kein Neustart nötig) |
| Anmeldefehler | `uv run start-app --local` im Terminal neu starten (meldet automatisch an) oder `databricks auth login --profile <profil>`; Skill **einrichten** |
| `Module not found` | `uv sync` |
| MLflow-Experiment nicht gefunden (nur `start-app` ohne `--local`) | In `.env` `MLFLOW_TRACKING_URI="databricks://<profil>"` setzen |
| Warnung `exclude-newer = "7 days"` | uv aktualisieren: `uv self update` |

## Weiter

- Neues Tool: Skill **neues-tool**
- Deployen: Skill **deploy**
