"""The daemon's startup/shutdown steps run through the lifespan handler."""

from __future__ import annotations

from fastapi.testclient import TestClient

from streamseeker.daemon.server import create_app


def test_lifespan_starts_and_stops_background_workers(monkeypatch) -> None:
    calls: list[str] = []

    from streamseeker.api.core.downloader import processor
    from streamseeker.api.core.library import updates
    from streamseeker.daemon import watchdog
    import streamseeker.distribution as distribution

    monkeypatch.setattr(processor.QueueProcessor, "is_running", lambda self: False)
    monkeypatch.setattr(processor.QueueProcessor, "start", lambda self, config=None: calls.append("queue:start"))
    monkeypatch.setattr(processor.QueueProcessor, "stop", lambda self: calls.append("queue:stop"))
    monkeypatch.setattr(updates.UpdateChecker, "start", lambda self: calls.append("updates:start"))
    monkeypatch.setattr(updates.UpdateChecker, "stop", lambda self: calls.append("updates:stop"))
    monkeypatch.setattr(watchdog.Watchdog, "start", lambda self: calls.append("watchdog:start"))
    monkeypatch.setattr(watchdog.Watchdog, "stop", lambda self: calls.append("watchdog:stop"))

    def no_sync():
        raise RuntimeError("not in tests")

    monkeypatch.setattr(distribution, "sync_extension", no_sync)

    with TestClient(create_app()) as client:
        assert calls == ["queue:start", "updates:start", "watchdog:start"]
        assert client.get("/version").status_code == 200
    assert calls[3:] == ["queue:stop", "updates:stop", "watchdog:stop"]
