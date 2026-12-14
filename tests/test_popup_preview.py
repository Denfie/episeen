"""The popup preview serves the real popup with extension API stand-ins."""

from __future__ import annotations

import importlib.util
import json
import threading
import urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
spec = importlib.util.spec_from_file_location("popup_preview", ROOT / "scripts" / "popup_preview.py")
popup_preview = importlib.util.module_from_spec(spec)
spec.loader.exec_module(popup_preview)


def test_inject_stubs_wraps_api_module() -> None:
    html = (ROOT / "extension" / "popup" / "popup.html").read_text(encoding="utf-8")
    out = popup_preview.inject_stubs(html)
    before = out.index(popup_preview.STUB_BEFORE_PATH)
    api = out.index('<script src="../lib/api.js"></script>')
    after = out.index(popup_preview.STUB_AFTER_PATH)
    first_original = out.index('<script src="../locales/')
    assert before < first_original < api < after < out.index('<script src="popup.js"></script>')


def test_server_serves_popup_stubs_and_extension_files() -> None:
    server = popup_preview.make_server(port=0)
    thread = threading.Thread(target=server.serve_forever, daemon=True)
    thread.start()
    base = f"http://127.0.0.1:{server.server_address[1]}"
    try:
        def get(path: str) -> str:
            with urllib.request.urlopen(base + path, timeout=5) as resp:
                return resp.read().decode("utf-8")

        assert popup_preview.STUB_AFTER_PATH in get("/popup/popup.html")
        manifest = json.loads((ROOT / "extension" / "manifest.json").read_text(encoding="utf-8"))
        assert f'"version": "{manifest["version"]}"' in get(popup_preview.STUB_BEFORE_PATH)
        assert "sendMessage" in get(popup_preview.STUB_AFTER_PATH)
        assert "function" in get("/lib/api.js")
    finally:
        server.shutdown()
        server.server_close()


def test_server_points_popup_at_another_daemon() -> None:
    server = popup_preview.make_server(port=0, api_base="http://127.0.0.1:8766/")
    thread = threading.Thread(target=server.serve_forever, daemon=True)
    thread.start()
    try:
        url = f"http://127.0.0.1:{server.server_address[1]}/lib/api.js"
        with urllib.request.urlopen(url, timeout=5) as resp:
            source = resp.read().decode("utf-8")
        assert 'const BASE = "http://127.0.0.1:8766";' in source
    finally:
        server.shutdown()
        server.server_close()
