# Jira-Agent – Anleitung für KI-Assistenten

Dieses Repo ist ein **fertiger Jira-Assistent** (OpenAI Agents SDK, FastAPI, Azure OpenAI). Er läuft lokal ohne Databricks und wird mit `uv run deploy` zur Databricks App. Die Nutzer dieses Repos sind meist **keine Entwickler**. Daher:

- Antworte auf **Deutsch**, kurz, in einfachen Worten. Fachbegriffe kurz erklären.
- Arbeite die Aufgabe **selbst** ab (Dateien anlegen, Tests ausführen, deployen) statt Anleitungen zu geben.
- Frage nur nach, wenn eine Entscheidung wirklich beim Nutzer liegt (z. B. bestehende App überschreiben?).
- Baue auf dem Vorhandenen auf. Keine neuen Frameworks, MCP-Server, Datenbanken oder Pakete ohne Rückfrage.

## Aufgabe → Skill

**Vor jeder Aufgabe die passende Skill-Datei lesen** und ihr folgen:

| Der Nutzer will … | Skill |
|---|---|
| Umgebung einrichten, erster Start, Anmeldefehler | `.claude/skills/einrichten/SKILL.md` |
| dass der Agent etwas Neues **kann** (Jira-Aktion, Abfrage, Export …) | `.claude/skills/neues-tool/SKILL.md` |
| lokal starten / testen | `.claude/skills/run-locally/SKILL.md` |
| deployen, App aktualisieren, Logs | `.claude/skills/deploy/SKILL.md` |

Regeln, Name, Modell und Skills ändern Nutzer **ohne Code** über das Zahnrad in der App – darauf hinweisen, wenn das reicht.

Die App-Version steht ausschließlich in `pyproject.toml` unter `project.version` und wird dezent neben dem Agentennamen angezeigt. Bei Änderungen an der Anwendung vor dem Push nach `main` die Version erhöhen: PATCH für Korrekturen, MINOR für neue Funktionen. Keine zweite Versionsnummer im Frontend pflegen.

## Wo was liegt

**Hier wird erweitert:**

Architektur, Tool-Auswahl und Wiederverwendung: `docs/EXTENDING.md`. Standard-Jira-Aktionen sind bereits registriert; vor einer Erweiterung erst `load_tools()` prüfen, keine doppelten Tool-Namen anlegen.

| Datei / Ordner | Inhalt |
|---|---|
| `jira_agent/config.yaml` | Jira-URL, Azure-Endpoint/Deployment, Limits, Standardregeln |
| `databricks.yml` → `variables` | **Einzige** Stelle für App-Name und Secrets (Azure-Key, Token-Schlüssel) – gilt für Deploy und als Laufzeit-Fallback |
| `jira_agent/tools/` | Tools des Agenten – neue Datei = neues Tool (`@tool`). Vorlage: `example_custom_tool.py` |
| `jira_agent/jira_client.py` | Jira-Helfer (`ctx.jira.transition(...)`, `create_issue`, …) |
| `tests/` | Tests; Vorlage für eigene Tools: `test_example_custom_tool.py` |

**Unterbau (nur bei Bedarf ändern):**

| Datei | Inhalt |
|---|---|
| `jira_agent/runtime.py` | baut pro Anfrage den Agenten (Modell, Tools); lädt den System-Prompt aus `jira_agent/prompts/` |
| `jira_agent/prompts/` | **System-Prompt als Textdateien:** `system.md` (Grundregeln, Platzhalter wie `{name}` nicht umbenennen), `jira.md` (Jira-Regeln), `uploads.md` (Datei-Regeln) |
| `jira_agent/adapter.py` | Tools → Agents SDK, erzwingt Bestätigung "ja <CODE>" |
| `jira_agent/llm.py` | Modell-Provider (Azure Team-Key / eigener Key) |
| `jira_agent/web.py`, `static/` | Zahnrad-UI, Anleitung (`/jira/guide`), Downloads |
| `jira_agent/state.py` | Sitzungsdaten im Speicher (Keys, Dateien) |
| `jira_agent/platform/` | Plattform-Adapter: `local` (`.local/`, Nutzer `local`) oder `databricks` (Nutzer-Header, Workspace-Ordner) – automatisch per `on_databricks()` |
| `jira_agent/testing.py` | FakeJira, FakeFiles, `run_tool` für Tests |
| `agent_server/start_server.py` | FastAPI-Server: Chat-UI aus `jira_agent/static/chat/`, `/invocations`, `/health` |
| `agent_server/chat_api.py` | `/api/*` für die Chat-UI (Streaming, Verlauf im Speicher) |
| `scripts/build_ui.py` | `uv run build-ui` – baut die Chat-UI neu (nur bei UI-Änderungen, braucht Node.js) |
| `databricks.yml` (Rest) | Bundle: Ressourcen, Scopes, Umgebungsvariablen der App |
| `scripts/deploy.py` | `uv run deploy` (eigene App pro Person; T1-App nur mit `--main`) |

## Sicherheitsregeln (immer einhalten)

1. Tools, die etwas **ändern**, bekommen `write=True` – nie umgehen oder abschwächen.
2. Lokal nur an `127.0.0.1` binden; den Host-/Origin-Schutz in `agent_server/start_server.py` nicht abschwächen.
3. Keine Tokens, Keys oder Passwörter in Code, Tool-Ergebnissen, Logs, Traces oder `settings.json`. Klartext-Keys liegen nur im Speicher. Optional gemerkte Jira-Tokens werden ausschließlich mit `jira_agent/credentials.py` verschlüsselt im persönlichen Workspace-Ordner abgelegt, mit den Rechten des Nutzers und einem separaten App-Secret. Keine Token-Ablage in Browser-Storage; niemals den Klartext an das Modell zurückgeben.
4. Eingaben prüfen (`JiraClient.check_key`, `check_user`, Regex).
5. Die App läuft mit **genau einem Worker** (Sitzungsdaten im Speicher).
6. Daten werden mit den Rechten des **angemeldeten Nutzers** gelesen, nie mit denen der App.

## Befehle

| Aufgabe | Befehl |
|---|---|
| Tests | `uv run pytest tests -q` |
| Lokal starten (legt `.env` an, fragt Jira-Token und Azure-Key verdeckt ab) | `uv run start-app` |
| Deploy prüfen | `uv run deploy --check` |
| Eigene App deployen | `uv run deploy` (lokale Skills mit: `--with-local-skills`) |
| T1-App deployen (nur App-Verantwortliche, nur auf ausdrücklichen Wunsch) | `uv run deploy --main` |
| Logs | `databricks apps logs <app_name> --profile <profil>` |

Alle `databricks`-Befehle mit dem Profil aus `.env` (`DATABRICKS_CONFIG_PROFILE`) ausführen. Nach jeder Code-Änderung: Tests ausführen; erst bei Grün deployen. Rechte für eigene Apps (Team-Secret) vergibt die Gruppe über Nayon Lenz (nayon.lenz@cariad.technology).
