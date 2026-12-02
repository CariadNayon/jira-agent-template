# Optional reproducible local runtime (Windows/macOS/Linux via Docker Desktop). No Node.js needed:
# the chat UI is prebuilt in jira_agent/static/chat/.
FROM python:3.12-slim-bookworm
RUN pip install --no-cache-dir "uv>=0.9.17"
WORKDIR /app
COPY . .
RUN uv sync --no-dev
ENV PYTHONUTF8=1 PYTHONIOENCODING=utf-8 PYTHONUNBUFFERED=1 JIRA_AGENT_LOCAL_BIND_ALL=1
EXPOSE 8000
CMD ["uv", "run", "--no-dev", "start-app"]
