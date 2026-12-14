"""
Alternative site addresses (config keys ``<stream>_base_url``): validation,
storage via PATCH /settings, live effect on the streams without a daemon
restart, and use by the shared scraper.
"""

from __future__ import annotations

import json
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from streamseeker.api.core.helpers import Singleton
from streamseeker.daemon.server import create_app, normalize_base_url


@pytest.fixture(autouse=True)
def sandbox(tmp_path: Path, monkeypatch: pytest.MonkeyPatch):
    monkeypatch.setenv("STREAMSEEKER_HOME", str(tmp_path))
    from streamseeker.api.handler import StreamseekerHandler
    Singleton._instances.pop(StreamseekerHandler, None)
    yield tmp_path
    Singleton._instances.pop(StreamseekerHandler, None)


@pytest.fixture
def client() -> TestClient:
    return TestClient(create_app())


def _config(home: Path) -> dict:
    return json.loads((home / "config.json").read_text())


@pytest.mark.parametrize("value, expected", [
    ("http://186.2.175.5", "http://186.2.175.5"),
    ("  http://186.2.175.5/ ", "http://186.2.175.5"),
    ("https://mirror.example:8443", "https://mirror.example:8443"),
    ("", ""),
    (None, ""),
    ("186.2.175.5", None),
    ("http://186.2.175.5/serie", None),
    ("javascript:alert(1)", None),
    ("ftp://example.org", None),
])
def test_normalize_base_url(value, expected):
    assert normalize_base_url(value) == expected


def test_settings_store_and_clear_base_url(client: TestClient, sandbox: Path):
    r = client.patch("/settings", json={"config": {"sto_base_url": "http://186.2.175.5/"}})
    assert r.status_code == 200
    assert _config(sandbox)["sto_base_url"] == "http://186.2.175.5"
    assert "sto_base_url" in client.get("/settings").json()["writable_keys"]

    client.patch("/settings", json={"config": {"sto_base_url": ""}})
    assert "sto_base_url" not in _config(sandbox)


def test_settings_reject_invalid_base_url(client: TestClient, sandbox: Path):
    client.patch("/settings", json={"config": {"sto_base_url": "http://186.2.175.5"}})
    client.patch("/settings", json={"config": {"sto_base_url": "not a url"}})
    assert _config(sandbox)["sto_base_url"] == "http://186.2.175.5"


def test_base_url_applies_live_to_streams(client: TestClient):
    from streamseeker.api.handler import StreamseekerHandler
    from streamseeker.api.streams.sto.sto import StoStream

    handler = StreamseekerHandler()
    stream = StoStream()
    stream.set_config(handler.config)
    assert stream.build_url("show") == "https://s.to/serie/show"

    client.patch("/settings", json={"config": {"sto_base_url": "http://186.2.175.5"}})
    assert stream.build_url("show") == "http://186.2.175.5/serie/show"

    client.patch("/settings", json={"config": {"sto_base_url": ""}})
    assert stream.build_url("show") == "https://s.to/serie/show"
