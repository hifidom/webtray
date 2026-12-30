[← Übersicht](../../README.de.md)

# Konfiguration

[English](../en/configuration.md) · **Deutsch**

Was du im Alltag brauchst, stellst du in der
[Oberfläche](usage.md#seiten-verwalten) ein. Diese Seite richtet sich an
Fortgeschrittene: wo WebTray seine Daten ablegt und was du mit Dateien erreichst.

- [Speicherorte](#speicherorte)
- [Die Einstellungsdatei](#die-einstellungsdatei)
- [URL-Dateien](#url-dateien)
- [Umgebungsvariablen](#umgebungsvariablen)

## Speicherorte

| Was | Pfad |
|---|---|
| Einstellungen | `~/.config/webtray/webtray.json` |
| URL-Dateien | `~/.config/webtray/urls/` |
| Sitzungen (Profil, Cookies) | `~/.local/share/webtray` |
| Favicon-Cache | `~/.cache/webtray/favicons` |
| Start bei der Anmeldung | `~/.config/autostart/webtray.desktop` |

## Die Einstellungsdatei

`webtray.json` ist einfaches JSON und darf gelesen und bearbeitet werden. Beende
WebTray vorher, denn das Programm schreibt beim Beenden seinen Stand in die Datei.

```json
{
  "version": 2,
  "autostart": true,
  "on_top": false,
  "window": {"x": 955, "y": 172, "width": 1594, "height": 508,
             "maximized": false, "zoom": 1.0},
  "sites": [
    {
      "url": "https://example.org",
      "title": "Example", "icon": "/home/me/icon.png",
      "x": 100, "y": 100, "width": 1200, "height": 800,
      "maximized": false, "zoom": 1.1
    },
    {"url": "https://just-configured.example"}
  ]
}
```

| Feld | Bedeutung |
|---|---|
| `autostart` | *Start on login* |
| `on_top` | *Keep window on top*, für alle Seitenfenster |
| `window` | Größe, Position und Zoom für Seiten ohne eigene Werte |
| `sites` | die Seiten in der Reihenfolge der Tray-Symbole |
| `file_sites` | Größe, Position und Zoom der Seiten aus [URL-Dateien](#url-dateien) |

Ein Eintrag in `sites` braucht nur seine `url`. Titel, Symbol, Fenster und Zoom
kommen hinzu, wenn sie vom Standard abweichen, ebenso `"reload": false` für eine
Seite, die beim Öffnen nicht neu geladen werden soll.

Jeder Schreibvorgang ist atomar. Eine unlesbare Datei bleibt als
`webtray.json.corrupt` erhalten; WebTray startet dann mit leerer Konfiguration, und
der About-Dialog weist darauf hin. Dateien früherer Versionen, auch die alte
`webtray.conf`, werden beim ersten Start umgewandelt.

## URL-Dateien

Jede Datei in `~/.config/webtray/urls/`, die eine Adresse enthält, wird zum
Tray-Symbol. So können auch andere Programme oder Skripte Seiten hinzufügen:

```bash
echo "https://example.org" > ~/.config/webtray/urls/example.url
```

- Die Datei enthält eine Zeile mit der Adresse oder eine Zeile `URL=…` wie in
  `.url`-Dateien von Windows und in `.desktop`-Verknüpfungen.
- Den Namen bestimmst du, empfohlen ist `.url`. Versteckte Dateien, Sicherungen
  und temporäre Dateien werden übergangen.
- WebTray beobachtet den Ordner: Symbole kommen und gehen mit den Dateien, ohne
  Neustart. Wird eine Datei entfernt, schließt sich ihr Fenster.
- Diese Seiten stehen nicht unter *Configure URLs*. Ist eine Seite an beiden Orten
  vorhanden, gilt die dort eingerichtete.

## Umgebungsvariablen

| Variable | Wirkung |
|---|---|
| `WEBTRAY_GL=software` | immer ohne Grafikkarte zeichnen |
| `WEBTRAY_GL=gpu` | immer die Grafikkarte nutzen, auch wenn die Prüfung beim Start scheitert |
| `WEBTRAY_DEBUG=1` | Meldungen der Webseiten und der Web-Engine im Terminal ausgeben |

Worum es bei der Prüfung geht, steht unter
[Problemlösung](troubleshooting.md#der-start-bricht-ab-mit-qrhigles2-failed-to-create-context).
