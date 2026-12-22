# Free Mail — technical guide

Everything that is not needed to simply install and use the Android app: command-line tool, desktop web UI, Termux mode, building the APK, internals, tests, CI and releases.
For the user guide, see the [README](../README.md).

- [Overview](#overview)
- [Command-line tool](#command-line-tool)
- [Desktop web UI](#desktop-web-ui)
- [Webmail features](#webmail-features)
- [Settings and mail features](#settings-and-mail-features)
- [Android app (APK)](#android-app-apk)
- [Android with Termux (legacy)](#android-with-termux-legacy)
- [Tests](#tests)
- [CI, security and releases](#ci-security-and-releases)

## Overview

| Component | What it is |
|---|---|
| `freemail.py` | CLI: audit, cleanup rules, Zimbra server filters, webmail login |
| `webui.py` | Local HTTP server (stdlib, `127.0.0.1` only, per-run token) serving the UI and the JSON API |
| `mailweb.py` | Mail client backend: IMAP (`imap.free.fr:993`) and SMTP (`smtp.free.fr:465`) |
| `extras.py` | Settings, outbox (undo send / send later), snooze, contacts, quick reply, diagnostics log, update check |
| `web/` | Single-page UI (`index.html`), service worker, icons, vendored Chart.js |
| `android/` | Native app (Kotlin + Chaquopy): runs the same Python backend and shows the UI in a WebView |
| `termux/` | Scripts to run the backend on a phone with Termux |
| `dockerapp.py` | Headless entrypoint for the `Dockerfile`: same backend and UI, no window, data in a mounted volume |

- IMAP/SMTP verify TLS certificates (`FREEMAIL_INSECURE_TLS=1` only for local tests).
- Server filters use Free's Zimbra SOAP/JSON API (`https://zimbra.free.fr/service/soap`). Free does not document it, so run `filters test` first.

## Command-line tool

The password is stored in the OS credential store (`keyring`, service `freemail`: macOS Keychain, Windows Credential Manager), never on disk.
Lookup order: `FREEMAIL_PASSWORD` env var > keyring > `$FREEMAIL_PASSWORD_FILE` or `~/.config/freemail/password`.

### Setup

```bash
python3 -m venv .venv && source .venv/bin/activate
pip install -r requirements.txt
cp config.example.yaml config.yaml   # set user
./freemail.py auth                    # prompts password -> Keychain, tests IMAP login
./freemail.py folders
```

Config overrides: `smtp_host`, `smtp_port`, `webmail_user`, `login_method: auto|http|browser` in `config.yaml`.

### Workflow

```bash
# 1. Read-only audit
./freemail.py report                  # -> out/report-<ts>/summary.md, senders.csv, domains.csv, biggest.csv, stats.json, rules.suggested.yaml
./freemail.py report --since 365 --folder INBOX

# 2. Cleanup (dry-run by default)
cp rules.example.yaml rules.yaml      # or start from out/report-*/rules.suggested.yaml
./freemail.py clean                   # shows counts + samples per rule
./freemail.py clean --only newsletters-old --apply   # confirm prompt, CSV log in out/

# 3. Server-side filters
./freemail.py filters test            # validates SOAP auth on Free
./freemail.py filters pull            # backup current filters -> backups/*.json
cp filters.example.yaml filters.yaml
./freemail.py filters plan            # diff: + add, ~ update, = same, keep, - delete (with --replace)
./freemail.py filters push --apply    # auto-backup before write
./freemail.py filters restore -f backups/filters-before-push-<ts>.json
```

### Safety

- `clean` never expunges outside moved messages: `trash` moves to the Trash folder.
- Each `--apply` writes a CSV log (rule, folder, uid, from, subject, action).
- `filters push` keeps server filters not declared in YAML unless `--replace`.
- Server-side IMAP criteria (from/subject/...) are ASCII-only; use `subject_regex` / `from_regex` for accents.
- If `filters test` fails (auth refused / non-JSON), Free blocks the SOAP API for this account: manage filters in the webmail instead (Preferences > Filters).
- Zimbra folder paths in filters: create one filter in the webmail, run `filters pull` and mirror the `folderPath` format if `fileinto` misbehaves.

### Automatic webmail login

`webmail_login()` opens a Free webmail session the way a browser does, then reuses its cookies for the Zimbra SOAP API:

1. plain HTTP: fetch the login page, fill the form (hidden fields kept), submit, collect `ZM_AUTH_TOKEN`;
2. fallback: headless browser via Playwright (installed Google Chrome, else Playwright Chromium) for JS-built pages.

The password is the Keychain one unless typed in the UI. It tries `user`, then its local part (or `webmail_user`).

```bash
pip install playwright            # optional, only for the browser fallback
./freemail.py login               # test; --method browser --show to watch the browser
./freemail.py filters test        # filters commands now log in by themselves
```

In automatic mode an expired session is reopened transparently. The manual cookie method stays available as a fallback (captcha, 2FA, page changes): paste the full `Cookie` header of a webmail `SearchRequest` (DevTools > Network > filter `soap`).

## Desktop web UI

```bash
source .venv/bin/activate
./webui.py                 # opens http://127.0.0.1:8765/?t=<random token>
```

![Dashboard of the desktop web UI](images/dashboard.png)

- Bound to 127.0.0.1 only, random per-run token (`X-Token` header), Host header check. The Zimbra cookie lives in memory only.
- **Dashboard**: live folder counters + quota, charts from the latest `report` (`out/report-*/stats.json`), one-click report refresh.
- **Maintenance**: newsletters > 60 d, deliveries > 90 d, old notifications, replay server filters on INBOX, empty Trash / Junk (type the confirmation word), prune empty folders (filter/rule targets protected). Always simulate first; apply acts on the simulated UIDs only.
- **Filters**: list / toggle / reorder / edit / delete / replay, shadowing badges, templates (Free spam score `X-ProXaD-SC`, `X-Spam-Flag`, block sender, newsletters, social). New/edited filters are checked for name clash, shadowing, interception, duplicates, missing folder (auto-created), short values and discard, with an IMAP preview. Every change backs up the full list to `backups/`.

## Webmail features

`mailweb.py` turns the web UI into a full mail client:

- folder tree with unread counts, drag & drop messages onto folders
- **New** (top of the folder tree): unread mail of every folder, one collapsible block per folder (3 most recent, "Show N more" expands in place), periods Today / Since last visit / All, per-folder and global "Mark read" with undo; Sent, Drafts, Trash, Spam, the snooze folder and folders muted in Settings are left out (`/api/mail/new`, `/api/mail/new/read`, deep link `#new`). Opening a mail shows it in the right reader pane and keeps the New view (`MB.rfolder` is the mail's real folder, `RF()` is used for every action, "Open folder" still jumps to it). The "Folders" section of the tree can be collapsed (remembered on the device).
- message list: newest first (IMAP SORT), 50 per page with infinite scroll, search (sender/subject/recipient, accents via TEXT), filters (unread, flagged, attachments), multi-select bulk actions
- reader: HTML rendered in a sandboxed iframe (no scripts, strict CSP), remote images blocked until allowed, inline `cid:` images, attachment download, one-click unsubscribe, "Filter" opens the filter wizard
- **Headers** (reader, info button): `GET /api/mail/headers` fetches `BODY.PEEK[HEADER]` (the mail stays unread) and returns all headers plus a summary: spam verdict (`X-ProXaD-SC`, `X-Spam-*`), SPF / DKIM / DMARC from `Authentication-Results` / `Received-SPF`, `From` / `Return-Path` / `Reply-To` and warnings when their domains differ or a check failed
- **One-click antispam** (reader, red shield button): `GET /api/mail/diagnose` (read-only, `BODY.PEEK`) analyses the headers and the links of the body and proposes a `… → Spam` filter built from header conditions only (`From`, `Return-Path`, `Reply-To`, `List-Unsubscribe`), so the filter stays editable in the app. Shared providers (Amazon SES, Gmail, mailing platforms, the user's own domain: `mailweb.SHARED_INFRA`) are never proposed. Body links are listed for information only (the filter editor does not handle body tests). `POST /api/mail/block` re-validates the domains server-side, saves the filter at position 1 and moves the open mail to the Spam folder
- **Report as phishing** (reader): moves the mail to Spam and offers a server rule built from the subject (`phishPattern`, `phishRuleDialog`, via the filters API)
- actions: reply / reply all / forward, star, unread, move, delete (Trash; permanent when already in Trash)
- compose: To/Cc/Bcc chips with autocomplete, attachments (20 MB), sent via `smtp.free.fr:465` (SSL) and copied to Sent
- rich-text editor: bold/italic/underline/strike, color, heading, lists, quote, links (Cmd+K), clear formatting; pasted HTML is sanitized, pasted/dropped files become attachments; mail sent as HTML + plain-text alternative
- server drafts: autosave to the IMAP Drafts folder 4 s after the last change (and on minimize/close); each save APPENDs a new version and expunges the previous one; opening a mail in Drafts reopens it in the editor (recipients incl. Bcc, attachments, reply link via `X-FM-Reply`); sending deletes the draft
- forward keeps the original attachments: they are copied server-side (`include` parts), no re-upload from the browser
- conversations: the list groups messages by `Message-ID` / `In-Reply-To` / `References`; the reader shows the whole thread across the folder, Inbox and Sent (`/api/mail/thread`)
- shortcuts: J/K navigate, C compose, R/A/F reply/all/forward, S star, U unread, V move, # delete, / search, Cmd+Enter send

## Settings and mail features

Server side in `extras.py` (shared by the desktop UI, Termux and the Android app); state is kept in JSON files next to `config.yaml` (`settings.json`, `outbox.json`, `snooze.json`, `update.json`, gitignored).

- **Settings tab**: display name and HTML signature (sanitized, added to new messages, replies and forwards), undo-send delay (0-30 s), quiet hours, per-folder notifications, "instant" folders (IMAP IDLE push, max 5 connections), language, app lock (Android).
- **Undo send / send later**: the mail goes to the local outbox (`/api/mail/schedule`) and `extras.Scheduler` sends it when due. "Undo" cancels it and reopens the composer; draft attachments are copied into the outbox before the draft is deleted. Failed sends retry with backoff (8 attempts). Scheduled mails are listed in Settings (send now / cancel back to Drafts).
- **Snooze**: moves the mail to the `En attente` folder and records its `Message-ID`; at the chosen time it comes back unread to its folder (and notifies).
- **Search in bodies**: "Body" toggle next to the list filters (`body=1`, IMAP `BODY` criterion, slower).
- **Contacts autocomplete**: recipients of the last 800 sent mails and senders of the last 800 inbox mails, ranked, cached 1 h (`/api/mail/contacts`).
- **Phone gestures**: swipe right = archive (or read/unread when there is no Archive folder), left = trash, with 5 s "Undo"; pull down to refresh.
- **Offline mode**: the service worker keeps the last lists, messages and conversations read and serves them when the mailbox is unreachable.
- **Updates**: checks the latest GitHub release of `jabassou/free-mail` (fixed in `extras.UPDATE_REPO`) every 30 min and at app start, with conditional requests (ETag, no API quota used when nothing changed), cached in `update.json`. Each new version is announced once (notification + dialog: Update now / Later / Skip this version). Releases must be signed with the same key and the repository must stay public (unauthenticated GitHub API).
- **Sounds**: selectable sound for received and for sent mail (Settings > Sounds, volume, preview), `localStorage` key `fm-notif`. Sounds are synthesized in the page (PCM events `t`/`s`/`n`, Web Audio with an `<audio>` fallback); received mail adds 1 s of Bluetooth pre-roll.
- **Diagnostics**: own screen in the menu (version, IMAP/webmail/notifier state, Android delivery status, technical log) with Copy / Share.

## macOS app

`macapp.py` runs the same backend as `webui.py` (random port, per-run token) and shows the UI in a native window with pywebview (WKWebView). Code and `web/` stay read-only inside the bundle; data goes to `~/Library/Application Support/FreeMail` (`prepare_home`, `repoint`, same idea as the Android bridge) and the password to the Keychain. The first launch asks for the address and password with native dialogs (osascript) and tests the IMAP login before storing anything.

`macos/build-app.sh` (`make app`) builds `dist-mac/Free Mail.app` with PyInstaller, ad-hoc signs it and packs `FreeMail-v<VERSION>-macos-<arch>.dmg`. The `macos` workflow does the same on a macOS runner for each `v*` tag and attaches the .dmg to the release created by `apk.yml` (it waits for it instead of racing). Without a Developer ID there is no notarization, so a downloaded copy needs right-click > Open once. The in-app update check offers the .dmg of the matching architecture (`extras._pick_dmg`). The app serves the UI on fixed port 8777 (random fallback) so `localStorage` survives restarts; the WebView profile is kept in `~/Library/Application Support/FreeMail/webview`. `make start` runs `self-update` first (fast-forward from `origin/main` only with a clean tree and the right repo; `UPDATE=0` skips). The update button of the app does not go through the browser (which would add the Gatekeeper quarantine flag): `macupdate.py` (`POST /api/update/install`, macOS app only, URL restricted to this repo's release `.dmg`) downloads the image, mounts it, copies the new bundle, and a detached shell waits for the app to exit, swaps the bundle (the old one is put back if it fails), clears extended attributes and relaunches. If the app folder is not writable it falls back to opening the .dmg. Server filters need a Zimbra webmail session, which the bundle cannot get with Playwright or a plain HTTP login (Free's page needs JavaScript): the Filters page button calls `login` with `mode: "window"`, and `macapp.webmail_login_window` opens the webmail in a native window, polls its cookies and returns the `Cookie` header once `ZM_AUTH_TOKEN` is set. Not in the bundle: Playwright (browser login fallback) and background notifications.


## Windows app

`winapp.py` is the Windows counterpart of `macapp.py` and reuses its platform-neutral parts (`prepare_home`, `repoint`, `ensure_credentials`, `webmail_login_window`): same backend, UI on fixed port 8777 (random fallback), shown by pywebview in Microsoft Edge WebView2 (`gui="edgechromium"`; if the runtime is missing the app says so and exits). Code and `web/` stay read-only in the bundle; data goes to `%APPDATA%\FreeMail` (WebView profile in `...\webview`) and the password to the Windows Credential Manager. The first launch asks for the address and password with tkinter dialogs and tests the IMAP login before storing anything. A windowed PyInstaller app has no console, so `log_to_file` keeps stdout/stderr in `%APPDATA%\FreeMail\freemail.log`. The session reports `winapp` and `desktop` (the UI uses `desktop` for the webmail login window and the in-app update).

`windows/build-app.ps1` builds `dist-win\FreeMail.exe` with PyInstaller (`--onefile --noupx`, single file, `windows/make_icon.py` makes the .ico; `--noupx` avoids the extra antivirus false positives UPX-packed executables tend to get), copies it as the portable `FreeMail-v<VERSION>-windows-x64-portable.exe`, and compiles `windows/freemail.iss` (Inno Setup, per-user, no administrator rights) from that same exe into `FreeMail-v<VERSION>-windows-x64-setup.exe`. `--onefile` self-extracts to a temp folder on each launch; `sys._MEIPASS` (see `macapp.BUNDLE`) resolves the same way as the previous one-folder build, so no app code depends on which mode built it. The `windows` workflow runs the same script on a Windows runner for every `v*` tag (and for pull requests that touch the Windows files, without publishing) and attaches both files to the release created by `apk.yml`. There is no Authenticode certificate: SmartScreen warns about a browser download, and an unsigned, low-prevalence exe can be blocked outright by an organization's Defender Attack Surface Reduction policy (rule `01443614-cd74-433a-b99e-2ecdc07bfc25`, "block executables that don't meet a prevalence, age, or trusted list criterion") — that is a policy the device's administrator controls, not something the app or this repo can work around. The in-app update (`winupdate.py`, `POST /api/update/install`, URL restricted to this repo's release `*-setup.exe`) downloads the setup itself (so no Mark of the Web) and runs it silently (`/VERYSILENT /CLOSEAPPLICATIONS`); the installer closes the app, replaces the files and relaunches it (the silent-only `[Run]` entry). A portable copy has no `unins000.exe` next to it, so `install` refuses it and the UI opens the download instead: the portable exe has no auto-update. Uninstalling keeps `%APPDATA%\FreeMail` and the stored password. Not in the bundle: Playwright (browser login fallback) and background notifications.

## Docker

`dockerapp.py` is the headless counterpart of `macapp.py`/`winapp.py`: no window, no credential dialog, same backend and web UI as `webui.py`. It calls `macapp.prepare_home`/`repoint` exactly as the desktop apps do - code stays read-only under `/app` (the image's `WORKDIR`), data (`config.yaml`, `rules.yaml`, `filters.yaml`, backups, reports, the access token) lives in the directory named by `FREEMAIL_DATA` (default `/data`, meant to be a mounted volume). `FREEMAIL_USER`, if set, is written into `config.yaml` on startup (`macapp.write_user`) - set it once, it is then reused from the volume on every restart without the env var. The password has no OS keyring to live in headlessly: set `FREEMAIL_PASSWORD` (read directly by `freemail.get_password`) or `FREEMAIL_PASSWORD_FILE` (e.g. a Docker secret, `chmod 600`), or leave both unset and type it into the web UI once it opens - kept in memory only, asked again after a restart, same as the no-password-stored path the desktop apps already have.

`webui.py`'s server binds `127.0.0.1` by default everywhere (mac/Windows/Android/Termux/plain CLI): the real access control is `_host_ok()`, which 403s any request whose `Host` header isn't `127.0.0.1`/`localhost`, regardless of the bind address. `dockerapp.py` is the only caller that sets `FREEMAIL_BIND=0.0.0.0` (via `os.environ.setdefault`, so an explicit value is never overridden), because a process bound to `127.0.0.1` *inside* a container is not reachable through a published port (`-p 8765:8765` forwards into the container's network namespace, not its loopback). Opening the UI through that published port from the host (Docker Desktop forwards it to the host's own `localhost`) still sends `Host: localhost:8765`, so `_host_ok()` keeps rejecting every other hostname exactly as before - binding wider did not relax "local access only".

The `Dockerfile` installs only `docker/requirements.txt` (PyYAML and requests; no `keyring` - no Secret Service in a minimal container, and the code already falls back cleanly when the import fails - and no Playwright, the optional browser-login fallback, matching the Windows build's `--exclude-module playwright`), copies the code and `web/`, then runs as a non-root user with `/data` as a declared `VOLUME`. `docker-compose.yml` is the quickest way to run it (`docker compose up -d`, `docker compose logs -f freemail` for the URL with the token). The `docker` workflow builds the image and smoke-tests it (served UI, a foreign `Host` header 403s, an un-tokened `/api/*` call 403s) on every pull request that touches these files, and additionally pushes `ghcr.io/jabassou/free-mail:<version>` and `:latest` for every `v*` tag.

This is the way to run Free Mail somewhere an unsigned Windows exe cannot: see the Windows section above for the Attack Surface Reduction policy that can block it on a managed PC regardless of installer vs. portable format - a container never hits that check at all, since nothing Windows-native is being executed.

### Corporate TLS inspection

On a managed network that re-signs outbound HTTPS with its own root CA (a transparent inspection proxy/firewall), the automatic webmail login (`_http_login` in `freemail.py`, used for server filters) can fail with `SSLError ... self-signed certificate in certificate chain`, even though the mailbox credentials and connection are otherwise fine: `requests`/`urllib3` verify against `certifi`'s own bundle, not the host OS's trust store, so they don't know about that root CA even when the OS and browsers already do. Drop the corporate root CA (exported from the OS trust store as Base-64/PEM, `.crt` extension) into `docker/ca-certs/` (gitignored, never built into the published image) before `make docker-build`/`docker build`: the `Dockerfile` runs `update-ca-certificates` and points `REQUESTS_CA_BUNDLE`/`SSL_CERT_FILE` at the resulting system bundle. This only adds a trust anchor the OS and browsers already have - it does not disable certificate verification.

## Android app (APK)

Native Android app (`android/`, Kotlin + Chaquopy): the same Python backend runs inside the app on 127.0.0.1 (random port, per-install token) and the web UI is shown in a WebView. Android 10+ (minSdk 29), targetSdk 35.

### Build

```bash
cd android && ./build-apk.sh            # -> ../FreeMail.apk
./build-apk.sh --install                # + adb install on a phone with USB/Wi-Fi debugging
```

First run downloads the Android SDK + Gradle (~10 min), then ~1 min. Requirements: JDK 17+ (auto: Android Studio's JBR or `brew install --cask temurin@21`), Python 3.10-3.13 for Chaquopy's build step (auto: `brew install python@3.12`). The script syncs `freemail.py`, `mailweb.py`, `webui.py`, `extras.py` and `web/` into the app before compiling.

### Signing

`android/signing/freemail-release.jks` + `keystore.properties` (RSA 4096, 30 years, v2+v3 signatures), gitignored. Back them up outside the repo with `android/signing-backup.sh` (encrypted archive in `~/Documents`; `--github` also loads them into the repository secrets used by CI). An update must be signed with the same key, otherwise Android refuses it and the app has to be uninstalled (local data lost).

### How it works

- `MailService` (foreground service, `specialUse`) keeps the process alive; `webui.Notifier` checks the mailbox every 60 s and posts notifications through `Bridge.notifyMail` (sender, folder, subject, snippet; tap opens the mail; *Mark as read* and inline *Reply* actions). An inexact `AlarmManager` alarm wakes the check every ~5 min (~10 min in Doze). Quiet hours use a silent channel.
- Credentials: checked over IMAP at first launch, stored encrypted with an Android Keystore AES-GCM key.
- Filters (Zimbra): Filters tab -> "Free webmail login" opens the webmail in a WebView, fills the stored credentials, captures the `ZM_AUTH_TOKEN` session and hands it to the backend.
- Updates: `Updater` downloads the APK of the release and hands it to `PackageInstaller`; notification channel `updates`.
- App lock: fingerprint / face / phone PIN (`BiometricPrompt`) when the app is opened, 30 s grace period; the recent-apps preview is hidden while it is on.
- Attachments are saved to Downloads (MediaStore); external links open in the browser; `mailto:` links open the composer; the back button closes the reader / composer.
- Starts at boot (`BootReceiver`); data (reports, backups) lives in the app's private files dir; app backup is disabled.

## Android with Termux (legacy)

Before the APK, the backend ran in Termux: `webui.py` serves the UI on `127.0.0.1:8765`, Chrome installs it as a PWA, and a background watcher raises notifications through Termux:API.

Phone prerequisites (all from F-Droid): Termux, Termux:API, Termux:Boot, Termux:Widget (optional). Open Termux:Boot once, set Termux battery usage to "Unrestricted", allow Termux:API notifications.

1. On the computer: `./termux/bundle.sh` -> `free-mail-termux.zip`; copy it to the phone's Download folder.
2. In Termux:
   ```bash
   termux-setup-storage
   unzip -o ~/storage/downloads/free-mail-termux.zip -d ~/free-mail
   bash ~/free-mail/termux/install.sh
   ```
3. Chrome opens the app: menu -> "Install app" / "Add to Home screen".

`install.sh` installs python/termux-api/curl + pyyaml/requests, stores the password in `~/.config/freemail/password` (chmod 600), tests IMAP, registers `~/.termux/boot/freemail` (auto-start + wake lock) and the `FreeMail` widget, sends a test notification and starts the server.

Server preset: `python webui.py --termux` = `--no-browser --imap-session --notify termux --token-file ~/.config/freemail/token` (`--notify-interval 60` by default, min 20 s). Scripts: `termux/start.sh`, `stop.sh`, `open.sh`; log in `~/.config/freemail/webui.log`. Server filters need the webmail session (Playwright/Chrome), so manage them from a computer.

## Tests

```bash
sudo tests/dovecot.sh start                       # throwaway IMAPS server on 127.0.0.1:1993 (Linux, apt install dovecot-imapd)
pip install -r requirements.txt -r tests/requirements.txt
python -m playwright install chromium
python -m pytest -q
```

- `tests/test_extras.py`: settings sanitizing, quiet hours, outbox, version compare, update check (cache, ETag, announce once, skip, offline) with a fake GitHub API.
- `tests/test_api.py`: the HTTP API against real IMAPS (Dovecot) and SMTPS (aiosmtpd) servers: body search, scheduled send and undo, attachments kept from drafts, snooze round trip, contacts, IDLE push on several folders, muted folders, diagnostics, update status.
- `tests/test_ui.py`: headless Chromium tests (settings, signature, undo toast, phone layout and overflow, update dialog, diagnostics screen, no French left in the English UI).
- `tests/test_static.py` / `tests/test_security.py`: Python compiles, inline JS and service worker parse, every API route called by the UI exists, security checks.

CI installs the test dependencies with hashes: `tests/requirements-ci.txt` is compiled from `tests/requirements-ci.in` (`uv pip compile ... --generate-hashes`, command at the top of the file).

## CI, security and releases

Workflows in `.github/workflows/`:

| Workflow | Trigger | Purpose |
|---|---|---|
| `tests.yml` | push to main / PR | Ubuntu + Dovecot + Python + Playwright test suite |
| `codeql.yml` | push to main / PR / weekly | CodeQL for Python, JavaScript, Kotlin (manual build) and Actions |
| `dependency-review.yml` | PR | Blocks new dependencies with high-severity vulnerabilities |
| `scorecard.yml` | push to main / weekly | OpenSSF Scorecard |
| `apk.yml` | `v*` tag (or manual) | Builds the signed APK and publishes `FreeMail-vX.Y.Z.apk` as a GitHub release |

Repository hardening (`tools/harden-github.sh`): `main` and `dev` only accept pull requests with the required checks green; `v*` tags cannot be deleted or moved; Dependabot (GitHub Actions, pip, Gradle) targets `dev`; actions are pinned by SHA; secret scanning with push protection; private vulnerability reporting (see [SECURITY.md](../SECURITY.md)).

APK signing secrets: `ANDROID_KEYSTORE_B64`, `ANDROID_KEYSTORE_PASSWORD`, `ANDROID_KEY_ALIAS`, `ANDROID_KEY_PASSWORD` (`android/signing-backup.sh --github` sets them with the gh CLI).

### Release flow

1. Feature branch -> PR (squash) into `dev`, including the `VERSION` bump.
2. PR `dev` -> `main` (merge commit). Merge it **by number** once the checks are green.
3. Tag `main` only after checking it is the expected version (the tag is immutable):

```bash
git switch main && git pull
test "$(cat VERSION)" = "X.Y.Z" && git tag vX.Y.Z && git push origin vX.Y.Z
```

The `apk` workflow writes `VERSION` from the tag, builds, signs and publishes the release; installed apps pick it up within 30 minutes.

### README screenshots

The images in `docs/images/` come from a fictional mailbox (`alex.martin@free.fr`, `example.*` senders) on a local Dovecot server, captured with Playwright at phone (393×852) and desktop (1440×900) sizes.

## Pull request titles

PRs into `dev` must be titled `type: description` (optional scope, `!` for a breaking change), in English:
`feat`, `fix`, `perf`, `refactor`, `docs`, `test`, `build`, `ci`, `chore`, `revert`. The `pr-title` check enforces it, and the squash merge keeps the title as the commit subject.
`make release` reads those subjects to pick the version bump: `feat` gives a minor, `!` or `BREAKING` a major, anything else a patch. Dependabot PRs are titled `chore(deps): …` / `ci(deps): …` (see `.github/dependabot.yml`).

## Releasing

Run `make release` from `dev`: it lists the commits since `main`, suggests the bump from their titles (see above) and starts the `release` workflow. Approve the `release` deployment on GitHub when asked. The workflow bumps `VERSION` on `dev`, merges `dev` into `main`, tags `vX.Y.Z` and waits for the signed APK. `make release-manual V=X.Y.Z` runs the same steps by hand.
