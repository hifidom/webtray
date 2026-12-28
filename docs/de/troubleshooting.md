[← Übersicht](../../README.de.md)

# Problemlösung

[English](../en/troubleshooting.md) · **Deutsch**

- [Das Tray-Symbol erscheint nicht](#das-tray-symbol-erscheint-nicht)
- [Der Start bricht ab mit „QRhiGles2: Failed to create context“](#der-start-bricht-ab-mit-qrhigles2-failed-to-create-context)

## Das Tray-Symbol erscheint nicht

**Unter GNOME** brauchst du die Erweiterung *AppIndicator and
KStatusNotifierItem*, denn GNOME hat keinen eigenen Infobereich.

**Unter Cinnamon, MATE oder XFCE mit installierten KDE-Paketen** kann ein
KDE-Dienst im Weg sein: Er gibt an, Tray-Symbole zu verwalten, zeigt auf diesen
Desktops aber keine an. Halte ihn aus deiner Sitzung heraus (danach ab- und wieder
anmelden):

```bash
systemctl --user mask plasma-kded6.service plasma-xdg-desktop-portal-kde.service
# log out and in again, then start webtray (or let autostart do it)
```

Der Infobereich der Leiste und KDE-Programme funktionieren weiter. Unter KDE Plasma
selbst ist nichts zu tun.

### Für Fortgeschrittene

Qt 6 nutzt das StatusNotifier-Protokoll, sobald es auf dem Sitzungsbus den Namen
`org.kde.StatusNotifierWatcher` gibt, und nur sonst den klassischen XEmbed-Tray von
Cinnamon, MATE und XFCE. `kded6` von Plasma beansprucht diesen Namen auf jedem
Desktop, meist gestartet über xdg-desktop-portal und
`plasma-xdg-desktop-portal-kde`. Außerhalb von KDE steht in der Regel keine Leiste
dahinter: Das Symbol ist angemeldet, wird aber nie gezeigt. So prüfst du es:

```bash
# who owns the watcher name?
busctl --user status org.kde.StatusNotifierWatcher        # PID of kded6
# is the watcher object there? (phantom: name yes, object no)
busctl --user tree org.kde.StatusNotifierWatcher          # "No objects discovered"
# is the panel's XEmbed tray alive?
python3 -c "from Xlib import display; d=display.Display(); \
print(hex(d.get_selection_owner(d.intern_atom('_NET_SYSTEM_TRAY_S0')).id))"
```

Bestätigt auf einem Ubuntu nach Art von Linux Mint mit Cinnamon, Plasma 6.6
(kded6 6.24) und Qt 6.10. Das Modul `statusnotifierwatcher` in `~/.config/kded6rc`
oder `~/.config/kded5rc` abzuschalten, half bei dieser Plasma-Version nicht, das
Maskieren der Dienste schon.

## Der Start bricht ab mit „QRhiGles2: Failed to create context“

Das trat unter X11 direkt nach einer Systemaktualisierung auf: Die Treiber der
laufenden Sitzung passen nicht mehr zu den neuen Bibliotheken. **Melde dich ab und
wieder an**; ein Neustart ist nicht nötig.

WebTray prüft das vor dem Start. Steht die Grafikkarte nicht zur Verfügung, zeichnet
es ohne sie und schreibt einen Hinweis ins Terminal. Geprüft wird bei jedem Start,
nach der nächsten Anmeldung wird die Grafikkarte also von selbst wieder genutzt.

### Für Fortgeschrittene

Die typische Ausgabe ohne diese Prüfung:

```text
QRhiGles2: Failed to create temporary context
ANGLE Display::initialize error 12289: Could not create a backing OpenGL context.
GLOzone not found for unknown
```

Unter X11 kommen OpenGL-Kontexte aus der GLX-Erweiterung des laufenden X-Servers.
Passt dessen Treiberstand nicht mehr zu den Bibliotheken auf der Festplatte,
scheitert jedes neue Programm, bis der Anzeigeserver neu startet. `WEBTRAY_GL`
übergeht die Prüfung, siehe
[Umgebungsvariablen](configuration.md#umgebungsvariablen).
