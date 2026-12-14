# Episeen installer for Windows (PowerShell):
#
#   irm https://raw.githubusercontent.com/Denfie/episeen/main/install/install.ps1 | iex
#
# Same steps as install.sh: uv if needed (it brings its own Python), Episeen
# as a uv tool, the background service with autostart, the browser extension
# in ~/.episeen/extension. Running it again updates everything.
# Messages avoid umlauts so they survive any console code page.
#
# For tests: EPISEEN_SOURCE replaces what gets installed (wheel, folder or
# archive URL); EPISEEN_NO_SERVICE=1 skips autostart and start.

$ErrorActionPreference = "Stop"
$Source = if ($env:EPISEEN_SOURCE) { $env:EPISEEN_SOURCE } else { "https://github.com/Denfie/episeen/archive/refs/heads/main.zip" }
$DaemonUrl = "http://127.0.0.1:8765/version"

function Step([string]$Text) { Write-Host ""; Write-Host "==> $Text" -ForegroundColor Cyan }
# throw instead of exit: exit would close the window when run through iex.
function Fail([string]$Text) { Write-Host ""; Write-Host "Fehler: $Text" -ForegroundColor Red; throw $Text }
function Test-Daemon {
    try { Invoke-RestMethod -Uri $DaemonUrl -TimeoutSec 2 | Out-Null; return $true } catch { return $false }
}

$env:Path = "$HOME\.local\bin;$HOME/.local/bin;$env:Path"
if (-not (Get-Command uv -ErrorAction SilentlyContinue)) {
    Step "Installiere uv (bringt Python fuer Episeen mit)"
    # In a child process: the uv installer may end with exit.
    powershell -NoProfile -ExecutionPolicy Bypass -Command "irm https://astral.sh/uv/install.ps1 | iex"
    if ($LASTEXITCODE -ne 0) { Fail "uv konnte nicht installiert werden." }
}

# Episeen used to be called StreamSeeker: remove that package first. Its data
# folder moves to ~/.episeen on the first start, its autostart entry is
# replaced below.
if ((uv tool list 2>$null) -match '^streamseeker ') { uv tool uninstall streamseeker *> $null }
if ((Get-Command pipx -ErrorAction SilentlyContinue) -and ((pipx list --short 2>$null) -match '^streamseeker ')) {
    pipx uninstall streamseeker *> $null
}

Step "Installiere Episeen"
uv tool install --force --quiet --python 3.12 $Source
if ($LASTEXITCODE -ne 0) { Fail "Episeen konnte nicht installiert werden." }
uv tool update-shell *> $null
$env:Path = "$(uv tool dir --bin)$([System.IO.Path]::PathSeparator)$env:Path"

if ($env:EPISEEN_NO_SERVICE -ne "1") {
    Step "Starte den Hintergrunddienst (auch nach jeder Anmeldung)"
    episeen daemon stop *> $null
    episeen daemon install-autostart *> $null
    # The Windows logon task only runs at the next login: start it now too.
    if (-not (Test-Daemon)) { episeen daemon start *> $null; Start-Sleep -Seconds 2 }
    if (-not (Test-Daemon)) { Fail "Der Hintergrunddienst startet nicht. Details stehen in $HOME\.episeen\logs." }
}

Step "Lege die Browser-Erweiterung bereit"
episeen install-extension --update
Write-Host ""
Write-Host "Fertig. Episeen laeuft. Spaeter aktualisieren: denselben Befehl noch einmal ausfuehren."
