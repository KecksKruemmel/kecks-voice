<p align="center">
<picture>
  <source media="(prefers-reduced-motion: reduce)" srcset="docs/brand/banner-still.webp">
  <img src="docs/brand/banner.webp" width="100%" alt="KecksVoice">
</picture>
</p>

<p align="center">
  Diktieren in jedes Programm. Die Spracherkennung läuft auf deinem PC.
</p>

<p align="center">
  <img alt="Windows 10 und 11" src="https://img.shields.io/badge/Windows-10%20%7C%2011-ff6a5c?style=flat-square&labelColor=0c0b10&logoColor=white">
  <img alt="Python 3.10 und neuer" src="https://img.shields.io/badge/Python-3.10%2B-ff6a5c?style=flat-square&labelColor=0c0b10&logoColor=white">
  <img alt="Läuft offline" src="https://img.shields.io/badge/L%C3%A4uft-offline-ff6a5c?style=flat-square&labelColor=0c0b10&logoColor=white">
  <img alt="Lizenz MIT" src="https://img.shields.io/badge/Lizenz-MIT-ff6a5c?style=flat-square&labelColor=0c0b10&logoColor=white">
  <a href="https://github.com/KecksKruemmel/kecks-voice/stargazers"><img alt="GitHub Stars" src="https://img.shields.io/github/stars/KecksKruemmel/kecks-voice?logo=github&style=flat-square&labelColor=0c0b10&logoColor=white&color=ff6a5c"></a>
  <a href="https://github.com/KecksKruemmel/kecks-voice/releases"><img alt="Downloads gesamt" src="https://img.shields.io/github/downloads/KecksKruemmel/kecks-voice/total?label=Downloads&style=flat-square&labelColor=0c0b10&logoColor=white&color=ff6a5c"></a>
  <a href="https://github.com/KecksKruemmel/kecks-voice/releases/latest"><img alt="Neueste Version" src="https://img.shields.io/github/v/release/KecksKruemmel/kecks-voice?label=Version&style=flat-square&labelColor=0c0b10&logoColor=white&color=ff6a5c"></a>
</p>

<p align="center">
  <a href="https://github.com/KecksKruemmel/kecks-voice/releases/latest/download/KecksVoice-Setup-2.1.exe"><img src="docs/brand/dl_rose.webp" height="46" alt="KecksVoice herunterladen"></a>
  <a href="https://discord.gg/bPB3p9ranD"><img src="docs/brand/discord.webp" height="46" alt="Discord"></a>
</p>

<p align="center">
  <img src="docs/demo.gif" alt="KecksVoice in Aktion: Taste halten, sprechen, Text wird eingefügt" width="420">
</p>

<br>

## So funktioniert es

Halte die Taste gedrückt (zum Beispiel Shift rechts, frei wählbar) und sprich. Eine kleine Anzeige unten am Bildschirm zeigt deinen Pegel. Sobald du loslässt, steht der Text im aktiven Fenster.

<p align="center">
  <img src="docs/overlay_rec.png" alt="Anzeige während der Aufnahme" width="360">
  &nbsp;
  <img src="docs/overlay_done.png" alt="Anzeige nach dem Einfügen" width="360">
</p>

## Aussehen

<table>
  <tr>
    <td align="center" width="50%"><img src="docs/screenshot_dark.png" alt="KecksVoice im normalen Stil" width="340"><br><sub><b>Normal</b> mit dunklem Theme</sub></td>
    <td align="center" width="50%"><img src="docs/screenshot_retro.png" alt="KecksVoice im Retro Stil" width="340"><br><sub><b>Retro</b></sub></td>
  </tr>
</table>

Stil und Farben stellst du direkt im Fenster unter <i>Einstellungen</i> um. Normal hat 14 Themes, darunter Glas mit dem Acrylic Hintergrund von Windows 11, Retro hat sechs Gehäuse.

## Was drin steckt

* Die Spracherkennung läuft mit [Faster Whisper](https://github.com/SYSTRAN/faster-whisper) auf deiner CPU. Dein Audio bleibt auf dem PC.
* Text landet in Word, Discord, im Browser oder im Code Editor. Deine Zwischenablage bleibt dabei erhalten.
* Füllwörter wie „äh“ und „ähm“ werden entfernt, der Satz beginnt groß.
* Ein lokales [Ollama](https://ollama.com) Modell glättet auf Wunsch Versprecher und Selbstkorrekturen.
* Du siehst jederzeit, ob dein Mikrofon etwas hört und welches gerade aktiv ist.
* Die letzten Diktate stehen im Fenster. Ein Klick kopiert sie erneut.
* Sechs Sprachen für die App: Deutsch, Englisch, Französisch, Spanisch, Polnisch und Türkisch.
* Läuft als Symbol im Infobereich, auf Wunsch startet es mit Windows.
* Erkennt Deutsch und Englisch, mit fester Sprache oder automatisch.

## Schnellstart

<p align="center">
  <a href="https://github.com/KecksKruemmel/kecks-voice/releases/latest/download/KecksVoice-Setup-2.1.exe"><img src="docs/brand/dl_rose.webp" height="46" alt="KecksVoice herunterladen"></a>
</p>

**So installierst du es:**
1. [KecksVoice-Setup-2.1.exe](https://github.com/KecksKruemmel/kecks-voice/releases/latest/download/KecksVoice-Setup-2.1.exe) herunterladen und doppelklicken.
2. Die Installation läuft ohne Administrator-Rechte. Sprache wählen, Weiter, Installieren.
3. Fertig. KecksVoice startet am Ende automatisch.

Kein Python nötig, nur Windows 10 oder 11 und ein Mikrofon. Beim ersten Start lädt die App das Sprachmodell einmalig herunter.

> **Windows blockiert den Installer?** Das passiert, weil die App noch nicht digital signiert ist. Bei der normalen SmartScreen-Warnung klickst du auf **Weitere Informationen** und dann auf **Trotzdem ausführen**. Wenn **Smart App Control** den Installer blockiert, gibt es diesen Knopf nicht. Dann hilft nur, Smart App Control unter *Windows-Sicherheit → App- und Browsersteuerung* auszuschalten (eine Sicherheitseinstellung, die Windows danach nur mit Neuinstallation wieder einschaltet). Alternativ kannst du den Quellcode selbst starten (siehe „Aus dem Quellcode“).

Ältere Versionen und die portable Variante findest du unter [Releases](https://github.com/KecksKruemmel/kecks-voice/releases).

### Aus dem Quellcode

Du brauchst Windows 10 oder 11, Python 3.10 oder neuer und ein Mikrofon.

```bat
git clone https://github.com/KecksKruemmel/kecks-voice.git
cd kecks-voice
python -m pip install -r requirements.txt
python kecksvoice.py
```

Beim ersten Start lädt die App das Sprachmodell einmalig herunter. Danach funktioniert alles offline.

### EXE selbst bauen

```bat
build.bat
```

Den Installer baust du mit Inno Setup 7 aus `installer\KecksVoice.iss`. Ergebnis: `installer\out\KecksVoice-Setup-2.1.exe`.

Danach liegt `dist\KecksVoice.exe` bereit. Auf dem Zielrechner wird kein Python gebraucht.

## Abhängigkeiten

<p align="center">
  <img alt="Python 3.10+" src="https://img.shields.io/badge/Python-3.10%2B-ff6a5c?style=flat-square&labelColor=0c0b10&logoColor=white">
  <img alt="Pakete aus PyPI" src="https://img.shields.io/badge/Pakete-PyPI-ff6a5c?style=flat-square&labelColor=0c0b10&logoColor=white">
  <img alt="Installation per pip" src="https://img.shields.io/badge/Installation-pip-ff6a5c?style=flat-square&labelColor=0c0b10&logoColor=white">
</p>

Alle Pakete installierst du mit einem Befehl aus `requirements.txt`:

```bat
python -m pip install -r requirements.txt
```

<table>
  <tr>
    <th align="left">Paket</th>
    <th align="left">Aufgabe in KecksVoice</th>
    <th align="left">Lizenz</th>
  </tr>
  <tr>
    <td><a href="https://pypi.org/project/faster-whisper/"><b>faster-whisper</b></a></td>
    <td>Spracherkennung, läuft offline auf der CPU</td>
    <td>MIT</td>
  </tr>
  <tr>
    <td><a href="https://pypi.org/project/sounddevice/"><b>sounddevice</b></a></td>
    <td>Mikrofon-Aufnahme</td>
    <td><sub>siehe Projektseite</sub></td>
  </tr>
  <tr>
    <td><a href="https://pypi.org/project/numpy/"><b>numpy</b></a></td>
    <td>Pegel und Audio-Daten</td>
    <td><sub>siehe Projektseite</sub></td>
  </tr>
  <tr>
    <td><a href="https://pypi.org/project/keyboard/"><b>keyboard</b></a></td>
    <td>Globale Taste zum Diktieren</td>
    <td>MIT</td>
  </tr>
  <tr>
    <td><a href="https://pypi.org/project/pyperclip/"><b>pyperclip</b></a></td>
    <td>Text in die Zwischenablage</td>
    <td>BSD</td>
  </tr>
  <tr>
    <td><a href="https://pypi.org/project/pystray/"><b>pystray</b></a></td>
    <td>Symbol im Infobereich</td>
    <td>LGPLv3</td>
  </tr>
  <tr>
    <td><a href="https://pypi.org/project/pillow/"><b>pillow</b></a></td>
    <td>Bilder für Anzeige und Symbol</td>
    <td><sub>siehe Projektseite</sub></td>
  </tr>
</table>

<sub>Zum Bauen der EXE brauchst du zusätzlich `pyinstaller` (siehe `build.bat`).</sub>

## Bedienung

<table>
  <tr><td><b>Diktieren</b></td><td>Taste halten, sprechen, loslassen</td></tr>
  <tr><td><b>Taste ändern</b></td><td>Auf die Tastenkappe klicken und die neue Taste drücken. Esc bricht ab.</td></tr>
  <tr><td><b>Erneut kopieren</b></td><td>Im Verlauf auf einen Eintrag klicken</td></tr>
  <tr><td><b>Fenster schließen</b></td><td>Die App läuft im Infobereich weiter. <i>Beenden</i> schließt sie ganz.</td></tr>
</table>

## Modelle

<table>
  <tr><th align="left">Modell</th><th align="left">Tempo</th><th align="left">Genauigkeit</th></tr>
  <tr><td>Tiny, Base</td><td>sehr schnell</td><td>solide</td></tr>
  <tr><td><b>Small</b> (Standard)</td><td>schnell</td><td>gut</td></tr>
  <tr><td>Medium</td><td>langsamer</td><td>sehr gut</td></tr>
  <tr><td>Large</td><td>langsam</td><td>am besten</td></tr>
</table>

## Nachbearbeitung mit Ollama

1. [Ollama](https://ollama.com) installieren
2. Modell holen: `ollama pull llama3.2`
3. In KecksVoice *Nachbearbeitung mit Ollama* einschalten

Aus „Wir treffen uns um drei, nein, um vier“ wird dann „Wir treffen uns um vier.“

## Einstellungen

Alles wird automatisch in `kecksvoice.json` neben der App gespeichert:

```json
{
  "hotkey": "right shift",
  "model": "small",
  "language": "de",
  "ollama": false,
  "ollama_model": "llama3.2",
  "autostart": false,
  "theme": "dark"
}
```

## Datenschutz

<table>
  <tr><td>Audio</td><td>bleibt auf deinem PC und wird nie gespeichert</td></tr>
  <tr><td>Verlauf</td><td>existiert nur im Arbeitsspeicher und ist nach dem Beenden weg</td></tr>
  <tr><td>Internet</td><td>nur für den einmaligen Modell Download und, falls aktiviert, Ollama auf <code>localhost</code></td></tr>
</table>

## Hilfe und Community

Fragen, Fehler oder Ideen? Auf dem [Kecks Support-Discord](https://discord.gg/bPB3p9ranD) hat KecksVoice ein eigenes Forum. Dort gibt es auch Update-Benachrichtigungen zu neuen Versionen und private Tickets.

## Lizenz

[MIT](LICENSE)

<br>

<p align="center">
  <img src="docs/icon.png" alt="" width="32"><br>
  <sub>Gebaut von Kecks</sub>
</p>
