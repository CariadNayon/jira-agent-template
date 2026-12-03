---
name: einrichten
description: "Lokale Entwicklungsumgebung für den Jira-Agenten einrichten (.env, Jira-Token, Azure-Key; Databricks nur fürs Deployen). Verwenden bei: erster Start, 'einrichten', 'setup', fehlende .env, Anmeldefehler."
---

# Einrichten

## Lokal: automatisch mit `uv run start-app`

Einzige Voraussetzung: `uv` (https://docs.astral.sh/uv/getting-started/installation/), Version ≥ 0.9.17. Kein Node.js, kein Databricks.

Vor dem Start prüft [scripts/local_preflight.py](../../../scripts/local_preflight.py): `.env` anlegen (aus `.env.example`), verdeckt nach `JIRA_TOKEN` und `AZURE_OPENAI_KEY` fragen (Enter überspringt; beides geht auch später in der App über „Connect Jira“ / „Set AI key“). Der Azure-Key wird nach `az login` automatisch aus dem Key Vault geladen (nur im Speicher, wenn der Nutzer Zugriff hat); sonst einfügen oder in der App auf „Sign in to Azure“ klicken (führt `az login` aus; bei Problemen Kontakt nayon.lenz@cariad.technology). Abfragen gibt es nur in einem echten Terminal – fehlt etwas, den Nutzer den Befehl **selbst** starten oder die Werte **selbst** in `.env` eintragen lassen. Tokens nie in den Chat. Weiter mit Skill **run-locally**.

## Databricks (nur zum Deployen)

1. Databricks CLI installiert? (`databricks --version`, sonst https://docs.databricks.com/aws/en/dev-tools/cli/install bzw. `winget install Databricks.DatabricksCLI`).
2. Anmelden: `databricks auth login --profile <profil> --host <workspace-url>` und `DATABRICKS_CONFIG_PROFILE=<profil>` in `.env` setzen. Prüfen mit `databricks auth profiles` (bei `Valid: NO` erneut anmelden).
3. **Deployen**: Skill **deploy**. `uv run deploy` wählt automatisch den Namen der eigenen App.

Der Nutzer braucht Leserecht auf das Team-Secret aus `databricks.yml` (Ansprechpartner: Nayon Lenz).
