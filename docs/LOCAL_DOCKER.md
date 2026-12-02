# Run the Jira Agent locally (Windows, macOS, Linux)

## Native start (recommended)

Install [uv](https://docs.astral.sh/uv/). Then:

```sh
uv run start-app
```

The first start creates `.env` and asks (hidden input, Enter skips) for
`JIRA_TOKEN` and `AZURE_OPENAI_KEY`. Prompts only appear in an interactive
terminal; otherwise add the values to `.env` yourself. No Node.js and no
Databricks login are needed.

Open <http://127.0.0.1:8000> – the same chat UI as the live app. Locally there
is no app sign-in (user `local`). Jira uses `JIRA_TOKEN` from `.env` or
**Connect Jira** (memory only). **Disconnect** stops the automatic `.env`
connection until the next restart. Jira changes still require the normal
explicit confirmation code.

The app detects where it runs (`jira_agent/platform/`):

| | Local | Databricks |
|---|---|---|
| App sign-in | none (user `local`) | Databricks login |
| Settings and personal skills | `.local/settings.json`, `.local/skills.json` | personal workspace folder |
| Remembered Jira token | not available | encrypted in the workspace folder |

`.local/` is ignored by Git and never contains keys or tokens. Chat history is
kept in memory and disappears when the process stops. Use
`JIRA_AGENT_LOCAL_DIR` to store `.local/` elsewhere.

Options: `--port 8001`, `--reload` (restart on code changes).

The chat UI is prebuilt in `jira_agent/static/chat/`. Only if you change the UI
itself: install Node.js 22.12+ and run `uv run build-ui`, then commit the result.

Going live: `uv run deploy` creates your own app (`agent-jira-<name>`);
`uv run deploy --with-local-skills` also copies your local skills to your
Databricks account (added only, never overwritten). See the README.

**Security:** local mode does not authenticate browser clients. The server
binds to 127.0.0.1, accepts only `localhost`/`127.0.0.1` host headers and
rejects state-changing requests from other origins. Do not use
port-forwarding, reverse proxies or public tunnels.

## Docker Desktop (optional)

```sh
docker build -t t1-jira-agent:local .
docker run --rm --name t1-jira-agent -p 127.0.0.1:8000:8000 --env-file .env t1-jira-agent:local
```

Open <http://127.0.0.1:8000>. Inside the container the server listens on all
interfaces (`JIRA_AGENT_LOCAL_BIND_ALL=1`), so always publish the port bound to
**127.0.0.1** as shown. Never commit `.env`. The container still needs network
access to Jira and Azure OpenAI.

## Troubleshooting

- Port 8000 in use: `uv run start-app --port 8001` or stop the other process.
- "No Azure OpenAI key": add `AZURE_OPENAI_KEY` to `.env` or use **Set AI key**.
- "Chat UI missing" (503): update the repository or run `uv run build-ui`.
- `UnicodeDecodeError` on Windows: update the repository.
