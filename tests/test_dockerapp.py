"""dockerapp.py: headless Docker entrypoint (no network, no real server - webui.main is stubbed out)."""
from __future__ import annotations

import os
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
import dockerapp  # noqa: E402
import freemail as fm  # noqa: E402
import macapp  # noqa: E402
import webui  # noqa: E402


@pytest.fixture
def stub_webui_main(monkeypatch):
    """Replace webui.main() with one that just records sys.argv, instead of starting a real server."""
    calls = []
    monkeypatch.setattr(webui, "main", lambda: calls.append(list(sys.argv)))
    return calls


@pytest.fixture(autouse=True)
def clean_env(monkeypatch):
    """main() itself writes FREEMAIL_BIND via os.environ.setdefault: make sure it never leaks to another test."""
    for k in ("FREEMAIL_DATA", "FREEMAIL_USER", "FREEMAIL_PASSWORD", "FREEMAIL_PASSWORD_FILE",
              "FREEMAIL_BIND", "FREEMAIL_PORT", "FREEMAIL_TOKEN_FILE"):
        monkeypatch.delenv(k, raising=False)


def test_writes_the_user_from_env_and_starts_webui(tmp_path, monkeypatch, stub_webui_main):
    monkeypatch.setenv("FREEMAIL_DATA", str(tmp_path))
    monkeypatch.setenv("FREEMAIL_USER", "me@free.fr")

    dockerapp.main()

    assert macapp.configured_user(tmp_path) == "me@free.fr"
    assert webui.ROOT == tmp_path  # repoint() moved the data root out of the code dir
    assert fm.ROOT == tmp_path and fm.OUT == tmp_path / "out" and fm.BACKUPS == tmp_path / "backups"
    assert os.environ["FREEMAIL_BIND"] == "0.0.0.0"  # so the container's published port can reach it
    argv = stub_webui_main[0]
    assert argv[0:2] == ["webui.py", "--port"] and "8765" in argv
    assert "--no-browser" in argv
    assert argv[argv.index("--token-file") + 1] == str(tmp_path / "token")


def test_custom_port_and_token_file_are_passed_through(tmp_path, monkeypatch, stub_webui_main):
    monkeypatch.setenv("FREEMAIL_DATA", str(tmp_path))
    monkeypatch.setenv("FREEMAIL_USER", "me@free.fr")
    monkeypatch.setenv("FREEMAIL_PORT", "9999")
    monkeypatch.setenv("FREEMAIL_TOKEN_FILE", str(tmp_path / "custom-token"))

    dockerapp.main()

    argv = stub_webui_main[0]
    assert argv[argv.index("--port") + 1] == "9999"
    assert argv[argv.index("--token-file") + 1] == str(tmp_path / "custom-token")


def test_an_existing_config_is_reused_without_freemail_user(tmp_path, monkeypatch, stub_webui_main):
    monkeypatch.setenv("FREEMAIL_DATA", str(tmp_path))
    monkeypatch.setenv("FREEMAIL_USER", "me@free.fr")
    dockerapp.main()
    stub_webui_main.clear()

    monkeypatch.delenv("FREEMAIL_USER", raising=False)
    dockerapp.main()  # second start (e.g. container restart): no env var needed this time

    assert len(stub_webui_main) == 1
    assert macapp.configured_user(tmp_path) == "me@free.fr"


def test_exits_when_no_user_is_configured_and_none_is_given(tmp_path, monkeypatch, stub_webui_main):
    monkeypatch.setenv("FREEMAIL_DATA", str(tmp_path))
    monkeypatch.delenv("FREEMAIL_USER", raising=False)

    with pytest.raises(SystemExit):
        dockerapp.main()
    assert not stub_webui_main


def test_an_explicit_freemail_bind_is_not_overridden(tmp_path, monkeypatch, stub_webui_main):
    monkeypatch.setenv("FREEMAIL_DATA", str(tmp_path))
    monkeypatch.setenv("FREEMAIL_USER", "me@free.fr")
    monkeypatch.setenv("FREEMAIL_BIND", "127.0.0.1")

    dockerapp.main()

    assert os.environ["FREEMAIL_BIND"] == "127.0.0.1"
