"""Paket D.5 — unit-test the autostart adapters' rendering and dispatch.

Actual ``launchctl``/``systemctl`` invocations are not exercised here —
they require root-level OS state that pytest shouldn't touch. Those
code paths are covered by the manual install/uninstall CLI test.
"""

from __future__ import annotations

import sys
from pathlib import Path

import pytest

from episeen.daemon import autostart
from episeen.daemon.autostart import (
    LABEL,
    AutostartUnavailableError,
    LaunchdAdapter,
    SystemdUserAdapter,
    get_adapter,
)


@pytest.fixture(autouse=True)
def sandbox(tmp_path: Path, monkeypatch: pytest.MonkeyPatch):
    monkeypatch.setenv("EPISEEN_HOME", str(tmp_path))
    monkeypatch.setenv("HOME", str(tmp_path))  # adapters use Path.home()
    yield


# --- LaunchD ----------------------------------------------------------


def test_launchd_unit_path_under_library() -> None:
    path = LaunchdAdapter().unit_path()
    assert path.parts[-3:] == ("Library", "LaunchAgents", f"{LABEL}.plist")


def test_launchd_render_includes_core_elements() -> None:
    plist = LaunchdAdapter().render()
    assert '<?xml version="1.0"' in plist
    assert f"<string>{LABEL}</string>" in plist
    assert "<string>episeen</string>" in plist
    assert "<string>daemon</string>" in plist
    assert "<string>--foreground</string>" in plist
    assert "<key>KeepAlive</key>" in plist
    assert "<key>RunAtLoad</key>" in plist


def test_launchd_render_includes_env_override_when_set(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("EPISEEN_HOME", "/custom/home")
    plist = LaunchdAdapter().render()
    assert "EnvironmentVariables" in plist
    assert "/custom/home" in plist


def test_launchd_render_omits_env_block_when_unset(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.delenv("EPISEEN_HOME", raising=False)
    plist = LaunchdAdapter().render()
    assert "EnvironmentVariables" not in plist


def test_launchd_uninstall_returns_false_when_missing() -> None:
    assert LaunchdAdapter().uninstall() is False


# --- systemd ----------------------------------------------------------


def test_systemd_unit_path_under_config_systemd_user() -> None:
    path = SystemdUserAdapter().unit_path()
    assert path.parts[-3:] == ("systemd", "user", "episeen.service")


def test_systemd_render_has_required_sections() -> None:
    unit = SystemdUserAdapter().render()
    assert "[Unit]" in unit
    assert "[Service]" in unit
    assert "[Install]" in unit
    assert "Type=simple" in unit
    assert "--foreground" in unit
    assert "Restart=always" in unit
    assert "StartLimitBurst=" in unit
    assert "WantedBy=default.target" in unit


def test_systemd_render_includes_env_when_set(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("EPISEEN_HOME", "/tmp/episeen-home")
    unit = SystemdUserAdapter().render()
    assert "Environment=EPISEEN_HOME=/tmp/episeen-home" in unit


def test_systemd_uninstall_returns_false_when_missing() -> None:
    assert SystemdUserAdapter().uninstall() is False


# --- dispatcher -------------------------------------------------------


def test_get_adapter_returns_launchd_on_darwin(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(sys, "platform", "darwin")
    assert isinstance(get_adapter(), LaunchdAdapter)


def test_get_adapter_returns_systemd_on_linux(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(sys, "platform", "linux")
    monkeypatch.setattr(autostart.shutil, "which", lambda _: "/usr/bin/systemctl")
    assert isinstance(get_adapter(), SystemdUserAdapter)


def test_get_adapter_raises_on_linux_without_systemd(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(sys, "platform", "linux")
    monkeypatch.setattr(autostart.shutil, "which", lambda _: None)
    with pytest.raises(AutostartUnavailableError):
        get_adapter()


def test_get_adapter_raises_on_unsupported_platform(monkeypatch: pytest.MonkeyPatch) -> None:
    # Windows is now supported (Paket H) — pick a truly exotic platform.
    monkeypatch.setattr(sys, "platform", "openbsd7")
    with pytest.raises(AutostartUnavailableError):
        get_adapter()


# --- install writes the file without activation ---------------------


def test_install_writes_file_and_calls_activate(monkeypatch: pytest.MonkeyPatch) -> None:
    """`install()` must write the unit AND call `activate()`.

    We stub `activate` so no real launchctl/systemctl call happens.
    """
    called = []
    adapter = SystemdUserAdapter()
    monkeypatch.setattr(adapter, "activate", lambda: called.append("activate"))

    written = adapter.install()
    assert written.is_file()
    assert called == ["activate"]
    assert "episeen" in written.read_text()


# --- entries from before the rename to Episeen -------------------------


def test_legacy_adapters_use_the_old_names() -> None:
    assert LaunchdAdapter(legacy=True).unit_path().name == "com.streamseeker.daemon.plist"
    assert SystemdUserAdapter(legacy=True).unit_path().name == "streamseeker.service"
    assert autostart.WindowsTaskSchedulerAdapter(legacy=True).unit_path() == Path("\\StreamSeeker Daemon")
    assert LaunchdAdapter().unit_path().name == "com.episeen.daemon.plist"


def test_remove_legacy_unloads_and_deletes_the_old_entry(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(sys, "platform", "darwin")
    old = LaunchdAdapter(legacy=True).unit_path()
    old.parent.mkdir(parents=True)
    old.write_text("<plist/>")
    calls = []
    monkeypatch.setattr(autostart.subprocess, "run", lambda args, **_kw: calls.append(args))

    assert autostart.remove_legacy() is True

    assert not old.exists()
    assert calls == [["launchctl", "unload", "-w", str(old)]]
    assert autostart.remove_legacy() is False


def test_remove_legacy_is_quiet_without_autostart_support(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(sys, "platform", "openbsd7")
    assert autostart.remove_legacy() is False


# --- starting and stopping through the service manager -----------------


def _record(monkeypatch: pytest.MonkeyPatch) -> list:
    calls: list = []
    monkeypatch.setattr(autostart.subprocess, "run", lambda args, **_kw: calls.append(args))
    return calls


def test_launchd_start_and_stop_service(monkeypatch: pytest.MonkeyPatch) -> None:
    calls = _record(monkeypatch)
    adapter = LaunchdAdapter()
    path = str(adapter.unit_path())

    adapter.start_service()
    adapter.stop_service()

    assert calls == [
        ["launchctl", "load", "-w", path],
        ["launchctl", "kickstart", f"gui/{autostart.os.getuid()}/{LABEL}"],
        # Without -w: the service comes back at the next login.
        ["launchctl", "unload", path],
    ]


def test_systemd_start_and_stop_service(monkeypatch: pytest.MonkeyPatch) -> None:
    calls = _record(monkeypatch)
    adapter = SystemdUserAdapter()
    adapter.start_service()
    adapter.stop_service()
    assert calls == [
        ["systemctl", "--user", "start", "episeen.service"],
        ["systemctl", "--user", "stop", "episeen.service"],
    ]


def test_windows_start_and_stop_service(monkeypatch: pytest.MonkeyPatch) -> None:
    calls = _record(monkeypatch)
    adapter = autostart.WindowsTaskSchedulerAdapter()
    adapter.start_service()
    adapter.stop_service()
    assert calls == [
        ["schtasks", "/Run", "/TN", "Episeen Daemon"],
        ["schtasks", "/End", "/TN", "Episeen Daemon"],
    ]


def test_installed_follows_the_unit_file() -> None:
    adapter = LaunchdAdapter()
    assert adapter.installed() is False
    adapter.unit_path().parent.mkdir(parents=True)
    adapter.unit_path().write_text("<plist/>")
    assert adapter.installed() is True
