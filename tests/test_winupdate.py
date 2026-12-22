"""winupdate.py: in-app update of the Windows app (no network, no real installer)."""
from __future__ import annotations

import io
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

import extras  # noqa: E402
import winupdate  # noqa: E402

EXE = "https://github.com/jabassou/free-mail/releases/download/v1.16.0/FreeMail-v1.16.0-windows-x64-setup.exe"


def test_check_url_only_allows_project_setup_assets():
    assert winupdate.check_url(EXE) == EXE
    for bad in ["https://evil.example/FreeMail-setup.exe", EXE.replace("-setup.exe", ".zip"), EXE.replace("-setup.exe", ".exe"),
                EXE.replace("https://", "http://"), "https://github.com/other/repo/releases/download/v1/a-setup.exe",
                EXE.replace("v1.16.0/", "v1.16.0/../"), EXE + "?x=1", "", None]:
        with pytest.raises(ValueError):
            winupdate.check_url(bad)


def test_installed_dir_needs_a_frozen_app_with_an_uninstaller(tmp_path, monkeypatch):
    monkeypatch.setattr(sys, "executable", str(tmp_path / "FreeMail.exe"))
    assert winupdate.installed_dir() is None  # not frozen: run from the sources
    monkeypatch.setattr(sys, "frozen", True, raising=False)
    assert winupdate.installed_dir() is None  # portable copy: no unins000.exe
    (tmp_path / "unins000.exe").write_bytes(b"")
    assert winupdate.installed_dir() == tmp_path.resolve()


def test_install_downloads_the_setup_and_starts_it_silently(tmp_path, monkeypatch):
    monkeypatch.setattr(winupdate, "installed_dir", lambda: tmp_path)
    spawned = []

    def opener(url, timeout=0):
        assert url == EXE
        return io.BytesIO(b"fake setup")

    def popen(cmd, **kw):
        spawned.append((cmd, kw))
        assert Path(cmd[0]).read_bytes() == b"fake setup"  # downloaded before it is started

    r = winupdate.install(EXE, opener=opener, popen=popen)
    cmd, kw = spawned[0]
    assert r == {"ok": True, "target": str(tmp_path)}
    assert Path(cmd[0]).name == "FreeMail-v1.16.0-windows-x64-setup.exe"
    assert cmd[1:] == ["/VERYSILENT", "/SUPPRESSMSGBOXES", "/NORESTART", "/CLOSEAPPLICATIONS"]
    assert kw["creationflags"] & 0x8 and kw["creationflags"] & 0x200  # detached: it must outlive the app


def test_install_refuses_a_portable_copy_and_foreign_urls(monkeypatch):
    monkeypatch.setattr(winupdate, "installed_dir", lambda: None)
    with pytest.raises(RuntimeError):
        winupdate.install(EXE, opener=lambda *a, **k: pytest.fail("must not download"))
    with pytest.raises(ValueError):
        winupdate.install("https://evil.example/x-setup.exe")


def test_a_failed_download_leaves_nothing_behind(tmp_path, monkeypatch):
    monkeypatch.setattr(winupdate, "installed_dir", lambda: tmp_path)
    made = []
    real = winupdate.tempfile.mkdtemp
    monkeypatch.setattr(winupdate.tempfile, "mkdtemp", lambda **k: made.append(real(**k)) or made[-1])

    def broken(url, timeout=0):
        raise OSError("network down")

    with pytest.raises(OSError):
        winupdate.install(EXE, opener=broken, popen=lambda *a, **k: pytest.fail("must not start"))
    assert made and not Path(made[0]).exists()


def test_update_check_picks_the_windows_setup():
    exes = {"FreeMail-v1-windows-x64-setup.exe": "setup"}
    assert extras._pick_exe(exes) == "setup" and extras._pick_exe({}) is None
