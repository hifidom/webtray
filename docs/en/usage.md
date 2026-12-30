[← Overview](../../README.md)

# User guide

**English** · [Deutsch](../de/usage.md)

This page guides you through WebTray: how to add your first page, work with the
windows and adapt titles and icons.

- [The first page](#the-first-page)
- [Opening and hiding pages](#opening-and-hiding-pages)
- [The tray menu](#the-tray-menu)
- [Managing pages](#managing-pages)
- [Title, icon and reloading](#title-icon-and-reloading)
- [Keyboard shortcuts](#keyboard-shortcuts)
- [Command line](#command-line)
- [About WebTray](#about-webtray)

## The first page

![The first start: the WebTray icon in the tray and the empty dialog Configure URLs](../images/first-start.webp)

After the first start the WebTray icon sits in the tray. Click it to open
*Configure URLs*, choose *Add* and enter an address, for example `example.org`.
WebTray puts `https://` in front. Once you leave the dialog with *Close*, the
page has its own tray icon, and the WebTray icon makes room for it.

## Opening and hiding pages

![A page in its own window, two icons in the tray](../images/desktop.webp)

A left click on a tray icon opens the page in its own window; another click hides
it. The page keeps running in the background, logins included. By default it is
reloaded when you open it again; you can
[switch that off for each page](#title-icon-and-reloading). The ✕ button and `Ctrl+W` also only hide the window.
To end WebTray, choose *Quit* in the tray menu.

- **Side by side:** every page has its own window, and as many as you like can be
  open.
- **Size, position and zoom** are remembered for each page.
- **Taskbar:** the windows ask the panel not to list them, as they already have
  their tray icon. Most panels follow that; Cinnamon's window list shows them
  anyway, with the icon of the page.

![The note above a tray icon with the name and address of the page](../images/hover.webp)

Not sure which icon is which? Rest the pointer on it, and a note shows the name
and address of the page.

## The tray menu

![The menu of a tray icon](../images/menu.webp)

A right click on any tray icon opens the menu. It is the same for all icons:

| Entry | Effect |
|---|---|
| Configure URLs... | manage the pages |
| About WebTray | version, shortcuts and storage locations |
| Start on login | start WebTray together with the desktop |
| Keep window on top | keep all page windows above other windows |
| Quit | end WebTray |

## Managing pages

![The dialog Configure URLs with two pages](../images/configure.webp)

*Configure URLs* lists your pages. *Add* and *Edit* open the editor; a
double-click on an entry does too. *Up* and *Down* change the order, which is also
the order of the tray icons. Finish with *Close* so that the changes to the list
take effect. `Esc` or the window's ✕ discards them.

If you remove a page, its window closes, and its title, icon and window size are
forgotten.

## Title, icon and reloading

![The dialog Edit URL with address, title, icon and the reload option](../images/editor.webp)

- **Title:** your name for the page. It appears in the note above the tray icon
  and as the window title. Left empty, the page's own title is used.
- **Icon:** a picture of your own (PNG, SVG, ICO and others) for the tray and the
  window. *None* goes back to the favicon of the site.
- **Reload the page when opening it:** on by default, so you always see the
  current state. Switch it off for pages that should stay exactly as you left
  them, such as a chat or a half-written text.

The favicon is stored after the first fetch, so the icons also appear without an
internet connection. If a site has a new icon, reload the page with `F5`; the
tray icon follows.

### For advanced users

- For the icon WebTray uses the sizes in the site's ICO file, larger pictures the
  page declares (SVG, `<link rel="icon" sizes>`, apple-touch-icon, web app
  manifest) and, if the site offers none, Google's favicon service.

## Keyboard shortcuts

| Shortcut | Action |
|---|---|
| `Ctrl` + `+` | zoom in |
| `Ctrl` + `-` | zoom out |
| `Ctrl` + `0` | reset zoom |
| `F5` or `Ctrl` + `R` | reload the page and its tray icon |
| `Ctrl` + `W` | hide the window |

## Command line

The running WebTray can be controlled from any shell, for example from a script or
a keyboard shortcut of your desktop:

```bash
webtray open <url>      # show a page, even one that is not configured
webtray close [url]     # hide all windows, or only that page's window
webtray toggle [url]    # show or hide, like a click on the tray icon
```

`https://` may be left out here, too. A command reaches the window of a
configured page even when you write its URL differently, for example with
the default port spelled out, a `/` at the end, or a bare host name for a
page configured as `http://`. A page that is not configured opens just for
this once: it gets no tray icon, and nothing about it is written to the settings.

### For advanced users

- The commands only reach a running WebTray; they do not start one. The exit code
  is **0** when the command was delivered, **1** when WebTray is not running and
  **2** for a usage error.
- `webtray` without arguments starts the program. If it is already running, its
  windows are shown or hidden.

## About WebTray

![The dialog About WebTray with version, shortcuts, commands and storage locations](../images/about.webp)

*About WebTray* in the tray menu shows the version, all shortcuts and commands,
the versions of the web engine and Qt, and where your data is stored. Please add
the versions to a bug report.
