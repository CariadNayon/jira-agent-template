from dotenv import dotenv_values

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
