"""winapp.py: data directory, credentials prompt and log fallback (no window, no tkinter dialog, no network)."""
from __future__ import annotations

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
import freemail as fm  # noqa: E402
import winapp  # noqa: E402


def test_data_lives_under_appdata(monkeypatch, tmp_path):
    import importlib
    monkeypatch.setenv("APPDATA", str(tmp_path / "Roaming"))
    importlib.reload(winapp)
    try:
        assert winapp.SUPPORT == tmp_path / "Roaming" / "FreeMail"
    finally:
        monkeypatch.undo()
        importlib.reload(winapp)


def test_shared_helpers_come_from_macapp():
    import macapp
    assert winapp.prepare_home is macapp.prepare_home and winapp.repoint is macapp.repoint
    assert winapp.webmail_login_window is macapp.webmail_login_window and winapp.PORT == macapp.PORT


def test_credentials_prompt_names_the_windows_store(tmp_path, monkeypatch):
    import keyring
    store = {}
    monkeypatch.setattr(keyring, "get_password", lambda s, u: store.get((s, u)))
    monkeypatch.setattr(keyring, "set_password", lambda s, u, p: store.__setitem__((s, u), p))

    class Box:
        def __init__(self, cfg, password=None):
            pass

        def close(self):
            pass

    monkeypatch.setattr(fm, "Mailbox", Box)
    asked = []

    def ask(prompt, default="", hidden=False):
        asked.append(prompt)
        return "me@free.fr" if len(asked) == 1 else "pw"

    assert winapp.ensure_credentials(tmp_path, fm, ask=ask, alert=lambda m: None) == "me@free.fr"
    assert "Gestionnaire d'identifiants Windows" in asked[1] and "Trousseau" not in asked[1]
    assert store == {(fm.KEYRING_SERVICE, "me@free.fr"): "pw"}


def test_windowed_app_without_console_logs_to_a_file(tmp_path, monkeypatch):
    monkeypatch.setattr(sys, "stdout", None)
    monkeypatch.setattr(sys, "stderr", None)
    winapp.log_to_file(tmp_path)
    print("hello")
    print("oops", file=sys.stderr)
    sys.stdout.flush()
    assert (tmp_path / "freemail.log").read_text() == "hello\noops\n"
