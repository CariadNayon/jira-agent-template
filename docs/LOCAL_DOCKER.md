# Run the Jira Agent locally (Windows, macOS, Linux)

## Native start (recommended)

Install [uv](https://docs.astral.sh/uv/). Then:

```sh
uv run start-app --local
```

Before starting, `--local` checks and fixes the setup: it creates `.env`,
asks once for `JIRA_TOKEN` (hidden input, Enter skips), installs or updates
Node.js 22 LTS and the Databricks CLI with `winget` on Windows (elsewhere it
prints install links), and opens the Databricks browser login when needed so
the team AI key can be read. With `AZURE_OPENAI_KEY` in `.env` no Databricks
login is required. Prompts only appear in an interactive terminal.

Open <http://localhost:8000> – the same chat UI as the live app. The `--local`
flag enables an isolated local session: no Databricks Apps sign-in for the
chat UI. Jira uses `JIRA_TOKEN` from `.env` or **Connect Jira** (memory only).
**Disconnect** stops the automatic `.env` connection until the next restart.
Jira changes still require the normal explicit confirmation code.

The app switches automatically between local and Databricks storage:

| | Local | Databricks |
|---|---|---|
| Settings and personal skills | `.local/settings.json`, `.local/skills.json` | personal workspace folder |
| Shared skill catalog | simulated in `.local/catalog.json` (owner `local`) | Unity Catalog table |
| Tables / SQL | hidden | SQL Warehouse with user rights |
| MLflow traces | off | on |

`.local/` is ignored by Git and never contains keys or tokens. The chat
history is kept in memory and disappears when the process stops.
Use `JIRA_AGENT_LOCAL_DIR` to store `.local/` elsewhere.

The first start builds the chat UI (`npm ci` + `npm run build`); later starts
reuse the build while `e2e-chatbot-app-next` is unchanged. Use
`--rebuild-frontend` to force a fresh build.

Going live: `uv run deploy` creates your own app (`agent-jira-<name>`);
`uv run deploy --with-local-skills` also copies your local skills to your
Databricks account (added only, never overwritten). See the README.

**Security:** local mode does not authenticate browser clients. Do not use
port-forwarding, reverse proxies or public tunnels; credentials and Jira
content are sensitive.

Local mode is deliberately opt-in; `uv run start-app` without `--local`
keeps production authentication behavior. The launcher installs/builds the frontend
and starts the Python backend and the Node server. The upstream npm
`start` script uses POSIX-only syntax; this repository starts the Node
entrypoint directly so it also runs on Windows. No `cross-env` needed.

## Docker Desktop (optional)

Install Docker Desktop and ensure Docker is running.

Build the image:

```sh
docker build -t t1-jira-agent:local .
```

Create a local `.env` with the required credentials and endpoints. Do not
commit it to Git. For a minimal local run, a valid Azure model key and Jira
connectivity are still required. Databricks-backed features require the
appropriate Databricks credentials/permissions.

Windows PowerShell / macOS / Linux:

```sh
docker run --rm --name t1-jira-agent -p 127.0.0.1:8000:8000 -p 127.0.0.1:3000:3000 -e JIRA_AGENT_LOCAL_BIND_ALL=1 --env-file .env t1-jira-agent:local
```

Open <http://localhost:8000>. Keep both published ports bound to **127.0.0.1**:
local mode does not authenticate browser users and must not be exposed on a
public network. If your setup uses Databricks CLI profiles,
mount the profile file inside the container or provide the supported
Databricks environment-based authentication variables.

The first container startup downloads the pinned Databricks chat frontend
and installs/builds its Node dependencies. This can take several minutes.
The container requires network access to GitHub, your model endpoint,
Jira and optionally Databricks. Docker packages the application but does
not eliminate those external requirements.

## Troubleshooting

- `npm` not found: install Node.js and reopen your terminal.
- `UnicodeDecodeError` on Windows: update the repository; subprocesses
  use UTF-8 with replacement for undecodable bytes.
- `NODE_ENV is not recognized`: update the repository; the Node server
  is now started directly instead of through the POSIX npm script.
- Port 8000 or 3000 in use: stop the existing process/container.
- `uv run start-app --local --no-ui` starts the API only for troubleshooting.
