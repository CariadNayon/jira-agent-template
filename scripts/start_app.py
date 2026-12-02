#!/usr/bin/env python3
"""
Start script for running frontend and backend processes concurrently.

Requirements:
1. Not reporting ready until BOTH frontend and backend processes are ready
2. Exiting as soon as EITHER process fails
3. Printing error logs if either process fails

Usage:
    start-app [OPTIONS]

All options are passed through to the backend server (start-server).
See 'uv run start-server --help' for available options.
"""

import argparse
import contextlib
import os
import re
import shutil
import socket
import subprocess
import sys
import tempfile
import threading
from pathlib import Path

# Install crash/hang/exception diagnostics as early as possible so failures in
# this orchestrator (and surfaced from the backend) land in the Apps log stream.
try:
    from scripts.app_diagnostics import install_diagnostics
except ImportError:  # when run outside the scripts package
    from app_diagnostics import install_diagnostics
install_diagnostics()

from dotenv import load_dotenv

# Readiness patterns
BACKEND_READY = [r"Uvicorn running on", r"Application startup complete", r"Started server process"]
FRONTEND_READY = [r"Server is running on http://localhost"]


def executable(name: str) -> str:
    """Find an executable on Windows, macOS or Linux, including .cmd shims."""
    resolved = shutil.which(name)
    if not resolved:
        raise RuntimeError(f"{name} is required to start the app. Install it and restart your terminal.")
    return resolved



def check_port_available(port: int) -> bool:
    """Check if a port is available (nothing is actively listening on it)."""
    try:
        with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as s:
            s.settimeout(1)
            s.connect(("localhost", port))
        return False  # Something is listening
    except (ConnectionRefusedError, OSError):
        return True  # Nothing listening = available


class ProcessManager:
    def __init__(self, port=8000, no_ui=False, local=False, rebuild_frontend=False):
        self.backend_process = None
        self.frontend_process = None
        self.backend_ready = False
        self.frontend_ready = False
        self.failed = threading.Event()
        self.backend_log = None
        self.frontend_log = None
        self.log_files = contextlib.ExitStack()
        self.port = port
        self.no_ui = no_ui
        self.local = local
        self.rebuild_frontend = rebuild_frontend

    def check_ports(self):
        """Check that required ports are available before starting processes."""
        backend_port = self.port

        errors = []
        if not check_port_available(backend_port):
            errors.append(
                f"Port {backend_port} (backend) is already in use.\n"
                f"  Stop the process listening on port {backend_port} and retry."
            )

        if not self.no_ui:
            frontend_port = int(os.environ.get("CHAT_APP_PORT", os.environ.get("PORT", "3000")))

            if backend_port == frontend_port:
                print(
                    f"ERROR: Backend and frontend are both configured to use port {backend_port}."
                )
                print("  Set CHAT_APP_PORT in .env to a different port (e.g., CHAT_APP_PORT=3000).")
                sys.exit(1)

            if not check_port_available(frontend_port):
                port_source = (
                    "CHAT_APP_PORT"
                    if os.environ.get("CHAT_APP_PORT")
                    else "PORT"
                    if os.environ.get("PORT")
                    else "default"
                )
                errors.append(
                    f"Port {frontend_port} (frontend, source: {port_source}) is already in use.\n"
                    f"  Stop the process listening on port {frontend_port} and retry.\n"
                    f"  Or set a different port: CHAT_APP_PORT=<port> in .env"
                )

        if errors:
            print("ERROR: Port(s) already in use:\n")
            for error in errors:
                print(f"  {error}\n")
            sys.exit(1)

    def monitor_process(self, process, name, log_file, patterns):
        is_ready = False
        try:
            for line in iter(process.stdout.readline, ""):
                if not line:
                    break

                line = line.rstrip()
                log_file.write(line + "\n")
                print(f"[{name}] {line}")

                # Check readiness
                if not is_ready and any(re.search(p, line, re.IGNORECASE) for p in patterns):
                    is_ready = True
                    if name == "backend":
                        self.backend_ready = True
                    else:
                        self.frontend_ready = True
                    print(f"✓ {name.capitalize()} is ready!")

                    if self.no_ui and self.backend_ready:
                        print("\n" + "=" * 50)
                        print("✓ Backend is ready! (running without UI)")
                        print(f"✓ API available at http://localhost:{self.port}")
                        print("=" * 50 + "\n")
                    elif self.backend_ready and self.frontend_ready:
                        print("\n" + "=" * 50)
                        print("✓ Both frontend and backend are ready!")
                        print(f"✓ Open the frontend at http://localhost:{self.port}")
                        print("=" * 50 + "\n")

            process.wait()
            if process.returncode != 0:
                self.failed.set()

        except Exception as e:
            print(f"Error monitoring {name}: {e}")
            self.failed.set()

    def clone_frontend_if_needed(self):
        if Path("e2e-chatbot-app-next").exists():
            return True
        from scripts.frontend_source import FRONTEND_REVISION
        print(f"Cloning tested frontend {FRONTEND_REVISION[:12]}...")
        with tempfile.TemporaryDirectory(prefix="frontend-source-",dir=".") as temporary:
            checkout=Path(temporary)/"app-templates"
            try:
                subprocess.run(["git","clone","--filter=blob:none","--sparse",
                                "https://github.com/databricks/app-templates.git",str(checkout)],
                               check=True,capture_output=True)
                subprocess.run(["git","checkout","--detach",FRONTEND_REVISION],cwd=checkout,
                               check=True,capture_output=True)
                subprocess.run(["git","sparse-checkout","set","e2e-chatbot-app-next"],cwd=checkout,
                               check=True,capture_output=True)
                (checkout/"e2e-chatbot-app-next").rename("e2e-chatbot-app-next")
            except subprocess.CalledProcessError:
                print("ERROR: Tested chat frontend could not be downloaded. Check network access to GitHub.")
                return False
        return True

    def start_process(self, cmd, name, log_file, patterns, cwd=None):
        print(f"Starting {name}...")
        # cmd is always an argument list built by this script (never shell=True)
        process = subprocess.Popen(  # nosemgrep: dangerous-subprocess-use-audit
            cmd, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True,
            encoding="utf-8", errors="replace", bufsize=1, cwd=cwd
        )

        thread = threading.Thread(
            target=self.monitor_process, args=(process, name, log_file, patterns), daemon=True
        )
        thread.start()
        return process

    def print_logs(self, log_path):
        print(f"\nLast 50 lines of {log_path}:")
        print("-" * 40)
        try:
            lines = Path(log_path).read_text().splitlines()
            print("\n".join(lines[-50:]))
        except FileNotFoundError:
            print(f"(no {log_path} found)")
        print("-" * 40)

    def cleanup(self):
        print("\n" + "=" * 42)
        print("Shutting down..." if self.no_ui else "Shutting down both processes...")
        print("=" * 42)

        for proc in [self.backend_process, self.frontend_process]:
            if proc:
                try:
                    proc.terminate()
                    proc.wait(timeout=5)
                except (subprocess.TimeoutExpired, Exception):
                    proc.kill()

        self.log_files.close()

    def run(self, backend_args=None):
        load_dotenv(dotenv_path=Path(__file__).parent.parent / ".env", override=True)
        if self.local:
            if os.environ.get("DATABRICKS_APP_NAME") or os.environ.get("DATABRICKS_RUNTIME_VERSION"):
                raise SystemExit("Local mode cannot be used inside Databricks Apps.")
            os.environ["JIRA_AGENT_LOCAL_MODE"] = "1"
            from scripts import local_preflight

            env_path = Path(__file__).parent.parent / ".env"
            local_preflight.run(env_path.parent, ui=not self.no_ui)
            load_dotenv(dotenv_path=env_path, override=True)
            print("Local development mode: Databricks Apps login is disabled (Jira token still required).")
        else:
            # Never inherit local-mode bypass from .env on a normal/hosted startup.
            os.environ.pop("JIRA_AGENT_LOCAL_MODE", None)
        if not os.environ.get("DATABRICKS_APP_NAME"):
            self.check_ports()

        if not self.no_ui:
            if not self.clone_frontend_if_needed():
                print("WARNING: Failed to clone frontend. Continuing with backend only.")
                self.no_ui = True
            else:
                from scripts.frontend_source import prepare_frontend

                prepare_frontend(Path("e2e-chatbot-app-next"))
                # Set API_PROXY environment variable for frontend to connect to backend
                os.environ["API_PROXY"] = f"http://localhost:{self.port}/invocations"

        # Open log files
        self.backend_log = self.log_files.enter_context(
            open("backend.log", "w", buffering=1, encoding="utf-8", errors="replace"))
        if not self.no_ui:
            self.frontend_log = self.log_files.enter_context(
                open("frontend.log", "w", buffering=1, encoding="utf-8", errors="replace")
            )

        try:
            # Build backend command, passing through all arguments
            backend_cmd = ["uv", "run", "start-server"]
            # MLflow AgentServer accepts --port/--workers/--reload, but not
            # --host. agent_server/start_server.py sets the local bind host.
            if backend_args:
                backend_cmd.extend(backend_args)

            # Start backend
            self.backend_process = self.start_process(
                backend_cmd, "backend", self.backend_log, BACKEND_READY
            )

            if not self.no_ui:
                # Setup and start frontend
                from scripts import frontend_cache

                frontend_dir = Path("e2e-chatbot-app-next")
                # npm is a .cmd shim on Windows, which can't be launched by bare
                # name without a shell; resolve its full path (honors PATHEXT) so
                # argument lists work on every platform.
                npm = executable("npm")
                node = executable("node")
                if self.rebuild_frontend:
                    frontend_cache.forget(frontend_dir)
                current = frontend_cache.fingerprints(frontend_dir)
                for args, desc, step in [(["ci"], "ci", "install"), (["run", "build"], "build", "build")]:
                    if not frontend_cache.needs(step, frontend_dir, current):
                        print(f"Skipping npm {desc} (frontend unchanged; --rebuild-frontend forces it).")
                        continue
                    print(f"Running npm {desc}...")
                    result = subprocess.run(  # nosemgrep: dangerous-subprocess-use-audit
                        [npm, *args], cwd=frontend_dir, capture_output=True, text=True,
                        encoding="utf-8", errors="replace"
                    )
                    if result.returncode != 0:
                        frontend_cache.forget(frontend_dir)
                        print(f"npm {desc} failed: {result.stderr}")
                        return 1
                    frontend_cache.mark_done(step, frontend_dir, current)

                # Upstream npm start uses POSIX `NODE_ENV=production node ...`,
                # which fails under Windows cmd.exe. Launch Node directly on every OS.
                os.environ["NODE_ENV"] = "production"
                self.frontend_process = self.start_process(
                    [node, "--env-file-if-exists", "../.env", "dist/index.mjs"],
                    "frontend",
                    self.frontend_log,
                    FRONTEND_READY,
                    cwd=frontend_dir / "server",
                )

                print(
                    f"\nMonitoring processes (Backend PID: {self.backend_process.pid}, Frontend PID: {self.frontend_process.pid})\n"
                )
            else:
                print(f"\nMonitoring backend process (PID: {self.backend_process.pid})\n")

            # Wait for failure
            while not self.failed.wait(timeout=0.1):
                if self.backend_process.poll() is not None:
                    self.failed.set()
                    break
                if (
                    not self.no_ui
                    and self.frontend_process
                    and self.frontend_process.poll() is not None
                ):
                    self.failed.set()
                    break

            # Determine which failed
            if self.no_ui or self.backend_process.poll() is not None:
                failed_name = "backend"
                failed_proc = self.backend_process
            else:
                failed_name = "frontend"
                failed_proc = self.frontend_process
            exit_code = failed_proc.returncode if failed_proc else 1

            print(
                f"\n{'=' * 42}\nERROR: {failed_name} process exited with code {exit_code}\n{'=' * 42}"
            )
            self.print_logs("backend.log")
            if not self.no_ui:
                self.print_logs("frontend.log")
            return exit_code

        except KeyboardInterrupt:
            print("\nInterrupted")
            return 0

        finally:
            self.cleanup()


def main():
    # Windows consoles often use a legacy code page that cannot print the status marks below.
    for stream in (sys.stdout, sys.stderr):
        with contextlib.suppress(AttributeError, ValueError):
            stream.reconfigure(errors="replace")
    parser = argparse.ArgumentParser(
        description="Start agent frontend and backend",
        usage="%(prog)s [OPTIONS]\n\nAll options are passed through to start-server. "
        "Use 'uv run start-server --help' for available options.",
    )
    parser.add_argument(
        "--local",
        action="store_true",
        help="Run a local-only development session without Databricks Apps login",
    )
    parser.add_argument(
        "--no-ui",
        action="store_true",
        help="Run backend only, skip frontend UI",
    )
    parser.add_argument(
        "--rebuild-frontend",
        action="store_true",
        help="Always run npm ci and npm run build, even if the frontend is unchanged",
    )
    args, backend_args = parser.parse_known_args()

    # Extract port from backend_args if specified
    port = 8000
    for i, arg in enumerate(backend_args):
        if arg == "--port" and i + 1 < len(backend_args):
            try:
                port = int(backend_args[i + 1])
            except ValueError:
                pass
            break

    if args.local and any(arg == "--host" or arg.startswith("--host=") for arg in backend_args):
        parser.error("--local manages the bind address; do not pass --host.")
    sys.exit(ProcessManager(port=port, no_ui=args.no_ui, local=args.local,
                            rebuild_frontend=args.rebuild_frontend).run(backend_args))


if __name__ == "__main__":
    main()
