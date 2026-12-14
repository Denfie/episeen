<p align="center">
  <img src="extension/icons/streamseeker-master.svg" alt="Episeen-Logo: Fernseher mit Haken" width="96"/>
</p>

# Episeen

Ihr wollt bei euren Animes und Serien auf dem aktuellen Stand bleiben? Dann
nutzt Episeen zusammen mit **aniworld.to** und **s.to**, um über neue
Episoden eurer Lieblingsserien informiert zu werden. Sobald eine neue Episode
erscheint, zeigt euch das eure Browser-Extension an, und ihr könnt die Folge
bei eurem jeweiligen Streaming-Dienst anschauen.

Damit ihr den Überblick behaltet, welche Folgen ihr schon gesehen habt, könnt
ihr eine Folge nach dem Anschauen zu eurer Sammlung hinzufügen. So seht ihr
immer, welche Folgen und Staffeln ihr schon geschaut habt. Außerdem werdet
ihr informiert, sobald eine neue Staffel erscheint, was man sonst leicht
verpasst.

<p align="center">
  <img src="assets/extension-episode-sidebar.png" alt="Episeen-Karte in der Seitenleiste einer Episode" width="300"/>
</p>

## Inhalt

- [Überblick](#überblick)
- [Features](#features)
- [So sieht das aus](#so-sieht-das-aus)
- [Installation](#installation)
    - [Voraussetzungen](#voraussetzungen)
    - [Variante A: pipx (empfohlen)](#variante-a-pipx-empfohlen)
    - [Variante B: Editable pip install (für Entwickler)](#variante-b-editable-pip-install-für-entwickler)
    - [Datenablage](#datenablage)
    - [Daemon starten](#daemon-starten)
    - [Browser-Extension installieren](#browser-extension-installieren)
    - [Seitenadressen](#seitenadressen)
    - [Optional: TMDb-API-Key für Metadaten](#optional-tmdb-api-key-für-metadaten)
- [Entwicklung](#entwicklung)
- [Unterstützte Plattformen](#unterstützte-plattformen)
- [Rechtlicher Hinweis](#rechtlicher-hinweis)
- [Lizenz](#lizenz)

## Überblick

Episeen besteht aus der **Browser-Extension** (Chrome, Brave, Edge und
andere Chromium-Browser) und einem kleinen **Hintergrunddienst**, der lokal
auf deinem Rechner läuft (macOS, Linux, Windows). Die Extension blendet deinen
Sammlungsstand direkt auf den Serienseiten ein und bietet im Popup Sammlung,
Neuigkeiten und Einstellungen. Alle Daten liegen bei dir unter
`~/.streamseeker/`.

Das Projekt hieß früher StreamSeeker. Der Befehl `streamseeker` und der
Datenordner `~/.streamseeker/` behalten ihren Namen, damit bestehende
Installationen ohne Umzug weiterlaufen.

Wer lieber ohne Browser arbeitet: Alles geht auch über die Kommandozeile
(`streamseeker --help`).

## Features

- **Eigene Sammlung:** pro Serie, Staffel und Folge sichtbar, was du schon
  hast; sortierbar, durchsuchbar, filterbar nach Plattform, Favoriten und FSK.
- **Favoriten:** Serien markieren und jederzeit wiederfinden.
- **Neu-Erkennung:** eine regelmäßige Prüfung meldet neue Staffeln und
  Episoden im Tab „Neu“; ein roter Zähler am Extension-Icon zeigt, dass es
  etwas Neues gibt, und verschwindet, sobald alles gelesen ist. Laufende
  Serien wachsen mit: Öffnest du eine Serie, wird ihre Folgenzahl
  aufgefrischt.
- **Nahtlos in die Seiten eingebunden:** Episeen übernimmt Schrift,
  Farben und Bedienelemente der jeweiligen Seite:
  - Karte „Episeen“ mit dem Stand der geöffneten Folge und dem
    Fortschritt der Serie
  - Kacheln bzw. Buttons für Favorit und Sammlung neben den Aktionen der Seite
  - Spalte „Episeen“ in jeder Episodentabelle
  - ein Symbol pro Folge zeigt den Stand: Fernseher mit Plus (noch nicht in
    der Sammlung), mit drei Punkten (wartet), mit Ladebalken (wird
    gesichert), grün mit Haken (gesammelt), rot mit Ausrufezeichen
    (Problem); Favoriten sind ein Fernseher mit Stern
  - dezente Markierung in den Staffel- und Episoden-Schaltflächen
- **Metadaten:** deutsche Beschreibungen, Cover, Bewertung, Genres und
  FSK-Badges. Quellen pro Plattform konfigurierbar: AniList, Jikan, TMDb,
  TVmaze.
- **Quick-Jump:** ein Klick auf einen Sammlungseintrag öffnet die Serie auf
  aniworld.to bzw. s.to.
- **Eigene Seitenadressen:** ist eine Seite unter ihrer Domain nicht
  erreichbar, lässt sich eine andere Adresse eintragen (siehe
  [Seitenadressen](#seitenadressen)).

## So sieht das aus

<table>
  <tr>
    <td align="center" colspan="2">
      <img src="assets/extension-series-card.png" alt="Episeen-Karte auf der Serienseite" width="480" /><br>
      <sub>Serienseite: Fortschritt der Sammlung direkt unter den Aktionen der Seite</sub>
    </td>
  </tr>
  <tr>
    <td align="center" colspan="2">
      <img src="assets/extension-episode-table.png" alt="Spalte Episeen in der Episodentabelle" width="780" /><br>
      <sub>Episodentabelle mit der Spalte „Episeen“: grün = gesammelt, Plus = noch offen</sub>
    </td>
  </tr>
  <tr>
    <td align="center">
      <img src="assets/extension-popup-library.png" alt="Popup mit der Sammlung" width="300" /><br>
      <sub>Popup: Sammlung mit Fortschritt, FSK und Favoriten</sub>
    </td>
    <td align="center">
      <img src="assets/extension-popup-detail.png" alt="Detailansicht eines Eintrags" width="360" /><br>
      <sub>Detailansicht mit Cover und Metadaten</sub>
    </td>
  </tr>
  <tr>
    <td align="center" colspan="2">
      <img src="assets/extension-popup-updates.png" alt="Tab Neu im Popup" width="420" /><br>
      <sub>Tab „Neu“: neue Episoden deiner Serien</sub>
    </td>
  </tr>
</table>

## Installation

### Voraussetzungen

- **Python 3.11 oder neuer** (macOS / Linux / Windows)
- **[FFmpeg](https://ffmpeg.org)** im `PATH` (für die lokale Ablage von
  Folgen in der Sammlung)
    - macOS: `brew install ffmpeg`
    - Linux: `apt install ffmpeg` (oder Äquivalent)
    - Windows: `winget install Gyan.FFmpeg`

Das Paket ist PEP 621-konform und installiert sich mit Standard-`pip` bzw.
`pipx`.

### Variante A: pipx (empfohlen)

[pipx](https://pypa.github.io/pipx/) installiert Python-Programme in isolierten
Umgebungen und legt einen Launcher auf den `PATH`.

```bash
# pipx einmalig installieren
brew install pipx           # macOS
# oder: python3 -m pip install --user pipx && pipx ensurepath
# oder: apt install pipx    # Ubuntu 23.04+

# Episeen aus dem Git-Repo installieren (ohne Checkout)
pipx install git+https://github.com/Denfie/streamseeker.git

# Update auf die neueste Version
pipx upgrade streamseeker
```

Alternativ aus einem lokalen Checkout:

```bash
git clone https://github.com/Denfie/streamseeker.git
pipx install ./streamseeker
```

Nach einem Update aktualisiert der Daemon beim nächsten Start auch die
Browser-Extension; sie lädt sich danach selbst neu.

### Variante B: Editable pip install (für Entwickler)

```bash
git clone https://github.com/Denfie/streamseeker.git
cd streamseeker
python3 -m venv .venv
source .venv/bin/activate               # Linux / macOS
# .\.venv\Scripts\activate              # Windows

pip install -e '.[dev]'                 # Runtime + Test-Abhängigkeiten
pytest                                  # Tests
streamseeker daemon start               # Hintergrunddienst starten
```

Das `Makefile` bietet Kurzformen:

```bash
make install-dev     # pip install -e '.[dev]'
make test            # pytest
make daemon-start    # streamseeker daemon start
```

### Datenablage

Episeen legt alle Daten unter `~/.streamseeker/` ab: Sammlung,
Favoriten, Metadaten, Cover, Einstellungen und Logs. Folgen, die du lokal in
deine Sammlung aufnimmst, liegen im Sammlungsordner darunter; einen anderen
Ordner legst du in `~/.streamseeker/config.json` über `output_folder` fest. Der Basispfad lässt sich über die
Umgebungsvariable `STREAMSEEKER_HOME` umbiegen.

### Daemon starten

Der Daemon stellt die HTTP-API bereit, mit der die Extension arbeitet.

```bash
streamseeker daemon start
streamseeker daemon status
```

Er lauscht ausschließlich lokal auf `http://127.0.0.1:8765`.

Autostart beim Login (macOS LaunchAgent / Linux systemd user unit):

```bash
streamseeker daemon install-autostart
```

### Browser-Extension installieren

```bash
streamseeker install-extension
```

Der Befehl kopiert die Extension nach `~/.streamseeker/extension/` und öffnet
die Erweiterungsseite des Browsers. Dort:

1. **Entwicklermodus** oben rechts aktivieren.
2. **Entpackte Erweiterung laden** klicken.
3. Den Ordner `~/.streamseeker/extension/` auswählen.
4. Beim ersten Besuch einer unterstützten Seite den **Zugriff auf die Seite**
   erlauben (über das Puzzle-Symbol). Ohne diese Erlaubnis bleibt die Seite
   unverändert.

Bereits geöffnete Tabs von aniworld.to / s.to danach einmal neu laden.

### Seitenadressen

Ist eine Seite unter ihrer Domain nicht erreichbar, aber unter einer anderen
Adresse (zum Beispiel einer IP), trägst du diese im Popup unter
**Einstellungen → Seitenadressen** ein. Der Browser fragt beim Speichern
einmal nach der Berechtigung für die neue Adresse. Sammlung, Favoriten und
Ordner bleiben dabei unverändert, die Seite behält ihren Namen.

### Optional: TMDb-API-Key für Metadaten

Für Cover, deutsche Beschreibungen und FSK-Badges trägst du deinen
[TMDb-Key](https://www.themoviedb.org/settings/api) in
`~/.streamseeker/config.credentials.json` ein:

```json
{ "tmdb_api_key": "DEIN_KEY" }
```

AniList, Jikan und TVmaze funktionieren ohne Key. Fehlt der TMDb-Key, nutzt
Episeen automatisch die keyfreien Quellen.

## Entwicklung

- **Tests:** `make test` bzw. `pytest`. Kein Test schreibt in das echte
  `~/.streamseeker/`.
- **Popup-Vorschau:** `make popup-preview` liefert das Extension-Popup unter
  `http://127.0.0.1:8899/popup/popup.html` als normale Webseite aus, mit
  Live-Daten des laufenden Daemons. So lässt sich im Browser (auch
  automatisiert) prüfen, was die Extension anzeigt, und Screenshots lassen
  sich erstellen.

## Unterstützte Plattformen

- **AniWorld** (aniworld.to)
- **SerienStream** (s.to)

## Rechtlicher Hinweis

Episeen ist ein privates Open-Source-Projekt zur persönlichen
Organisation: Es zeigt dir, welche Folgen du schon kennst und welche dir noch
fehlen. Es steht in keiner Verbindung zu den unterstützten Seiten.

Du bist selbst dafür verantwortlich, Episeen im Einklang mit dem
geltenden Recht und den Nutzungsbedingungen der jeweiligen Seiten zu
verwenden. Lege insbesondere nur Inhalte lokal ab, zu deren Speicherung du
berechtigt bist. Das Urheberrecht unterscheidet sich je nach Land, und das
Speichern von Inhalten aus offensichtlich rechtswidrigen Quellen ist zum
Beispiel in Deutschland nicht erlaubt. Dieses Projekt ruft ausdrücklich nicht
zu Urheberrechtsverletzungen auf. Der Autor übernimmt keine Haftung für eine
rechtswidrige Nutzung.

## Lizenz

MIT, siehe [LICENSE](LICENSE).
