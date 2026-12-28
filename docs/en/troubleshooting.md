[← Overview](../../README.md)

# Troubleshooting

**English** · [Deutsch](../de/troubleshooting.md)

- [The tray icon does not appear](#the-tray-icon-does-not-appear)
- [The start aborts with "QRhiGles2: Failed to create context"](#the-start-aborts-with-qrhigles2-failed-to-create-context)

## The tray icon does not appear

**On GNOME** you need the extension *AppIndicator and KStatusNotifierItem*, as
GNOME has no tray of its own.

**On Cinnamon, MATE or XFCE with KDE packages installed** a KDE service can get in
the way: it claims to manage tray icons but shows none on these desktops. Keep it
out of your session:

```bash
systemctl --user mask plasma-kded6.service plasma-xdg-desktop-portal-kde.service
# log out and in again, then start webtray (or let autostart do it)
```

The panel's tray and KDE programs keep working. On KDE Plasma itself there is
nothing to do.

### For advanced users

Qt 6 uses the StatusNotifier protocol as soon as the name
`org.kde.StatusNotifierWatcher` exists on the session bus, and only otherwise the
classic XEmbed tray of Cinnamon, MATE and XFCE. Plasma's `kded6` claims that name
on every desktop, usually started through xdg-desktop-portal and
`plasma-xdg-desktop-portal-kde`. Outside KDE there is mostly no panel behind it, so
the icon is registered but never shown. To check:

```bash
# who owns the watcher name?
busctl --user status org.kde.StatusNotifierWatcher        # PID of kded6
# is the watcher object there? (phantom: name yes, object no)
busctl --user tree org.kde.StatusNotifierWatcher          # "No objects discovered"
# is the panel's XEmbed tray alive?
python3 -c "from Xlib import display; d=display.Display(); \
print(hex(d.get_selection_owner(d.intern_atom('_NET_SYSTEM_TRAY_S0')).id))"
```

Verified on a Linux Mint-style Ubuntu with Cinnamon, Plasma 6.6 (kded6 6.24) and
Qt 6.10. Switching off the module `statusnotifierwatcher` in `~/.config/kded6rc`
or `~/.config/kded5rc` did not help with this Plasma version; masking the services
did.

## The start aborts with "QRhiGles2: Failed to create context"

This was seen on X11 right after a system update: the drivers of the running
session no longer match the updated libraries. **Log out and in again**; a reboot is
not needed.

WebTray checks this before it starts. If the graphics card is not available, it
draws without it and prints a notice to the terminal. The check runs on every
start, so the graphics card is used again by itself after the next login.

### For advanced users

The typical output without this check:

```text
QRhiGles2: Failed to create temporary context
ANGLE Display::initialize error 12289: Could not create a backing OpenGL context.
GLOzone not found for unknown
```

On X11, OpenGL contexts come from the GLX extension of the running X server. If its
driver state no longer matches the libraries on disk, every new program fails until
the display server restarts. `WEBTRAY_GL` overrides the check, see
[Environment variables](configuration.md#environment-variables).
