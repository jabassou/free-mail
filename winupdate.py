#!/usr/bin/env python3
"""In-app update of the Windows app.

The release's per-user setup (FreeMail-vX-windows-x64-setup.exe, built with Inno Setup) is downloaded by the app
itself (a browser would add the Mark of the Web that makes SmartScreen warn about an unsigned file) and run
silently. The installer closes the running app, replaces the files and relaunches it (see windows/freemail.iss).
A portable (single-exe) copy has no uninstaller next to it and is not touched: the caller falls back to opening the download.
"""
from __future__ import annotations

import shutil
import subprocess
import sys
import tempfile
import urllib.request
from pathlib import Path

import extras

ALLOWED_PREFIX = f"https://github.com/{extras.UPDATE_REPO}/releases/download/"
SUFFIX = "-setup.exe"
SILENT = ["/VERYSILENT", "/SUPPRESSMSGBOXES", "/NORESTART", "/CLOSEAPPLICATIONS"]


def check_url(url: str) -> str:
    """Only the setup of this project's releases may be run."""
    if not (isinstance(url, str) and url.startswith(ALLOWED_PREFIX) and url.endswith(SUFFIX) and ".." not in url
            and "?" not in url and "#" not in url):
        raise ValueError("URL not allowed")
    return url


def installed_dir() -> Path | None:
    """The folder of the installed app (None for a portable copy or when run from the sources)."""
    if not getattr(sys, "frozen", False):
        return None
    d = Path(sys.executable).resolve().parent
    return d if (d / "unins000.exe").exists() else None


def command(setup: Path) -> list[str]:
    return [str(setup), *SILENT]


def download(url: str, dest: Path, opener=urllib.request.urlopen) -> None:
    with opener(url, timeout=120) as r, open(dest, "wb") as f:
        shutil.copyfileobj(r, f, 1 << 20)


def install(url: str, *, opener=urllib.request.urlopen, popen=subprocess.Popen) -> dict:
    """Download the setup and start it detached. The caller must exit the app right after."""
    check_url(url)
    app = installed_dir()
    if app is None:
        raise RuntimeError("Not running from the installed app (portable copy): download the setup instead")
    work = Path(tempfile.mkdtemp(prefix="freemail-update-"))
    try:
        setup = work / url.rsplit("/", 1)[-1]
        download(url, setup, opener)
        flags = getattr(subprocess, "DETACHED_PROCESS", 0x8) | getattr(subprocess, "CREATE_NEW_PROCESS_GROUP", 0x200)
        popen(command(setup), creationflags=flags, close_fds=True,
              stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    except Exception:
        shutil.rmtree(work, ignore_errors=True)
        raise
    return {"ok": True, "target": str(app)}
