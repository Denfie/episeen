#!/usr/bin/env python3
"""Serve the extension popup as a plain web page for checks and screenshots.

Extension pages (chrome-extension://...) cannot be opened by browser
automation, so this serves `extension/` over http://127.0.0.1 and swaps the
few extension APIs the popup touches for small stand-ins. The popup then
reads live data from the local daemon exactly like the real one (the daemon
allows http://127.0.0.1 origins), so what the page shows is what the
extension shows.

Usage:
    python scripts/popup_preview.py [--port 8899] [--api http://127.0.0.1:8766]
    open http://127.0.0.1:8899/popup/popup.html

--api points the popup at another daemon, e.g. one started on a demo
STREAMSEEKER_HOME for screenshots with sample data.

Nothing is written to disk; the extension files are served as they are, only
popup.html gets the two stand-in scripts injected on the fly.
"""

from __future__ import annotations

import argparse
import json
import sys
from functools import partial
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
EXTENSION_DIR = ROOT / "extension"
HOST = "127.0.0.1"
POPUP_PATH = "/popup/popup.html"
API_PATH = "/lib/api.js"
DEFAULT_API = "http://127.0.0.1:8765"
STUB_BEFORE_PATH = "/__preview__/before.js"
STUB_AFTER_PATH = "/__preview__/after.js"

# Loaded before everything else: the extension APIs the popup uses. Without
# runtime.sendMessage, lib/api.js treats the page like the popup and calls
# the daemon directly instead of relaying through the background worker.
STUB_BEFORE = """// Preview only: stand-ins for the extension APIs the popup touches.
window.chrome = {
  runtime: {
    id: "preview",
    getManifest: () => (%(manifest)s),
    connect: () => ({
      onMessage: { addListener() {} },
      onDisconnect: { addListener() {} },
      postMessage() {},
      disconnect() {},
    }),
    reload() {},
  },
  tabs: { create() {} },
  permissions: { request: async () => true, contains: async () => true },
  storage: { local: { get: async () => ({}), set: async () => {} } },
};
"""

# Loaded right after lib/api.js: the popup itself may send messages to the
# background worker (site script sync); there is none here.
STUB_AFTER = """// Preview only: no background worker to talk to.
window.chrome.runtime.sendMessage = async () => undefined;
"""


def inject_stubs(html: str) -> str:
    """Return popup.html with the stand-in scripts around lib/api.js."""
    first_script = html.index("<script")
    html = html[:first_script] + f'<script src="{STUB_BEFORE_PATH}"></script>\n  ' + html[first_script:]
    api_tag = '<script src="../lib/api.js"></script>'
    at = html.index(api_tag) + len(api_tag)
    return html[:at] + f'\n  <script src="{STUB_AFTER_PATH}"></script>' + html[at:]


def stub_before(extension_dir: Path) -> str:
    manifest = json.loads((extension_dir / "manifest.json").read_text(encoding="utf-8"))
    meta = {key: manifest.get(key) for key in ("name", "version", "minCliVersion")}
    return STUB_BEFORE % {"manifest": json.dumps(meta)}


class PreviewHandler(SimpleHTTPRequestHandler):
    def __init__(self, *args, extension_dir: Path, api_base: str = DEFAULT_API, **kwargs):
        self.extension_dir = extension_dir
        self.api_base = api_base
        super().__init__(*args, directory=str(extension_dir), **kwargs)

    def do_GET(self) -> None:  # noqa: N802 (http.server naming)
        path = self.path.split("?", 1)[0]
        if path == POPUP_PATH:
            html = (self.extension_dir / "popup" / "popup.html").read_text(encoding="utf-8")
            return self._send(inject_stubs(html), "text/html")
        if path == STUB_BEFORE_PATH:
            return self._send(stub_before(self.extension_dir), "text/javascript")
        if path == STUB_AFTER_PATH:
            return self._send(STUB_AFTER, "text/javascript")
        if path == API_PATH and self.api_base != DEFAULT_API:
            source = (self.extension_dir / "lib" / "api.js").read_text(encoding="utf-8")
            return self._send(source.replace(f'"{DEFAULT_API}"', json.dumps(self.api_base), 1), "text/javascript")
        return super().do_GET()

    def _send(self, text: str, content_type: str) -> None:
        body = text.encode("utf-8")
        self.send_response(200)
        self.send_header("Content-Type", f"{content_type}; charset=utf-8")
        self.send_header("Content-Length", str(len(body)))
        self.send_header("Cache-Control", "no-store")
        self.end_headers()
        self.wfile.write(body)

    def log_message(self, format: str, *args) -> None:  # noqa: A002
        pass


def make_server(port: int = 8899, extension_dir: Path = EXTENSION_DIR,
                api_base: str = DEFAULT_API) -> ThreadingHTTPServer:
    """Bound to 127.0.0.1 only; port 0 picks a free port."""
    handler = partial(PreviewHandler, extension_dir=extension_dir, api_base=api_base.rstrip("/"))
    return ThreadingHTTPServer((HOST, port), handler)


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--port", type=int, default=8899)
    parser.add_argument("--api", default=DEFAULT_API, help="daemon address (default: %(default)s)")
    args = parser.parse_args(argv)
    server = make_server(args.port, api_base=args.api)
    print(f"Popup preview: http://{HOST}:{server.server_address[1]}{POPUP_PATH} (Ctrl+C to stop)")
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        pass
    finally:
        server.server_close()
    return 0


if __name__ == "__main__":
    sys.exit(main())
