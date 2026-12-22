#!/usr/bin/env python3
"""Free Mail Manager as a headless web app for Docker: same backend and UI as webui.py, in a browser tab
instead of a native window. Useful where running an unsigned Windows exe is not an option (e.g. a managed
PC whose Defender Attack Surface Reduction policy blocks it): the browser only ever talks to "localhost",
Docker does the rest.

Code stays read-only under /app; data (config.yaml, rules.yaml, filters.yaml, backups, reports, the
access token) lives in the volume mounted at FREEMAIL_DATA (default /data) - same split as macapp.py's
Application Support directory, see macapp.prepare_home/repoint.

Env vars:
  FREEMAIL_DATA       data directory (default /data; mount a volume here)
  FREEMAIL_USER        Free address; written into config.yaml on startup if set (first run only needs this
                        once - after that the value already in the mounted config.yaml is used)
  FREEMAIL_PASSWORD    Free password (read directly by freemail.get_password - see also FREEMAIL_PASSWORD_FILE
                        to instead point at a file, e.g. a Docker secret, chmod 600)
  FREEMAIL_PORT        port the server listens on inside the container (default 8765)
  FREEMAIL_TOKEN_FILE  where the access token is kept across restarts (default <data>/token)

    docker compose up          # see docker-compose.yml
"""
from __future__ import annotations

import os
import sys
from pathlib import Path

import macapp
import freemail as fm

BUNDLE = Path(__file__).resolve().parent


def main() -> None:
    data = Path(os.environ.get("FREEMAIL_DATA", "/data"))
    home = macapp.prepare_home(data, bundle=BUNDLE)
    import webui  # imported here: it reads ROOT (code dir) at import time, then repoint() moves it to home
    macapp.repoint(fm, webui, home)

    user = os.environ.get("FREEMAIL_USER")
    if user:
        macapp.write_user(home, user)
    if not macapp.configured_user(home):
        sys.exit(
            "No Free address configured: set FREEMAIL_USER (first run only - it is saved into "
            f"{home / 'config.yaml'}) or mount a config.yaml that already has one."
        )
    if not (os.environ.get("FREEMAIL_PASSWORD") or os.environ.get("FREEMAIL_PASSWORD_FILE")):
        print("[info] no FREEMAIL_PASSWORD / FREEMAIL_PASSWORD_FILE set: enter the password in the UI "
              "on first use - it is then kept in memory only and asked again after a restart", file=sys.stderr)

    os.environ.setdefault("FREEMAIL_BIND", "0.0.0.0")
    sys.argv = [
        "webui.py",
        "--port", os.environ.get("FREEMAIL_PORT", "8765"),
        "--no-browser",
        "--token-file", os.environ.get("FREEMAIL_TOKEN_FILE", str(home / "token")),
    ]
    webui.main()


if __name__ == "__main__":
    main()
