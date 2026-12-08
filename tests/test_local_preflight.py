from dotenv import dotenv_values

from jira_agent import keyvault as kv
from scripts import local_preflight as pf


def _repo(tmp_path, env=""):
    (tmp_path / ".env.example").write_text("JIRA_TOKEN=\nAZURE_OPENAI_KEY=\n", encoding="utf-8")
    if env:
        (tmp_path / ".env").write_text(env, encoding="utf-8")
    return tmp_path


def test_non_interactive_start_creates_env_but_never_prompts(tmp_path, monkeypatch):
    monkeypatch.delenv("JIRA_TOKEN", raising=False)
    monkeypatch.setattr(pf.getpass, "getpass", lambda *_: (_ for _ in ()).throw(AssertionError("prompted")))
    env_file = pf.ensure_env_file(_repo(tmp_path))
    assert env_file.exists()
    assert pf.ensure_value(env_file, "JIRA_TOKEN", interactive=False) is False


def test_missing_key_is_asked_hidden_and_saved_without_echo(tmp_path, monkeypatch, capsys):
    monkeypatch.delenv("AZURE_OPENAI_KEY", raising=False)
    monkeypatch.setattr(pf.getpass, "getpass", lambda *_: "secret-123")
    env_file = pf.ensure_env_file(_repo(tmp_path))
    assert pf.ensure_value(env_file, "AZURE_OPENAI_KEY", interactive=True)
    assert dotenv_values(env_file)["AZURE_OPENAI_KEY"] == "secret-123"
    assert "secret-123" not in capsys.readouterr().out


def _fake_az(monkeypatch, returncode=0, stdout="kv-secret-xyz\n"):
    monkeypatch.setattr(kv.shutil, "which", lambda _: "az.cmd")
    monkeypatch.setattr(kv.subprocess, "run", lambda *a, **k: type("R", (), {"returncode": returncode, "stdout": stdout})())


def _real_root(tmp_path):
    root = _repo(tmp_path)
    (root / "jira_agent").mkdir()
    (root / "jira_agent" / "config.yaml").write_text(
        "llm:\n  key_vault:\n    name: v\n    secret: s\n", encoding="utf-8")
    return root


def test_key_vault_key_sets_env_only_and_never_touches_env_file(tmp_path, monkeypatch, capsys):
    monkeypatch.delenv("AZURE_OPENAI_KEY", raising=False)
    _fake_az(monkeypatch)
    root = _real_root(tmp_path)
    env_file = pf.ensure_env_file(root)
    assert pf.ensure_value(env_file, "AZURE_OPENAI_KEY", interactive=False, root=root)
    assert pf.os.environ["AZURE_OPENAI_KEY"] == "kv-secret-xyz"
    assert not dotenv_values(env_file)["AZURE_OPENAI_KEY"]
    out = capsys.readouterr().out
    assert "Azure Key Vault" in out and "kv-secret-xyz" not in out


def test_key_vault_failure_falls_back_to_prompt(tmp_path, monkeypatch, capsys):
    monkeypatch.delenv("AZURE_OPENAI_KEY", raising=False)
    _fake_az(monkeypatch, returncode=1, stdout="")
    monkeypatch.setattr(pf.getpass, "getpass", lambda *_: "typed")
    root = _real_root(tmp_path)
    env_file = pf.ensure_env_file(root)
    assert pf.ensure_value(env_file, "AZURE_OPENAI_KEY", interactive=True, root=root)
    assert dotenv_values(env_file)["AZURE_OPENAI_KEY"] == "typed"
    assert "Could not load the key from Azure Key Vault" in capsys.readouterr().out


def test_missing_az_cli_does_not_crash(tmp_path, monkeypatch):
    monkeypatch.setattr(kv.shutil, "which", lambda _: None)
    assert pf.key_vault_key(_real_root(tmp_path)) == ""


def test_background_key_does_not_block_start_and_stays_out_of_env_file(tmp_path, monkeypatch):
    monkeypatch.delenv("AZURE_OPENAI_KEY", raising=False)
    monkeypatch.setenv("JIRA_TOKEN", "t")
    monkeypatch.setattr(pf.shutil, "which", lambda _: "az.cmd")
    started = []
    monkeypatch.setattr(pf.threading.Thread, "start", lambda self: started.append(self.name))
    root = _real_root(tmp_path)
    pf.run(root, interactive=False, background_key=True)
    assert started == ["key-vault-key"]
    assert not (dotenv_values(root / ".env").get("AZURE_OPENAI_KEY") or "")
