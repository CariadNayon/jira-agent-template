import subprocess
from pathlib import Path

from dotenv import dotenv_values

from scripts import local_preflight as pf


def _repo(tmp_path: Path, env: str = "") -> Path:
    (tmp_path / ".env.example").write_text("JIRA_TOKEN=\nDATABRICKS_CONFIG_PROFILE=DEFAULT\n", encoding="utf-8")
    if env:
        (tmp_path / ".env").write_text(env, encoding="utf-8")
    return tmp_path


def test_node_versions_follow_vite_requirements():
    assert pf.node_supported((22, 12, 0)) and pf.node_supported((24, 1, 0))
    assert not pf.node_supported((20, 18, 9)) and not pf.node_supported((21, 7, 0)) and not pf.node_supported(None)


def test_non_interactive_start_creates_env_but_never_prompts(tmp_path, monkeypatch):
    monkeypatch.setattr(pf.getpass, "getpass", lambda *_: (_ for _ in ()).throw(AssertionError("prompted")))
    env_file = pf.ensure_env_file(_repo(tmp_path))

    assert env_file.exists()
    assert pf.ensure_jira_token(env_file, interactive=False) is False


class _FakeCli:
    def __init__(self, valid_after_login: bool):
        self.calls: list[list[str]] = []
        self.logged_in = False
        self.valid_after_login = valid_after_login

    def __call__(self, cmd, *args, **kwargs):
        self.calls.append(cmd)
        if cmd[1:3] == ["auth", "login"]:
            self.logged_in = self.valid_after_login
        ok = cmd[1:3] != ["auth", "token"] or self.logged_in
        return subprocess.CompletedProcess(cmd, 0 if ok else 1, stdout="Databricks CLI v0.300.0", stderr="")


def _fake_cli(monkeypatch, tmp_path, valid_after_login=True) -> _FakeCli:
    fake = _FakeCli(valid_after_login)
    monkeypatch.setattr(pf.subprocess, "run", fake)
    monkeypatch.setattr(pf.shutil, "which", lambda name: "databricks" if name == "databricks" else None)
    monkeypatch.setattr(pf.Path, "home", lambda: tmp_path)
    monkeypatch.delenv("DATABRICKS_HOST", raising=False)
    return fake


def test_expired_login_opens_browser_login_and_stores_profile(tmp_path, monkeypatch):
    fake = _fake_cli(monkeypatch, tmp_path)
    env_file = pf.ensure_env_file(_repo(tmp_path, "DATABRICKS_CONFIG_PROFILE=DEFAULT\n"))

    assert pf.ensure_databricks_login(env_file, interactive=True)

    login = next(cmd for cmd in fake.calls if cmd[1:3] == ["auth", "login"])
    assert login == ["databricks", "auth", "login", "--profile", pf.DEFAULT_PROFILE, "--host", pf.WORKSPACE_HOST]
    assert dotenv_values(env_file)["DATABRICKS_CONFIG_PROFILE"] == pf.DEFAULT_PROFILE


def test_expired_login_without_terminal_only_reports(tmp_path, monkeypatch, capsys):
    fake = _fake_cli(monkeypatch, tmp_path)
    env_file = pf.ensure_env_file(_repo(tmp_path, "DATABRICKS_CONFIG_PROFILE=nayon\n"))

    assert pf.ensure_databricks_login(env_file, interactive=False) is False
    assert not any(cmd[1:3] == ["auth", "login"] for cmd in fake.calls)
    assert "databricks auth login --profile nayon" in capsys.readouterr().out
