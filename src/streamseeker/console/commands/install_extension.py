from __future__ import annotations

import subprocess
import sys
from pathlib import Path

from cleo.commands.command import Command
from cleo.helpers import option

from streamseeker import paths
from streamseeker.distribution import (
    link_extension,
    source_extension_dir,
    sync_extension,
)


class InstallExtensionCommand(Command):
    name = "install-extension"
    description = (
        "Copy the browser extension to ~/.streamseeker/extension/ and show "
        "the folder, so it can be loaded unpacked in the browser."
    )

    options = [
        option("update", None, "Overwrite an existing installation.", flag=True),
        option(
            "link",
            None,
            "Symlink the install dir to the source repo (developer mode — file edits go live).",
            flag=True,
        ),
        option("no-open", None, "Don't open the extension folder automatically.", flag=True),
    ]

    def handle(self) -> int:
        try:
            source_extension_dir()  # validates existence early
        except FileNotFoundError as exc:
            self.line(f"<error>{exc}</error>")
            return 2

        target = paths.extension_dir()

        if self.option("link"):
            try:
                target = link_extension()
            except OSError as exc:
                self.line(f"<error>Symlink failed: {exc}</error>")
                return 2
            self.line(
                f"<info>Extension linked (developer mode):</info> {target} "
                f"→ source repo"
            )
            self.line(
                "<comment>File edits in the repo are now live. Click 'Reload' "
                "in chrome://extensions/ after each change.</comment>"
            )
            if not self.option("no-open"):
                _open_folder(target)
            self._print_install_instructions(target)
            return 0

        update = bool(self.option("update"))

        if target.exists() and not target.is_symlink() and not update:
            self.line(
                f"<comment>Extension already installed at {target}. "
                f"Re-run with --update to overwrite.</comment>"
            )
            return 1

        if target.is_symlink():
            self.line(
                f"<comment>{target} is a developer symlink — removing it "
                f"so the bundled copy can be installed.</comment>"
            )
            target.unlink()

        result = sync_extension(force=True)
        version = f" (Version {result.bundled_version})" if result.bundled_version else ""
        self.line(f"<info>Browser-Erweiterung bereit{version}:</info> {target}")

        if not self.option("no-open"):
            _open_folder(target)

        self._print_install_instructions(target)
        if update:
            self.line(
                "<comment>Schon eingerichtet?</comment> Dann ist nichts weiter zu tun: "
                "Die Erweiterung lädt sich nach einem Update innerhalb weniger "
                "Minuten von selbst neu."
            )
        return 0

    def _print_install_instructions(self, target: Path) -> None:
        self.line("\n<info>Nächste Schritte im Browser:</info>")
        self.line("  1. Die Erweiterungsseite öffnen: in die Adresszeile")
        self.line("     <comment>chrome://extensions</comment> (Chrome), "
                  "<comment>brave://extensions</comment> (Brave) oder "
                  "<comment>edge://extensions</comment> (Edge) eingeben.")
        self.line("  2. Oben rechts den <comment>Entwicklermodus</comment> einschalten.")
        self.line("  3. <comment>Entpackte Erweiterung laden</comment> klicken und diesen Ordner wählen:")
        self.line(f"     <comment>{target}</comment>")
        self.line("  4. Eine Serie auf aniworld.to oder s.to öffnen.\n")


def _open_folder(folder: Path) -> None:
    """Show the extension folder in the platform's file manager, so it is
    easy to pick in the browser's "load unpacked" dialog."""
    opener = {"darwin": "open", "win32": "explorer"}.get(sys.platform, "xdg-open")
    try:
        subprocess.run([opener, str(folder)], check=False)
    except OSError:
        pass  # no file manager available (e.g. a server); the path is printed anyway
