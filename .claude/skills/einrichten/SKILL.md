---
name: einrichten
description: "Lokale Entwicklungsumgebung für den Jira-Agenten einrichten (Databricks-Anmeldung, .env, MLflow-Experiment). Verwenden bei: erster Start, 'einrichten', 'setup', fehlende .env, Anmeldefehler."
---

# Einrichten

## Lokal: automatisch mit `uv run start-app --local`

Einzige Voraussetzung: `uv` (https://docs.astral.sh/uv/getting-started/installation/), Version ≥ 0.9.17.

Vor dem Start wird alles geprüft und Fehlendes eingerichtet ([scripts/local_preflight.py](../../../scripts/local_preflight.py)):
`.env` anlegen, verdeckt nach `JIRA_TOKEN` fragen, Node.js und Databricks CLI per `winget` installieren bzw. aktualisieren (Windows), bei abgelaufenem Databricks-Login `databricks auth login` im Browser öffnen und das Profil in `.env` eintragen. Ist `AZURE_OPENAI_KEY` in `.env` gesetzt, entfällt der Databricks-Teil. Der Befehl muss in einem echten Terminal laufen (der Nutzer selbst), sonst werden Probleme nur gemeldet. Weiter mit Skill **run-locally**.

## Databricks (zum Deployen)

Die Anmeldung aus dem lokalen Start reicht. Ohne vorherigen lokalen Start:
1. **Steht `DATABRICKS_CONFIG_PROFILE` in `.env`?** Dann nur die Anmeldung prüfen (`databricks auth profiles`, bei `Valid: NO` → `databricks auth login --profile <profil>`). Fertig.
2. **Sonst**: Nutzer nach dem Workspace fragen (URL, z. B. `https://adb-….azuredatabricks.net`) und einrichten:

```bash
uv run quickstart --host <workspace-url> --skip-lakebase
# oder mit vorhandenem CLI-Profil:
uv run quickstart --profile <profil> --skip-lakebase
```

   Das legt `.env` an, meldet an und erstellt ein MLflow-Experiment für Traces.
   **Nicht** `--app-name` verwenden – `uv run deploy` wählt automatisch den Namen der eigenen App.
3. **Deployen**: Skill **deploy**.

Hinweis: Mit `start-app` läuft alles mit den Rechten des angemeldeten Nutzers; ohne `AZURE_OPENAI_KEY` in `.env` wird der Team-Key aus dem Secret Scope in `databricks.yml` gelesen (der Nutzer braucht dort Leserecht).
