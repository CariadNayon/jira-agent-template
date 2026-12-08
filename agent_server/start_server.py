"""Webserver der App: FastAPI mit Chat-API, Zahnrad-Endpunkten (/jira/*) und der vorgebauten Chat-Oberfläche.

Läuft lokal und auf Databricks gleich (uv run start-app). Lokal bindet er nur an 127.0.0.1 und
akzeptiert nur Anfragen von dieser Seite; auf Databricks übernimmt die Apps-Anmeldung den Schutz.
"""
# Diagnose zuerst, damit auch Startfehler im Apps-Log landen.
from scripts.app_diagnostics import install_diagnostics  # noqa: E402

install_diagnostics()

import argparse  # noqa: E402
import os  # noqa: E402
import sys  # noqa: E402
from pathlib import Path  # noqa: E402

from dotenv import load_dotenv  # noqa: E402

load_dotenv(dotenv_path=Path(__file__).parent.parent / ".env", override=True)

from agents import Runner, set_default_openai_api  # noqa: E402
from agents.tracing import set_trace_processors  # noqa: E402
from fastapi import FastAPI, HTTPException, Request  # noqa: E402
from fastapi.middleware.trustedhost import TrustedHostMiddleware  # noqa: E402
from fastapi.responses import FileResponse, HTMLResponse, JSONResponse  # noqa: E402

from agent_server.chat_api import router as chat_router  # noqa: E402
from agent_server.execution import prepared_run  # noqa: E402
from agent_server.history import normalize_history_items, public_output_item  # noqa: E402
from jira_agent import CFG, __version__, platform  # noqa: E402
from jira_agent.model_input import make_run_config  # noqa: E402
from jira_agent.web import install as install_jira_web  # noqa: E402

set_default_openai_api("chat_completions")
set_trace_processors([])     # keine Traces an externe Dienste

UI_DIR = Path(__file__).resolve().parent.parent / "jira_agent" / "static" / "chat"
LOCAL_HOSTS = ["localhost", "127.0.0.1"]
_SAFE_METHODS = ("GET", "HEAD", "OPTIONS")


def create_app() -> FastAPI:
    app = FastAPI(title="Jira Agent", docs_url=None, redoc_url=None, openapi_url=None)
    local = not platform.on_databricks()
    if local:
        # Schutz gegen DNS-Rebinding: der lokale Server hat keine Anmeldung.
        app.add_middleware(TrustedHostMiddleware, allowed_hosts=LOCAL_HOSTS)

    @app.middleware("http")
    async def request_guard(request: Request, call_next):
        # CSRF-Schutz: ändernde Anfragen nur als JSON (fremde Seiten können das nicht ohne CORS senden)
        # und lokal nur von derselben Adresse.
        if request.method not in _SAFE_METHODS:
            origin = request.headers.get("origin")
            if local and origin and origin.split("://", 1)[-1] != request.headers.get("host"):
                return JSONResponse({"detail": "Cross-origin requests are blocked."}, status_code=403)
            media = request.headers.get("content-type", "").split(";")[0].strip().lower()
            if not (media == "application/json" or request.url.path == "/jira/api/upload"
                    or (request.method == "DELETE" and not media)):
                return JSONResponse({"detail": "Unsupported content type."}, status_code=415)
        return await call_next(request)

    install_jira_web(app)
    app.include_router(chat_router)

    @app.get("/health")
    async def health():
        return {"status": "ok", "version": __version__, "platform": platform.current().NAME}

    @app.post("/invocations")
    async def invocations(request: Request):
        """Einfacher API-Zugang ohne Oberfläche: {"input": [{"role": "user", "content": "..."}]}."""
        body = await request.json()
        items = body.get("input") if isinstance(body, dict) else None
        if not isinstance(items, list) or not items:
            raise HTTPException(400, 'Expected {"input": [...]}.')
        messages = normalize_history_items([i for i in items if isinstance(i, dict)])
        conversation_id = str((body.get("context") or {}).get("conversation_id") or "")
        async with prepared_run(dict(request.headers), messages, conversation_id) as (agent, context, hooks):
            result = await Runner.run(agent, messages, context=context, hooks=hooks,
                                      run_config=make_run_config(), max_turns=CFG["agent"]["max_turns"])
            hooks.chat_result = result
            return {"output": [public_output_item(item.to_input_item()) for item in result.new_items]}

    def page() -> HTMLResponse:
        index = UI_DIR / "index.html"
        if not index.is_file():
            raise HTTPException(503, "Chat UI missing. Run: uv run build-ui")
        # ui.js, Cache- und CSP-Header ergänzt die Middleware aus jira_agent/web.py.
        return HTMLResponse(index.read_text(encoding="utf-8"))

    @app.get("/")
    async def home():
        return page()

    @app.get("/{path:path}")
    async def static_or_page(path: str):
        root = UI_DIR.resolve()
        candidate = (root / path).resolve()
        if candidate.is_relative_to(root) and candidate.is_file():
            cache = "public, max-age=31536000, immutable" if path.startswith("assets/") else "no-cache"
            return FileResponse(candidate, headers={"Cache-Control": cache})
        if path.startswith(("api/", "jira/", "assets/")):
            raise HTTPException(404, "Not found.")
        return page()       # Routen der Oberfläche, z. B. /chat/<id>

    return app


app = create_app()


def require_single_worker(argv: list[str]) -> None:
    """Keys, Bestätigungscodes und Dateien liegen im Speicher eines Prozesses – mehrere Worker würden sie verlieren."""
    for i, arg in enumerate(argv):
        value = arg.split("=", 1)[1] if arg.startswith("--workers=") else (
            argv[i + 1] if arg == "--workers" and i + 1 < len(argv) else None)
        if value is not None and value.strip() != "1":
            raise SystemExit("Der Jira-Agent hält Sitzungsdaten im Speicher und muss mit genau 1 Worker laufen "
                             f"(--workers {value} is not allowed).")


def bind_host() -> str:
    if platform.on_databricks() or os.environ.get("JIRA_AGENT_LOCAL_BIND_ALL") == "1":
        return "0.0.0.0"
    return "127.0.0.1"


def main(argv: list[str] | None = None) -> None:
    argv = sys.argv[1:] if argv is None else argv
    require_single_worker(argv)
    parser = argparse.ArgumentParser(description="Jira-Agent-Server starten (1 Worker).")
    parser.add_argument("--port", type=int, default=int(os.environ.get("DATABRICKS_APP_PORT") or 8000))
    parser.add_argument("--reload", action="store_true", help="bei Code-Änderungen neu starten")
    parser.add_argument("--workers", default="1", help=argparse.SUPPRESS)
    args = parser.parse_args(argv)
    import uvicorn
    # Lokal soll Strg+C nicht auf offene Browser-/Streaming-Verbindungen warten.
    uvicorn.run("agent_server.start_server:app", host=bind_host(), port=args.port, reload=args.reload,
                workers=1, proxy_headers=platform.on_databricks(),
                timeout_graceful_shutdown=None if platform.on_databricks() else 2)


if __name__ == "__main__":
    main()
