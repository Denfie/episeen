#!/bin/sh
# Episeen installer for macOS and Linux:
#
#   curl -fsSL https://raw.githubusercontent.com/Denfie/episeen/main/install/install.sh | sh
#
# Installs uv if needed (it brings its own Python), installs Episeen as a uv
# tool, starts the background service (also at every login) and copies the
# browser extension to ~/.episeen/extension. Running it again updates
# everything.
#
# For tests: EPISEEN_SOURCE replaces what gets installed (wheel, folder or
# archive URL); EPISEEN_NO_SERVICE=1 skips autostart and start.
set -eu

SOURCE="${EPISEEN_SOURCE:-https://github.com/Denfie/episeen/archive/refs/heads/main.zip}"
DAEMON_URL="http://127.0.0.1:8765/version"

step() { printf '\n==> %s\n' "$1"; }
fail() { printf '\nFehler: %s\n' "$1" >&2; exit 1; }

# Print a URL's body with curl or wget, whichever exists.
fetch() {
  if command -v curl >/dev/null 2>&1; then curl -fsSL "$1"
  elif command -v wget >/dev/null 2>&1; then wget -qO- "$1"
  else fail "Weder curl noch wget gefunden. Bitte eines davon installieren."
  fi
}

daemon_answers() { fetch "$DAEMON_URL" >/dev/null 2>&1; }

PATH="$HOME/.local/bin:$PATH"
export PATH
if ! command -v uv >/dev/null 2>&1; then
  step "Installiere uv (bringt Python für Episeen mit)"
  fetch https://astral.sh/uv/install.sh | sh || fail "uv konnte nicht installiert werden."
fi

# Episeen used to be called StreamSeeker: remove that package first. Its data
# folder moves to ~/.episeen on the first start, its autostart entry is
# replaced below.
if uv tool list 2>/dev/null | grep -q '^streamseeker '; then
  uv tool uninstall streamseeker >/dev/null 2>&1 || true
fi
if command -v pipx >/dev/null 2>&1 && pipx list --short 2>/dev/null | grep -q '^streamseeker '; then
  pipx uninstall streamseeker >/dev/null 2>&1 || true
fi

step "Installiere Episeen"
uv tool install --force --quiet --python 3.12 "$SOURCE" || fail "Episeen konnte nicht installiert werden."
uv tool update-shell >/dev/null 2>&1 || true
PATH="$(uv tool dir --bin):$PATH"
export PATH

if [ "${EPISEEN_NO_SERVICE:-}" != "1" ]; then
  step "Starte den Hintergrunddienst (auch nach jeder Anmeldung)"
  episeen daemon stop >/dev/null 2>&1 || true
  # Autostart (LaunchAgent / systemd) also starts the service right away;
  # without it (e.g. no systemd) start it directly.
  episeen daemon install-autostart >/dev/null 2>&1 || true
  tries=0
  until daemon_answers || [ "$tries" -ge 8 ]; do sleep 1; tries=$((tries + 1)); done
  if ! daemon_answers; then
    episeen daemon start >/dev/null 2>&1 || true
    sleep 2
  fi
  daemon_answers || fail "Der Hintergrunddienst startet nicht. Details stehen in ~/.episeen/logs/."
fi

step "Lege die Browser-Erweiterung bereit"
episeen install-extension --update
printf '\nFertig. Episeen läuft. Später aktualisieren: denselben Befehl noch einmal ausführen.\n'
