<div align="center">

<img src="web/icons/icon-192.png" width="96" alt="Free Mail icon">

# Free Mail

**A modern mail app for your Free (`@free.fr`) mailbox.**
Read, write and tidy up your mail in a clean, fast app with real notifications.

[![Latest release](https://img.shields.io/github/v/release/jabassou/free-mail?label=latest%20version&style=for-the-badge)](https://github.com/jabassou/free-mail/releases/latest)
&nbsp;
[![Download the APK](https://img.shields.io/badge/Download-Android%20APK-3DDC84?style=for-the-badge&logo=android&logoColor=white)](https://github.com/jabassou/free-mail/releases/latest)
&nbsp;
[![Download for macOS](https://img.shields.io/badge/Download-macOS%20app-000000?style=for-the-badge&logo=apple&logoColor=white)](https://github.com/jabassou/free-mail/releases/latest)
[![Download for Windows](https://img.shields.io/badge/Download-Windows%20app-0078D4?style=for-the-badge&logo=windows11&logoColor=white)](https://github.com/jabassou/free-mail/releases/latest)
&nbsp;
[![Run in Docker](https://img.shields.io/badge/Run%20in-Docker-2496ED?style=for-the-badge&logo=docker&logoColor=white)](#run-in-docker)

<img src="docs/images/desktop.png" alt="Free Mail on a computer: folders, message list and an open email" width="900">

</div>

---

## What it does

<table>
<tr>
<td align="center" width="25%"><img src="docs/images/phone-inbox.png" alt="Inbox" width="200"><br><b>Your inbox</b><br>Search, filters (unread, starred, attachments), swipe to archive or delete.</td>
<td align="center" width="25%"><img src="docs/images/phone-reader.png" alt="Reading an email" width="200"><br><b>Read</b><br>Clean display, attachments, remote images blocked until you allow them.</td>
<td align="center" width="25%"><img src="docs/images/phone-compose.png" alt="Writing an email" width="200"><br><b>Write</b><br>Rich text, attachments, signature, send later, undo send.</td>
<td align="center" width="25%"><img src="docs/images/phone-menu.png" alt="Folders menu" width="200"><br><b>All your folders</b><br>Unread counters for every folder and sub-folder.</td>
</tr>
<tr>
<td align="center"><img src="docs/images/phone-dashboard.png" alt="Dashboard" width="200"><br><b>Dashboard</b><br>Storage used, biggest folders, who fills your inbox.</td>
<td align="center"><img src="docs/images/phone-cleanup.png" alt="Maintenance" width="200"><br><b>One-tap cleanup</b><br>Old newsletters, parcel tracking, notifications. Always previewed first.</td>
<td align="center"><img src="docs/images/phone-settings.png" alt="Settings" width="200"><br><b>Your settings</b><br>Signature, quiet hours, per-folder notifications.</td>
<td align="center"><img src="docs/images/phone-inbox-dark.png" alt="Dark theme" width="200"><br><b>Dark theme</b><br>Follows your phone, or choose it yourself.</td>
</tr>
</table>

**Also included:** a **New** view with the unread mail of every folder in one place · new-mail notifications with *Mark as read* and *Reply* buttons · snooze a mail until later · mail opens in the reading pane without leaving **New** · **Report as phishing** (moves the mail to Spam and creates a server rule) · selectable sounds for received and sent mail · one-click unsubscribe · conversations view · fingerprint / face lock · English and French · works offline with the last mails you read.

**Private by design:** the app talks directly to Free's servers. Your password is stored encrypted on your phone and never sent anywhere else. No account, no ads, no tracking.

---

## Install on macOS

Download `FreeMail-v<version>-macos-<arch>.dmg` from the [latest release](https://github.com/jabassou/free-mail/releases/latest), drag **Free Mail** to Applications and open it. The app is not notarized: the first time, right-click > Open (or `xattr -dr com.apple.quarantine "/Applications/Free Mail.app"`). On first launch it asks for your Free address and password (stored in the macOS Keychain, never in a file).

From the sources: `make app-install` builds the app and copies it to /Applications, `make app-dev` runs it without bundling. Your data (rules, filters, backups, reports) lives in `~/Library/Application Support/FreeMail`. `make start` first fast-forwards to `origin/main` when the tree is clean (`UPDATE=0 make start` to skip).


## Install on Windows

Download `FreeMail-v<version>-windows-x64-setup.exe` from the [latest release](https://github.com/jabassou/free-mail/releases/latest) and run it (per-user install, no administrator rights; Windows 10/11 with Microsoft Edge WebView2, preinstalled on Windows 11). The installer is not code-signed, so SmartScreen may show "unknown publisher" the first time: **More info > Run anyway**. A portable `FreeMail-v<version>-windows-x64-portable.exe` is attached too: a single file, nothing to install, just run it (it unpacks to a temp folder on each launch, so startup is a little slower than the installed app). On first launch the app asks for your Free address and password (stored in the Windows Credential Manager, never in a file); your data lives in `%APPDATA%\FreeMail` and survives updates and uninstalls. The in-app update button downloads and installs the new setup by itself; the portable exe has no auto-update, download a newer one from the releases page instead.

A managed PC's antivirus policy (Defender Attack Surface Reduction and similar) can block an unsigned, freshly built exe outright regardless of format - if that happens, run Free Mail in Docker instead (see below): it needs no exe on the host at all.

## Run in Docker

No install, no exe on the host: `docker compose up -d` (see [`docker-compose.yml`](docker-compose.yml)), then open `http://localhost:8765/?t=<token>` shown by `docker compose logs -f freemail`. Set `FREEMAIL_USER` (and, optionally, `FREEMAIL_PASSWORD`) the first time; after that the saved `config.yaml` in the `freemail-data` volume is reused. This is the same backend and UI as the desktop apps, headless, in a browser tab - see [`dockerapp.py`](dockerapp.py) and the [technical guide](docs/TECHNICAL.md#docker) for every option.

## Install on Android

> Requires **Android 10 or newer** and a **Free mailbox** (`…@free.fr`).
> The app is not on the Play Store: you install it from this page, like any downloaded app.

<table>
<tr>
<td width="70%" valign="top">

**1. Download the app**

On your phone, open the **[latest release](https://github.com/jabassou/free-mail/releases/latest)** (or scan the QR code). Scroll down to **Assets** and tap **`FreeMail-vX.Y.Z.apk`**.

**2. Open the downloaded file**

When the download finishes, tap **Open** (or find the file in *Files → Downloads*).

**3. Allow the installation**

The first time, Android asks to allow apps from this source: tap **Settings**, turn on **Allow from this source**, then go back.
If *Play Protect* shows a warning about an unknown app, tap **More details → Install anyway**.

**4. Install**

Tap **Install**, then **Open**.

</td>
<td width="30%" align="center" valign="top">

<img src="docs/images/qr-latest-release.png" alt="QR code to the latest release" width="180"><br>
<sub>Scan to open the download page</sub>

</td>
</tr>
</table>

### First launch

1. Enter your **Free email address** and its **password**. The app checks them with Free and stores them encrypted on your phone.
2. Allow **notifications**, so you know when new mail arrives.
3. Allow **unrestricted battery** use when asked. Without it, Android may put the app to sleep and notifications arrive late.

That's it: your inbox appears.

---

## Updates

The app checks for new versions by itself (when it starts, then every 30 minutes). When one is out, you get a notification and this window:

<p align="center"><img src="docs/images/phone-update.png" alt="New version available window" width="220"></p>

Tap **Update**, then **Install**. Your mail, settings and password are kept.
You can also check at any time: menu → **Check for updates**.

---

## Questions

<details>
<summary><b>Is it safe to install an app from outside the Play Store?</b></summary>

Every release is built automatically from the public source code on this page and signed with the same key. Android refuses an update signed with another key, so nobody can slip a modified version in place of this one.
</details>

<details>
<summary><b>Notifications arrive late or not at all</b></summary>

Check that notifications are allowed and that battery use is set to **Unrestricted** (Android settings → Apps → Free Mail → Battery). The app's **Diagnostics** screen (menu) shows both.
</details>

<details>
<summary><b>Something does not work</b></summary>

Open menu → **Diagnostics** → **Copy**, then [open an issue](https://github.com/jabassou/free-mail/issues/new) and paste it. It never contains your password, but it can mention mail subjects or addresses: remove anything private before posting.
</details>

<details>
<summary><b>Does it work on a computer?</b></summary>

Yes, the same interface runs on a computer (macOS, Windows or Linux) with Python, or headless in Docker (see [Run in Docker](#run-in-docker)). See the [technical guide](docs/TECHNICAL.md).
</details>

---

<sub>Free Mail is an independent project, not affiliated with Free / Iliad. · [Technical guide](docs/TECHNICAL.md) · [Security](SECURITY.md) · [MIT License](LICENSE)</sub>
