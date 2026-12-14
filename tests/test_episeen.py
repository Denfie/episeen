"""The command line entry points: `episeen` and the old `streamseeker` alias."""

from __future__ import annotations

import pytest

from episeen import i18n, paths
from episeen.console import application


@pytest.fixture
def no_run(monkeypatch: pytest.MonkeyPatch) -> list[str]:
    calls: list[str] = []
    monkeypatch.setattr(i18n, "init_from_config", lambda: None)
    monkeypatch.setattr(application.Application, "run", lambda self: calls.append("run") or 0)
    return calls


def test_main_moves_the_old_data_folder_first(monkeypatch, capsys, no_run) -> None:
    monkeypatch.setattr(paths, "migrate_legacy_home", lambda: True)

    assert application.main() == 0

    assert no_run == ["run"]
    assert "verschoben" in capsys.readouterr().err


def test_main_is_quiet_when_nothing_moves(monkeypatch, capsys, no_run) -> None:
    monkeypatch.setattr(paths, "migrate_legacy_home", lambda: False)
    application.main()
    assert capsys.readouterr().err == ""


def test_old_command_name_still_works_and_points_to_the_new_one(monkeypatch, capsys, no_run) -> None:
    monkeypatch.setattr(paths, "migrate_legacy_home", lambda: False)

    assert application.legacy_main() == 0

    assert no_run == ["run"]
    assert "episeen" in capsys.readouterr().err
