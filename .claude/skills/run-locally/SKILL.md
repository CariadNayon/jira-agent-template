---
name: run-locally
description: "Jira-Agent lokal starten und testen. Verwenden bei: 'lokal starten', 'run locally', 'start server', 'localhost', 'testen', Fehler beim lokalen Start."
---

# Lokal starten und testen

## Tests (immer zuerst)

```bash
uv run pytest tests -q
```

Läuft ohne Databricks, Jira oder Modell (FakeJira/FakeFiles aus `jira_agent/testing.py`).

## App starten

```bash
uv run start-app
```

Chat unter http://127.0.0.1:8000 – dieselbe Oberfläche wie die Live-App, ohne Node.js und ohne Databricks. Vorher prüft der Start `.env` (wird angelegt) und lädt den Azure-Key nach `az login` automatisch aus dem Key Vault (bei Zugriff; sonst Abfrage) und fragt fehlende `JIRA_TOKEN`/`AZURE_OPENAI_KEY` verdeckt ab (nur in einem echten Terminal; sonst den Nutzer die Werte **selbst** in `.env` eintragen lassen, nie in den Chat).

Lokal liegen Einstellungen und eigene Skills in `.local/` (JSON, nicht in Git); der Chatverlauf hält bis zum Neustart. Auf Databricks stellt sich alles automatisch um (`jira_agent/platform/`).

Optionen:

```bash
uv run start-app --reload      # Neustart bei Code-Änderungen
uv run start-app --port 8001   # anderer Port
uv run preflight               # Server starten, Testanfrage senden, beenden
```

Immer nur **1 Worker** – `--workers` > 1 wird abgelehnt (Sitzungsdaten liegen im Speicher).

Die Chat-Oberfläche liegt fertig in `jira_agent/static/chat/`. Nur bei Änderungen an der Oberfläche selbst: `uv run build-ui` (braucht Node.js 22.12+), Ergebnis committen.

## API direkt testen

```bash
curl -X POST http://127.0.0.1:8000/invocations -H "Content-Type: application/json" \
  -d '{ "input": [{ "role": "user", "content": "Zeig meine offenen Tickets" }] }'
```

## Probleme

| Problem | Lösung |
|---|---|
| Port belegt | `uv run start-app --port 8001` oder alten Prozess beenden |
| „Jira rejected JIRA_TOKEN from .env“ | Token in `.env` erneuern, App neu starten |
| „No Azure OpenAI key“ | Key in `.env` eintragen oder im Browser „Set AI key“ |
| „Chat UI missing“ (503) | `git pull` bzw. `uv run build-ui` |
| `Module not found` | `uv sync` |
| Warnung `exclude-newer = "7 days"` | uv aktualisieren: `uv self update` |

## Weiter

- Neues Tool: Skill **neues-tool**
- Deployen: Skill **deploy**
