<p align="center">
  <img src="extension/icons/streamseeker-master.svg" alt="Episeen-Logo: Fernseher mit Haken" width="96"/>
</p>

# EPISEEN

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
    - [Schritt 1: Programm installieren](#schritt-1-programm-installieren)
    - [Schritt 2: Erweiterung im Browser hinzufügen](#schritt-2-erweiterung-im-browser-hinzufügen)
    - [Aktualisieren](#aktualisieren)
    - [Deinstallieren](#deinstallieren)
    - [Wenn etwas nicht klappt](#wenn-etwas-nicht-klappt)
- [Einstellungen](#einstellungen)
    - [Datenablage](#datenablage)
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
`~/.episeen/`.

Das Projekt hieß früher StreamSeeker. Wer es schon installiert hat, führt
einfach die Installationszeile unten aus: Der Datenordner zieht von
`~/.streamseeker/` nach `~/.episeen/` um, die Erweiterung im Browser läuft
ohne neues Laden weiter, und der alte Befehl `streamseeker` geht bis
Version 1.0 weiterhin.

Wer lieber ohne Browser arbeitet: Alles geht auch über die Kommandozeile
(`episeen --help`).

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

Episeen hat zwei Teile: ein kleines Programm, das unsichtbar im Hintergrund
läuft, und die Erweiterung für deinen Browser (Chrome, Brave, Edge oder ein
anderer Chromium-Browser). Du brauchst keine Vorkenntnisse und keine
Administratorrechte, alles landet in deinem Benutzerordner. Rechne mit etwa
fünf Minuten.

### Schritt 1: Programm installieren

Du kopierst eine Zeile in ein Befehlsfenster und drückst Enter. Den Rest
erledigt das Installationsprogramm.

#### Windows

1. Auf **Start** klicken, `PowerShell` eintippen und **Windows PowerShell**
   öffnen.
2. Diese Zeile kopieren, mit einem **Rechtsklick** in das Fenster einfügen
   und **Enter** drücken:

   ```powershell
   irm https://raw.githubusercontent.com/Denfie/episeen/main/install/install.ps1 | iex
   ```

#### macOS

1. **Terminal** öffnen: `Cmd` + `Leertaste` drücken, `Terminal` eintippen,
   **Enter**.
2. Diese Zeile kopieren, mit `Cmd` + `V` einfügen und **Enter** drücken:

   ```sh
   curl -fsSL https://raw.githubusercontent.com/Denfie/episeen/main/install/install.sh | sh
   ```

#### Linux

1. Ein **Terminal** öffnen (bei vielen Systemen `Strg` + `Alt` + `T`).
2. Diese Zeile mit `Strg` + `Umschalt` + `V` einfügen und **Enter** drücken:

   ```sh
   curl -fsSL https://raw.githubusercontent.com/Denfie/episeen/main/install/install.sh | sh
   ```

   Meldet das Terminal, dass `curl` fehlt, nimm diese Zeile:

   ```sh
   wget -qO- https://raw.githubusercontent.com/Denfie/episeen/main/install/install.sh | sh
   ```

Das Installationsprogramm

- installiert [uv](https://docs.astral.sh/uv/), ein Werkzeug, das Episeen
  samt passendem Python bereitstellt (ein vorhandenes Python bleibt
  unverändert),
- installiert Episeen,
- startet den Hintergrunddienst und richtet ihn so ein, dass er bei jeder
  Anmeldung von selbst startet,
- legt die Browser-Erweiterung in den Ordner `.episeen/extension` in
  deinem Benutzerordner und öffnet diesen Ordner.

Wer vorher nachlesen möchte, was genau passiert: Die Skripte liegen unter
[install/](install/).

### Schritt 2: Erweiterung im Browser hinzufügen

Die Erweiterung steht nicht im Chrome Web Store. Du fügst sie deshalb einmal
selbst hinzu:

1. Diese Adresse in die Adresszeile des Browsers eingeben und **Enter**
   drücken:
   - Chrome: `chrome://extensions`
   - Brave: `brave://extensions`
   - Edge: `edge://extensions`
2. Den Schalter **Entwicklermodus** einschalten (Chrome und Brave: oben
   rechts, Edge: links).
3. **Entpackte Erweiterung laden** klicken und den Ordner `extension`
   wählen, den das Installationsprogramm geöffnet hat:
   - Windows: `C:\Users\<dein Name>\.episeen\extension`
   - macOS: `/Users/<dein Name>/.episeen/extension`. Der Ordner ist
     versteckt: Im Auswahlfenster `Cmd` + `Umschalt` + `G` drücken und
     `~/.episeen/extension` eingeben.
   - Linux: `/home/<dein Name>/.episeen/extension`. Versteckte Ordner
     zeigt `Strg` + `H`.
4. Über das **Puzzle-Symbol** neben der Adresszeile die Erweiterung
   **anheften**, damit das EPISEEN-Logo immer zu sehen ist.
5. Eine Serie auf aniworld.to oder s.to öffnen. Fragt der Browser nach dem
   Zugriff auf die Seite, erlauben. Schon offene Tabs dieser Seiten einmal neu
   laden.

Manche Browser erinnern beim Start daran, dass eine Erweiterung im
Entwicklermodus aktiv ist. Diesen Hinweis kannst du schließen.

### Aktualisieren

Dieselbe Zeile wie bei der Installation noch einmal ausführen. Die
Erweiterung im Browser lädt sich danach innerhalb weniger Minuten von selbst
neu.

### Deinstallieren

In PowerShell bzw. im Terminal:

```sh
episeen uninstall
uv tool uninstall episeen
```

Danach die Erweiterung unter `chrome://extensions` (bzw. `brave://` oder
`edge://`) entfernen. Deine Sammlung bleibt im Ordner `.episeen`
erhalten; `episeen uninstall --purge` löscht auch sie.

### Wenn etwas nicht klappt

- **Das Popup meldet, dass der Hintergrunddienst nicht erreichbar ist:** die
  Installationszeile noch einmal ausführen oder in PowerShell bzw. im
  Terminal `episeen daemon start` eingeben.
- **Der Befehl `episeen` wird nicht gefunden:** das Fenster schließen
  und ein neues öffnen.
- Protokolle liegen im Ordner `.episeen/logs` in deinem Benutzerordner.

## Einstellungen

### Datenablage

Episeen legt alle Daten unter `~/.episeen/` ab: Sammlung,
Favoriten, Metadaten, Cover, Einstellungen und Logs. Folgen, die du lokal in
deine Sammlung aufnimmst, liegen im Sammlungsordner darunter; einen anderen
Ordner legst du in `~/.episeen/config.json` über `output_folder` fest.
Der Basispfad lässt sich über die Umgebungsvariable `EPISEEN_HOME` umbiegen.

Für die lokale Ablage von Folgen in der Sammlung braucht Episeen
zusätzlich [FFmpeg](https://ffmpeg.org): unter Windows
`winget install Gyan.FFmpeg`, unter macOS `brew install ffmpeg`, unter Linux
zum Beispiel `sudo apt install ffmpeg`.

### Seitenadressen

Ist eine Seite unter ihrer Domain nicht erreichbar, aber unter einer anderen
Adresse (zum Beispiel einer IP), trägst du diese im Popup unter
**Einstellungen → Seitenadressen** ein. Der Browser fragt beim Speichern
einmal nach der Berechtigung für die neue Adresse. Sammlung, Favoriten und
Ordner bleiben dabei unverändert, die Seite behält ihren Namen.

### Optional: TMDb-API-Key für Metadaten

Für Cover, deutsche Beschreibungen und FSK-Badges trägst du deinen
[TMDb-Key](https://www.themoviedb.org/settings/api) in
`~/.episeen/config.credentials.json` ein:

```json
{ "tmdb_api_key": "DEIN_KEY" }
```

AniList, Jikan und TVmaze funktionieren ohne Key. Fehlt der TMDb-Key, nutzt
Episeen automatisch die keyfreien Quellen.

## Entwicklung

Aus dem Quellcode, mit Tests:

```bash
git clone https://github.com/Denfie/episeen.git
cd episeen
python3 -m venv .venv
source .venv/bin/activate               # Linux / macOS
# .\.venv\Scripts\activate              # Windows
pip install -e '.[dev]'
episeen install-extension --link   # Extension direkt aus dem Repo
episeen daemon start
```

- **Tests:** `make test` bzw. `pytest`. Kein Test schreibt in das echte
  `~/.episeen/`.
- **Installationsprogramme testen:** `EPISEEN_SOURCE=dist/<paket>.whl sh
  install/install.sh` installiert ein lokal gebautes Paket (`uv build
  --wheel -o dist`); `EPISEEN_NO_SERVICE=1` lässt den Hintergrunddienst aus.
  Zum gefahrlosen Ausprobieren eignet sich ein Container.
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
