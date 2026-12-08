# Jira Agent

Persönlicher Jira-Assistent, gebaut mit OpenAI Agents SDK, FastAPI und Azure OpenAI. Läuft lokal ohne Databricks und lässt sich mit einem Befehl als Databricks App veröffentlichen.

Die laufende App-Version steht dezent oben links neben dem Agentennamen. Zentrale Quelle ist `project.version` in `pyproject.toml`; sie wird mit jedem Release erhöht und vom Backend an die Oberfläche übergeben.

**Was der Agent kann**
- **Jira** (mit dem persönlichen Token des Nutzers): Tickets suchen, erstellen und bearbeiten; Benutzer, Projekte, Tickettypen und Pflichtfelder ermitteln; Bearbeiter, Status und Priorität setzen; kommentieren, Labels setzen, Tickets verknüpfen und Arbeitszeit buchen. Jede Änderung braucht die Bestätigung „yes <CODE>“, per Button **Approve action** unter der Antwort oder durch Tippen; **Decline** lehnt ab. Optional schaltet der Knopf **Auto-approve** in der Eingabeleiste (neben der Modellwahl) die automatische Bestätigung für die nächsten 5 Aktionen in diesem Browser-Tab ein (standardmäßig aus, die App prüft den Code weiterhin serverseitig).
- **Anhänge**: PNG/JPEG/WebP werden über eindeutige Dateireferenzen als echte Bild-Eingaben an das Modell übergeben. CSV, XLSX/XLSM und Text können gelesen werden. PDF-Text wird seitenweise gelesen; Scan-PDFs werden mit PDFium gerendert und an das Bildmodell übergeben. Tabellen lassen sich über alle eingelesenen Zeilen filtern, gruppieren, berechnen, als Diagramm darstellen und exportieren. Anhänge sind benutzer- und chatbezogen; Bilder benötigen ein bildfähiges Azure-Deployment.
- **Ausgaben**: Diagramme (Balken, Linie, Torte, Streuung) sowie CSV- und Excel-Exporte.
- **Ohne Code anpassbar** über das Zahnrad in der App: Name, Regeln in natürlicher Sprache, Modell, eigene Skills. Das Modell lässt sich auch direkt im Chat-Feld neben der Büroklammer wechseln. Fehlt der Azure-Key, zeigt die App im Kopf den gelben Knopf „Sign in to Azure“ (lokal; das Fenster öffnet sich erst auf Klick, genauso bei „Connect Jira“); klappt das nicht, hilft nayon.lenz@cariad.technology. Die Anleitung steht in der App unter `/jira/guide`.

## Zwei Wege

- **Weg A – nur nutzen:** Die gemeinsame T1-App im Browser öffnen, Jira-Token eintragen, fertig. Regeln, Name, Modell und Skills im Zahnrad.
- **Weg B – selbst weiterentwickeln:** Repo klonen, **lokal** mit derselben Oberfläche wie live bauen und testen, dann als **eigene App** live gehen. Die T1-App bleibt dabei unberührt.

## Lokal entwickeln

Voraussetzung ist nur [uv](https://docs.astral.sh/uv/getting-started/installation/). Kein Node.js, kein Databricks.

```powershell
uv run start-app
```

Beim ersten Start legt der Befehl `.env` an und fragt verdeckt nach `JIRA_TOKEN` und `AZURE_OPENAI_KEY` (der Azure-Key wird nach `az login` automatisch aus dem Key Vault geladen, sofern du Zugriff hast; sonst einfügen) (Enter überspringt; beides geht auch später in der App). Danach **http://127.0.0.1:8000** öffnen: dieselbe Oberfläche wie die Live-App. Der Start dauert wenige Sekunden.

Ob lokal oder auf Databricks, erkennt die App selbst (`jira_agent/platform/`):

| | Lokal | In Databricks |
|---|---|---|
| Anmeldung an der App | keine (Nutzer `local`) | Databricks-Login |
| Jira-Token | `JIRA_TOKEN` aus `.env` oder „Connect Jira“ | „Connect Jira“, optional verschlüsselt gemerkt |
| Azure-Key | `AZURE_OPENAI_KEY` aus `.env` oder „Set AI key“ | App-Secret aus `databricks.yml` |
| Einstellungen, eigene Skills | Dateien in `.local/` | persönlicher Workspace-Ordner |
| Chatverlauf | im Speicher, bis zum Neustart | im Speicher, bis zum Neustart |

`.local/` und `.env` stehen in `.gitignore`. In `.local/` liegen nie Keys oder Tokens. Lokal lauscht die App nur auf `127.0.0.1`; nicht ins Netz stellen. Mehr: [Lokale Entwicklung und Docker](docs/LOCAL_DOCKER.md).

Die Chat-Oberfläche liegt fertig gebaut in `jira_agent/static/chat/`. Nur wer sie selbst ändert, braucht Node.js und `uv run build-ui`.

## Live gehen – eigene App

```powershell
databricks auth login --profile <profil>   # einmalig
uv run deploy                               # legt agent-jira-<dein-name> an bzw. aktualisiert sie
uv run deploy --with-local-skills           # zusätzlich lokale Skills übernehmen
```

`uv run deploy` erzeugt den App-Namen aus deinem Databricks-Nutzer (z. B. `agent-jira-max-muster`) und nutzt einen eigenen Bundle-Stand (`--target personal`). Die gemeinsame T1-App kann so nicht überschrieben werden; sie wird nur mit `uv run deploy --main` deployt. Lokale Skills werden nur ergänzt, nie überschrieben; sie gelten danach für alle deine Apps. Einstellungen setzt du in der App im Zahnrad, den Jira-Token unter „Connect Jira“.

**Rechte:** Für eine eigene App brauchst du Lesezugriff auf das Team-Secret (Azure-Key). Das läuft über eine Gruppe; Ansprechpartner ist Nayon Lenz (nayon.lenz@cariad.technology).

## Mit KI weiterentwickeln (empfohlen)

Repo in VS Code öffnen und Copilot oder Claude in normaler Sprache sagen, was du willst:

| Du sagst … | Die KI … |
|---|---|
| „Richte das Projekt ein.“ | legt `.env` an und startet die App |
| „Ergänze ein Tool für unseren projektspezifischen Jira-Ablauf.“ | schreibt Tool und Test, führt die Tests aus |
| „Starte die App lokal.“ | startet unter http://127.0.0.1:8000 |
| „Deploye die App.“ | prüft, lädt hoch, startet neu und nennt die URL |

Die Regeln für die KI stehen in [AGENTS.md](AGENTS.md), die Abläufe in [.claude/skills/](.claude/skills/).

Die Umsetzung des robusteren Advanced-Unterbaus ist in [IMPLEMENTATION_PLAN.md](docs/IMPLEMENTATION_PLAN.md) beschrieben. Aktueller erster Meilenstein: [Stabilitätsprüfung](docs/STABILITY.md).

## Wiederverwenden und erweitern

Jira ist der Basis-Anwendungsfall. Die Laufzeit, Tool-Registrierung, Bestätigungen und Skills können für eigene Agenten wiederverwendet werden. [Erweiterungsleitfaden](docs/EXTENDING.md): Architektur, Tool-Auswahl über `agent.enabled_tools`, neue Integrationen und Tests.

Beispiele im Chat:
- `/show-ticket ABC-123`, `/search-tickets my open tickets in ABC` und `/edit-ticket ABC-123 change the summary to …` nutzen vorbereitete Abläufe für Anzeigen, Suchen und Bearbeiten. Normale Chat-Anfragen nutzen dieselben Grundregeln.
- „Erstelle ein Testticket im Projekt ABC und weise es mir zu.“ Der Agent klärt Tickettyp und Pflichtfelder, zeigt eine Vorschau und wartet auf `yes CODE`.
- „Welche Statuswechsel sind für ABC-123 möglich?“
- „Ändere die Beschreibung von ABC-123 auf …“
- „Verknüpfe ABC-123 so, dass es ABC-456 blockiert.“
- `/file-analysis` führt durch Dokument- und Tabellenanalysen.
- `/issue-draft` führt durch einen wiederverwendbaren Erstellungsablauf.

Tool-Aufrufe sind standardmäßig eingeklappt; Name und Status bleiben sichtbar. Ein Klick öffnet Parameter und Ergebnis. Die gewöhnliche Ticket-Suche nutzt `jira_search_tickets` mit festen Filtern; `jira_search` bleibt für erweiterte JQL-Abfragen verfügbar.

Jira-Zugangsdaten ausschließlich im Feld **Jira verbinden** oder unter Zahnrad → Zugänge einfügen, niemals als Chatnachricht. Die tatsächlichen Projektberechtigungen gelten weiterhin. Die Integration unterstützt Jira Data Center; Jira Cloud benötigt Anpassungen.

Auf Databricks kann der Jira-Token mit **Remember for my account** optional verschlüsselt pro Databricks-Nutzer gespeichert werden. Nach erneuter Anmeldung wird er wiederhergestellt und gegen Jira geprüft. **Disconnect and forget saved token** entfernt die gespeicherte Kopie und die Sitzungsschlüssel. Einmalige Einrichtung des separaten App-Secrets und die genaue Ablage: [TOKEN_STORAGE.md](docs/TOKEN_STORAGE.md).

Ohne diese Einrichtung kann der **Passwortmanager des Browsers** (Edge/Chrome) den Token speichern und beim nächsten Mal ins Feld einfügen. Dafür sind die Token-Felder normale Anmeldeformulare. Die App selbst legt weiterhin nichts im Browser-Speicher ab.

## Wo was liegt

| Hier änderst du | |
|---|---|
| [jira_agent/config.yaml](jira_agent/config.yaml) | Jira-URL, Azure-Modell, Limits und Standardregeln |
| [databricks.yml](databricks.yml) → `variables` | **einzige** Stelle für App-Name und Secrets (Azure-Key, Token-Schlüssel) |
| [jira_agent/tools/](jira_agent/tools/) | Tools; neue Datei = neues Tool. Vorlage: `example_custom_tool.py` |
| [tests/](tests/) | Tests; Vorlage für eigene Tools: `test_example_custom_tool.py` |

Alles andere ist Unterbau (Übersicht in [AGENTS.md](AGENTS.md)).

## Befehle

Voraussetzung: [uv](https://docs.astral.sh/uv/getting-started/installation/) ≥ 0.9.17. Nur für Deploys: [Databricks CLI](https://docs.databricks.com/aws/en/dev-tools/cli/install). Nur für Änderungen an der Oberfläche: [Node.js](https://nodejs.org) 22.12+.

| Aufgabe | Befehl |
|---|---|
| Tests (ohne Jira oder Databricks) | `uv run pytest tests -q` |
| Stabilitätsfälle wiederholen (offline) | `uv run stability-check --repeat 2` |
| Jira-/Datei-Abnahme (offline) | `uv run agent-evaluate` |
| Optionale Modelltests anzeigen | `uv run agent-evaluate --list` |
| Lokal starten | `uv run start-app` (optional `--port 8001`, `--reload`), danach http://127.0.0.1:8000 |
| Server-Selbsttest | `uv run preflight` |
| Chat-Oberfläche neu bauen (Node.js) | `uv run build-ui`, Ergebnis in `jira_agent/static/chat/` committen |
| Windows / macOS / Docker | [Lokale Startanleitung](docs/LOCAL_DOCKER.md) |
| Deploy prüfen | `uv run deploy --check` |
| Eigene App deployen | `uv run deploy` (optional `--with-local-skills`) |
| T1-App deployen (nur App-Verantwortliche) | `uv run deploy --main` |
| Bestehende eigene App übernehmen | `uv run deploy --bind` |
| Logs | `databricks apps logs <app_name> --profile <profil>` |

`uv run deploy` prüft das Bundle ([databricks.yml](databricks.yml)), lädt den Code hoch und startet die App neu. Die App braucht nur zwei Ressourcen:
- `secret`, wird zur Umgebungsvariable `AZURE_OPENAI_KEY`
- `jira-token-key`, wird zu `JIRA_TOKEN_ENCRYPTION_KEY` (für „Remember for my account“)

Dazu den User-Scope `workspace.workspace` (Einstellungen, Skills und gemerkter Token im persönlichen Workspace-Ordner). Die Werte kommen aus `variables` in `databricks.yml`; ohne `--main` setzt `uv run deploy` den App-Namen automatisch auf deine eigene App (eigener Name: `uv run deploy --var app_name=agent-test`). Ohne Skript geht auch `databricks bundle deploy` und danach `databricks bundle run agent_openai_agents_sdk` – das deployt die T1-App aus `databricks.yml`.

Die GitHub Action [checks.yml](.github/workflows/checks.yml) prüft Änderungen auf `main` automatisch: Python 3.11/3.12, Offline-Abnahme und ein frischer Build der Chat-Oberfläche (`uv run build-ui`). Die manuell gestartete [Deploy-Action](.github/workflows/deploy.yml) führt diese Prüfungen vor `uv run deploy --main --target prod` aus. Reale Modell-, Anmelde- und Berechtigungstests sind separat beschrieben: [Abnahme](docs/ACCEPTANCE.md).

In dieser Installation wird nach einem Push nicht über die GitHub Deploy-Action, sondern über einen Databricks Git-Ordner bzw. Job deployt; der `push`-Trigger in `deploy.yml` bleibt deshalb ausgeschaltet. Ob ein Stand live ist, zeigt die Versionsnummer oben links in der App. Deshalb bei jeder Änderung `project.version` in `pyproject.toml` erhöhen. Auf diesem Weg laufen die Prüfungen aus `checks.yml` nicht vor dem Deploy: vorher lokal `uv run pytest tests -q` ausführen.

## Sicherheit und Betrieb

Gemeinsame Laufzeitoptimierungen und Auswertung langsamer Anfragen: [Performance](docs/PERFORMANCE.md). HTTP-Verbindungen werden wiederverwendet, der Modellkontext richtet sich nach den verfügbaren Fähigkeiten und jeder Lauf protokolliert getrennte Modell-, Tool- und Jira-Zeiten.

- **Bestätigung:** Schreib-Tools (`write=True`) benötigen einen einmaligen Code (10 Minuten gültig), gebunden an Sitzung, Gespräch und Argumente. Wiederholte Aufrufe derselben Bestätigung liefern einen Aktionsbeleg. Bei Verbindungsfehlern wird kein zweiter Agentenlauf automatisch gestartet. Belege liegen nur im Arbeitsspeicher; nach Neustarts ungeklärte Änderungen zuerst in Jira prüfen.
- **Genau 1 Worker:** Klartext-Keys, Bestätigungscodes und erzeugte Dateien liegen im Arbeitsspeicher. `start-server` verweigert `--workers` > 1. Die Sitzung verfällt nach `session.credentials_ttl_hours`; ein optional gemerkter Jira-Token kann anschließend nach Nutzeranmeldung aus der verschlüsselten Ablage wiederhergestellt werden. Azure-Nutzerkeys werden nicht gespeichert.
- **Bilder in der Chat-UI** werden per Content-Security-Policy nur von der App selbst geladen. So können eingeschleuste Markdown-Bilder keine Daten an fremde Server senden.
- **Lokal:** keine Anmeldung; der Server bindet nur an `127.0.0.1`, prüft den Host-Header und akzeptiert ändernde Anfragen nur von der eigenen Seite.

## API

Neben der Chat-Oberfläche gibt es einen einfachen, nicht-streamenden Endpunkt `POST /invocations` (`{"input": [...]}` → `{"output": [...]}`). Auf Databricks braucht er ein Databricks-OAuth-Token (`databricks auth token`), PATs funktionieren nicht.

Lokal: `curl -X POST http://127.0.0.1:8000/invocations -H "Content-Type: application/json" -d '{"input":[{"role":"user","content":"hi"}]}'`

## Probleme

| Problem | Lösung |
|---|---|
| `An app with the same name already exists` | Eigene App mit anderem Namen: `uv run deploy --var app_name=<neuer-name>`; ist es deine eigene App: `uv run deploy --bind` |
| App läuft mit altem Code | `uv run deploy` startet immer neu; danach die Seite mit Strg+Shift+R neu laden |
| `Provider produced inconsistent result after apply` | `databricks apps get <name> -o json` ansehen und Felder wie `budget_policy_id` in `databricks.yml` übernehmen |
| Stream meldet 200, aber Fehler im Inhalt | normal: Fehler beim Streaming kommen im Stream selbst |
| HTTP 302 beim API-Aufruf | OAuth-Token statt PAT verwenden |
| Warnung `exclude-newer = "7 days"` | `uv self update` |
| Meldung `The AI model service is rate-limited (429)` | Azure drosselt Modellanfragen. Ab v0.4.0 werden Anfragen pro Deployment eingereiht und bekannte Wartezeiten gemeinsam beachtet. Der Agents SDK wiederholt nur den abgewiesenen Modellaufruf, höchstens zweimal und innerhalb eines kumulativen Queue-/Cooldown-Budgets von 60 Sekunden. Bereits ausgeführte Tools werden dabei nicht neu gestartet. Unter Settings → Model → Fast → Save zum Template-Standard `gpt-4.1-mini` wechseln; bestehende persönliche Deployment-Auswahlen bleiben sonst erhalten. Auch Mini braucht verfügbares Azure-Kontingent. Bleiben die Fehler: TPM/RPM, andere Verbraucher und Deployment-Kapazität prüfen. Vor einem manuellen neuen Auftrag bereits freigegebene Jira-Änderungen prüfen. |
| Fehler im Chat nachvollziehen | Knopf **Chat log** im Kopf lädt ein Log (`.log`) des Chats herunter: System-Prompt, Nachrichten, Tool-Aufrufe, Ergebnisse, Fehler. Zugangsdaten werden maskiert, Ticket-Inhalt bleibt enthalten – vor dem Teilen prüfen. Nur im Speicher: letzte 10 Chats pro Nutzer, nach Neustart weg. Endpunkt: `GET /jira/api/chatlog?chat_id=` |
| Agent systematisch testen | Knopf **Stress test** im Kopf: Dialog öffnen, Nachrichten einfügen (eine pro Zeile, `#` = Kommentar, `{{CODE}}` = Freigabe-Code des letzten Vorschlags) und starten. Die App sendet sie nacheinander, sobald die vorige Antwort fertig ist, und zeigt den Fortschritt live. Danach **Chat log** laden. Fertige Liste: `docs/STRESSTEST.md`. Läuft nur im Browser-Tab, Auto-approve ist währenddessen aus. |
| Port belegt | `uv run start-app --port 8001` oder die laufende App beenden |
| „No Azure OpenAI key“ | `AZURE_OPENAI_KEY` in `.env` eintragen oder in der App „Set AI key“ |
