"""Locate the source Extension / icon assets that ship with the CLI.

A wheel install carries the extension inside the package as
``streamseeker/_bundled/extension`` (see ``force-include`` in
pyproject.toml); a git checkout or editable install uses the repo's
``extension/`` folder.
"""

from __future__ import annotations

from pathlib import Path

import streamseeker


class SourceAssetMissingError(FileNotFoundError):
    """Raised when an expected source asset can't be located."""


def _repo_root() -> Path:
    """Return the folder that contains ``extension/``.

    First the package's own ``_bundled`` folder (wheel install), then the
    parents of ``streamseeker.__file__`` (editable install, running from
    the repo).
    """
    package = Path(streamseeker.__file__).resolve().parent
    if (package / "_bundled" / "extension" / "manifest.json").is_file():
        return package / "_bundled"
    cur = package
    for _ in range(6):
        if (cur / "extension" / "manifest.json").is_file():
            return cur
        cur = cur.parent
    raise SourceAssetMissingError(
        "Could not find the 'extension/' folder: this installation does not "
        "ship the browser extension. Reinstall with the installer from the "
        "README."
    )


def source_extension_dir() -> Path:
    """Return the checkout's ``extension/`` directory (source of truth)."""
    return _repo_root() / "extension"


def source_master_icon() -> Path:
    """Return the master app-icon SVG used by `make icons` and install-desktop-icon."""
    path = _repo_root() / "extension" / "icons" / "streamseeker-master.svg"
    if not path.is_file():
        raise SourceAssetMissingError(f"master icon missing: {path}")
    return path
