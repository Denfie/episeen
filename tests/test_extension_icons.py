"""The extension ships every icon its manifest and content scripts name."""

from __future__ import annotations

import json
import re
from pathlib import Path

from PIL import Image

EXTENSION = Path(__file__).resolve().parents[1] / "extension"


def _manifest() -> dict:
    return json.loads((EXTENSION / "manifest.json").read_text(encoding="utf-8"))


def test_manifest_icons_exist_with_their_declared_size() -> None:
    manifest = _manifest()
    declared = {**manifest["icons"], **manifest["action"]["default_icon"]}
    assert {"16", "32", "48", "128"} <= set(manifest["icons"])
    for size, rel in declared.items():
        with Image.open(EXTENSION / rel) as img:
            assert img.size == (int(size), int(size)), rel


# Icon names appear as `icon: "x"`, `icon: cond ? "x" : "y"`, `iconButton("x"`,
# `injectSvg(el, "x")` and `setSvgIcon(el, cond ? "x" : "y")`.
ICON_REF = re.compile(
    r'(?:icon: |iconButton\(|(?:injectSvg|setSvgIcon)\(\w+, )(?:[^"\n]*\? )?"([a-z0-9-]+)"(?: : "([a-z0-9-]+)")?'
)


# The content script keeps its icon family in `const ICON = { key: "name", ... }`.
ICON_TABLE = re.compile(r"const ICON = \{(.*?)\};", re.S)


def test_scripts_only_name_existing_svg_icons() -> None:
    common = (EXTENSION / "content_scripts" / "common.js").read_text(encoding="utf-8")
    popup = (EXTENSION / "popup" / "popup.js").read_text(encoding="utf-8")
    names = {name for match in ICON_REF.findall(common + popup) for name in match if name}
    names |= set(re.findall(r'"([a-z0-9-]+)"', ICON_TABLE.search(common).group(1)))
    assert {"streamseeker-collect", "streamseeker-collect-waiting", "streamseeker-collecting",
            "streamseeker-collected", "streamseeker-collect-skipped", "streamseeker-collect-failed",
            "streamseeker-favorite", "streamseeker-favorite-active"} <= names
    missing = sorted(n for n in names if not (EXTENSION / "icons" / "svg" / f"{n}.svg").is_file())
    assert not missing


def _luminance(hex_color: str) -> float:
    channels = [int(hex_color.lstrip("#")[i:i + 2], 16) / 255 for i in (0, 2, 4)]
    linear = [c / 12.92 if c <= 0.03928 else ((c + 0.055) / 1.055) ** 2.4 for c in channels]
    return 0.2126 * linear[0] + 0.7152 * linear[1] + 0.0722 * linear[2]


def _contrast(a: str, b: str) -> float:
    high, low = sorted((_luminance(a), _luminance(b)), reverse=True)
    return (high + 0.05) / (low + 0.05)


def test_logo_parts_keep_at_least_4_5_to_1_contrast() -> None:
    svg = (EXTENSION / "icons" / "streamseeker-master.svg").read_text(encoding="utf-8")
    background = re.findall(r'stop-color="(#[0-9a-fA-F]{6})"', svg)
    check = re.search(r'stroke="(#[0-9a-fA-F]{6})" stroke-width="11"', svg).group(1)
    assert background and check
    for stop in background:
        assert _contrast("#ffffff", stop) >= 4.5, stop  # white TV on the background
    assert _contrast(check, "#ffffff") >= 4.5  # check mark on the white screen
