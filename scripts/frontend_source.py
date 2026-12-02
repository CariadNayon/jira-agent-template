"""Die getestete Version der Databricks-Chat-UI und ihre Jira-Anpassungen (nur Browser-Teil)."""
from pathlib import Path

FRONTEND_REVISION = '7aea1f68038e7cfd0d5c89cafd31a42d1ff290b6'


def prepare_frontend(frontend: Path) -> None:
    from scripts.frontend_attachments import ensure_frontend_attachments
    from scripts.frontend_details import ensure_frontend_details
    from scripts.frontend_input import ensure_frontend_input
    from scripts.frontend_markdown import ensure_frontend_markdown
    from scripts.frontend_results import ensure_frontend_results
    ensure_frontend_attachments(frontend)
    ensure_frontend_results(frontend)
    ensure_frontend_details(frontend)
    ensure_frontend_input(frontend)
    ensure_frontend_markdown(frontend)
