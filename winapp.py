#!/usr/bin/env python3
"""Free Mail Manager as a Windows app: the same Python backend and web UI, in a native window.

webui.py serves the UI on 127.0.0.1 (fixed port, per-run token) and pywebview shows it in Microsoft Edge WebView2
(preinstalled on Windows 11). Data (config, rules, filters, backups, reports) lives in %APPDATA%\\FreeMail and the
Free password in the Windows Credential Manager (keyring). Everything that is not platform specific is shared with
macapp.py (data directory, first-launch credentials, webmail login window).

    python winapp.py                      # run from the sources (pip install -r windows/requirements.txt)
    windows\\build-app.ps1                 # build the .zip and the setup .exe (see windows/build-app.ps1)
"""
from __future__ import annotations

import os
import secrets
import sys
import threading
from pathlib import Path

import macapp
from macapp import PORT, prepare_home, repoint, webmail_login_window  # noqa: F401  (shared, re-exported)

APP_NAME = "Free Mail"
SUPPORT = Path(os.environ.get("APPDATA") or Path.home() / "AppData" / "Roaming") / "FreeMail"
STORE_NAME = "le Gestionnaire d'identifiants Windows"
WEBVIEW2_URL = "https://developer.microsoft.com/microsoft-edge/webview2/"


# --------------------------------------------------------------------------- native dialogs (tkinter, part of Python)
def _root():
    import tkinter as tk  # noqa: PLC0415  (lazy: the module must import on machines without a display)
    root = tk.Tk()
    root.withdraw()
    root.attributes("-topmost", True)
    return root


def ask(prompt: str, default: str = "", hidden: bool = False) -> str | None:
    """Text prompt; None when the user cancelled."""
    from tkinter import simpledialog  # noqa: PLC0415
    root = _root()
    try:
        return simpledialog.askstring(APP_NAME, prompt, initialvalue=default, show="*" if hidden else "", parent=root)
    finally:
        root.destroy()


def alert(message: str) -> None:
    from tkinter import messagebox  # noqa: PLC0415
    root = _root()
    try:
        messagebox.showwarning(APP_NAME, message, parent=root)
    finally:
        root.destroy()


def ensure_credentials(home: Path, fm, ask=ask, alert=alert) -> str | None:
    """First launch: ask for the address and password, test the IMAP login, store the password in the Credential Manager."""
    return macapp.ensure_credentials(home, fm, ask=ask, alert=alert, store=STORE_NAME)


def log_to_file(home: Path) -> None:
    """A windowed (no console) frozen app has no stdout/stderr: keep the diagnostics in a file instead."""
    if sys.stdout is None or sys.stderr is None:
        home.mkdir(parents=True, exist_ok=True)
        f = open(home / "freemail.log", "a", encoding="utf-8", buffering=1)  # noqa: SIM115  (lives as long as the process)
        sys.stdout = sys.stdout or f
        sys.stderr = sys.stderr or f


# --------------------------------------------------------------------------- main
def main() -> int:
    log_to_file(SUPPORT)
    prepare_home(SUPPORT)
    import freemail as fm
    import webui
    repoint(fm, webui, SUPPORT)
    if not ensure_credentials(SUPPORT, fm):
        return 1
    webui.TOKEN = secrets.token_urlsafe(24)
    webui.STATE["winapp"] = True  # enables the in-app update (winupdate) and the webmail login window
    webui.STATE["webmail_window"] = webmail_login_window  # Filters page: sign in to the Zimbra webmail in a window
    try:  # fixed port: the web origin (hence the settings kept in localStorage: theme, sounds...) must not change between launches
        srv = webui.start_server(PORT, imap_session=True, notify="none")
    except OSError:  # busy (e.g. a second instance): fall back to any free port
        srv = webui.start_server(0, imap_session=True, notify="none")
    threading.Thread(target=srv.serve_forever, daemon=True, name="fm-http").start()
    url = f"http://127.0.0.1:{srv.server_address[1]}/?t={webui.TOKEN}"

    import webview
    webview.settings["ALLOW_DOWNLOADS"] = True                # attachments: native save dialog
    webview.settings["OPEN_EXTERNAL_LINKS_IN_BROWSER"] = True  # links in mails open in the default browser
    webview.create_window(APP_NAME, url, width=1280, height=840, min_size=(900, 600))
    try:
        webview.start(gui="edgechromium", private_mode=False, storage_path=str(SUPPORT / "webview"))  # keep localStorage and cookies
    except Exception as e:  # noqa: BLE001  (WebView2 runtime missing or broken)
        print(f"[error] WebView2: {type(e).__name__}: {e}", file=sys.stderr)
        alert(f"Impossible d'ouvrir la fenêtre (Microsoft Edge WebView2 est requis).\n{WEBVIEW2_URL}\n\n{e}")
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
