[← Übersicht](../../README.de.md)

# Bedienung

[English](../en/usage.md) · **Deutsch**

Diese Seite führt durch WebTray: wie du deine erste Seite hinzufügst, mit den
Fenstern arbeitest und Titel und Symbole anpasst. Die Oberfläche ist englisch,
die Bezeichnungen stehen hier so, wie du sie im Programm siehst.

- [Die erste Seite](#die-erste-seite)
- [Seiten öffnen und ausblenden](#seiten-öffnen-und-ausblenden)
- [Das Tray-Menü](#das-tray-menü)
- [Seiten verwalten](#seiten-verwalten)
- [Titel, Symbol und Neuladen](#titel-symbol-und-neuladen)
- [Tastenkürzel](#tastenkürzel)
- [Befehlszeile](#befehlszeile)
- [Über WebTray](#über-webtray)

## Die erste Seite

![Der erste Start: das WebTray-Symbol im Tray und der leere Dialog „Configure URLs“](../images/first-start.webp)

Nach dem ersten Start liegt das WebTray-Symbol im Tray. Ein Klick darauf öffnet
*Configure URLs*. Wähle *Add* und gib eine Adresse ein, zum Beispiel
`example.org`; `https://` setzt WebTray davor. Verlässt du den Dialog mit *Close*,
hat die Seite ein eigenes Tray-Symbol, und das WebTray-Symbol macht ihr Platz.

## Seiten öffnen und ausblenden

![Eine Seite im eigenen Fenster, zwei Symbole im Tray](../images/desktop.webp)

Ein Linksklick auf ein Tray-Symbol öffnet die Seite in ihrem eigenen Fenster, ein
weiterer blendet es aus. Die Seite läuft im Hintergrund weiter, samt Anmeldung.
Öffnest du sie wieder, wird sie anfangs neu geladen; das kannst du
[je Seite ausschalten](#titel-symbol-und-neuladen). Auch der Knopf ✕ und `Strg+W`
blenden das Fenster nur aus. Beenden kannst du WebTray mit *Quit* im Tray-Menü.

- **Nebeneinander:** Jede Seite hat ihr eigenes Fenster, und es können beliebig
  viele offen sein.
- **Größe, Position und Zoom** merkt sich WebTray je Seite.
- **Fensterliste:** Die Fenster bitten die Leiste, sie nicht aufzuführen, denn sie
  haben ja schon ihr Tray-Symbol. Die meisten Leisten halten sich daran; die
  Fensterliste von Cinnamon zeigt sie trotzdem, mit dem Symbol der Seite.

![Der Hinweis über einem Tray-Symbol mit Name und Adresse der Seite](../images/hover.webp)

Welches Symbol gehört zu welcher Seite? Lass den Mauszeiger darauf ruhen, und ein
Hinweis nennt Name und Adresse.

## Das Tray-Menü

![Das Menü eines Tray-Symbols](../images/menu.webp)

Ein Rechtsklick auf ein beliebiges Tray-Symbol öffnet das Menü. Es ist bei allen
Symbolen gleich:

| Eintrag | Wirkung |
|---|---|
| Configure URLs... | Seiten verwalten |
| About WebTray | Version, Tastenkürzel und Speicherorte |
| Start on login | WebTray zusammen mit dem Desktop starten |
| Keep window on top | alle Seitenfenster über anderen Fenstern halten |
| Quit | WebTray beenden |

## Seiten verwalten

![Der Dialog „Configure URLs“ mit zwei Seiten](../images/configure.webp)

*Configure URLs* listet deine Seiten auf. *Add* (hinzufügen) und *Edit*
(bearbeiten) öffnen den Editor, ein Doppelklick auf einen Eintrag ebenso. *Up* und
*Down* ändern die Reihenfolge, die auch für die Tray-Symbole gilt. Verlasse den
Dialog mit *Close*, damit die Änderungen an der Liste wirksam werden. `Esc` oder
das ✕ des Fensters verwirft sie.

Entfernst du eine Seite mit *Remove*, schließt sich ihr Fenster, und Titel, Symbol
und Fenstergröße werden vergessen.

## Titel, Symbol und Neuladen

![Der Dialog „Edit URL“ mit Adresse, Titel, Symbol und der Option zum Neuladen](../images/editor.webp)

- **Title:** dein Name für die Seite. Er steht im Hinweis über dem Tray-Symbol und
  als Titel des Fensters. Bleibt das Feld leer, gilt der Titel der Seite.
- **Icon:** ein eigenes Bild (PNG, SVG, ICO und andere) für Tray und Fenster.
  *None* kehrt zum Favicon der Seite zurück.
- **Reload the page when opening it:** lädt die Seite bei jedem Öffnen neu und ist
  anfangs eingeschaltet, damit du immer den aktuellen Stand siehst. Schalte es für
  Seiten aus, die genau so bleiben sollen, wie du sie verlassen hast, etwa ein Chat
  oder ein halb geschriebener Text.

Das Favicon wird nach dem ersten Laden gespeichert, die Symbole erscheinen also
auch ohne Internetverbindung. Hat eine Seite ein neues Symbol, lade sie mit `F5`
neu; das Tray-Symbol zieht nach.

### Für Fortgeschrittene

- Für das Symbol nutzt WebTray die Größen in der ICO-Datei der Seite, größere
  Bilder, die sie angibt (SVG, `<link rel="icon" sizes>`, apple-touch-icon,
  Web-App-Manifest), und, wenn die Seite keines anbietet, den Favicon-Dienst von
  Google.

## Tastenkürzel

| Tasten | Wirkung |
|---|---|
| `Strg` + `+` | vergrößern |
| `Strg` + `-` | verkleinern |
| `Strg` + `0` | Zoom zurücksetzen |
| `F5` oder `Strg` + `R` | Seite und Tray-Symbol neu laden |
| `Strg` + `W` | Fenster ausblenden |

## Befehlszeile

Das laufende WebTray lässt sich aus jeder Shell steuern, zum Beispiel aus einem
Skript oder über ein Tastenkürzel deines Desktops:

```bash
webtray open <url>      # Seite zeigen, auch eine nicht eingerichtete
webtray close [url]     # alle Fenster ausblenden oder nur das dieser Seite
webtray toggle [url]    # zeigen oder ausblenden, wie ein Klick auf das Symbol
```

Auch hier kannst du `https://` weglassen. Ein Befehl erreicht das Fenster einer
eingerichteten Seite auch in anderer Schreibweise, zum Beispiel mit
ausgeschriebenem Standard-Port, mit `/` am Ende oder mit nacktem Rechnernamen bei
einer als `http://` eingerichteten Seite. Eine nicht eingerichtete Seite öffnet
sich nur für dieses eine Mal: Sie bekommt kein Tray-Symbol, und in den
Einstellungen wird nichts über sie gespeichert.

### Für Fortgeschrittene

- Die Befehle erreichen nur ein laufendes WebTray, sie starten keines. Der
  Rückgabewert ist **0**, wenn der Befehl zugestellt wurde, **1**, wenn WebTray
  nicht läuft, und **2** bei falschem Aufruf.
- `webtray` ohne Argumente startet das Programm. Läuft es schon, werden seine
  Fenster gezeigt oder ausgeblendet.

## Über WebTray

![Der Dialog „About WebTray“ mit Version, Tastenkürzeln, Befehlen und Speicherorten](../images/about.webp)

*About WebTray* im Tray-Menü zeigt die Version, alle Tastenkürzel und Befehle, die
Versionen von Web-Engine und Qt sowie die Speicherorte deiner Daten. Gib die
Versionen bitte an, wenn du einen Fehler meldest.
