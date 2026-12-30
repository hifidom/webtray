[← Overview](../../README.md)

# Configuration

**English** · [Deutsch](../de/configuration.md)

You set up everything you need every day in the
[user interface](usage.md#managing-pages). This page is for advanced users: where
WebTray stores its data, and what you can do with files.

- [Storage locations](#storage-locations)
- [The settings file](#the-settings-file)
- [URL files](#url-files)
- [Environment variables](#environment-variables)

## Storage locations

| What | Path |
|---|---|
| Settings | `~/.config/webtray/webtray.json` |
| URL files | `~/.config/webtray/urls/` |
| Sessions (profile, cookies) | `~/.local/share/webtray` |
| Favicon cache | `~/.cache/webtray/favicons` |
| Start on login | `~/.config/autostart/webtray.desktop` |

## The settings file

`webtray.json` is plain JSON and meant to be read and edited. End WebTray before
you edit it, as the program writes its own state to the file when it quits.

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

| Field | Meaning |
|---|---|
| `autostart` | *Start on login* |
| `on_top` | *Keep window on top*, for all page windows |
| `window` | size, position and zoom for pages without their own |
| `sites` | the pages in the order of the tray icons |
| `file_sites` | size, position and zoom of the pages from [URL files](#url-files) |

Each entry in `sites` needs only its `url`. Title, icon, window and zoom are added
when they differ from the default, and so is `"reload": false` for a page that is
not to be reloaded when opened.

Every write is atomic. A file that cannot be read is kept as
`webtray.json.corrupt`; WebTray then starts with an empty configuration, and the
About dialog says so. Files of earlier versions, including the old `webtray.conf`,
are converted on the first start.

## URL files

Every file in `~/.config/webtray/urls/` that contains an address becomes a tray
icon. That way other programs or scripts can add pages:

```bash
echo "https://example.org" > ~/.config/webtray/urls/example.url
```

- The file contains a line with the address, or a line `URL=…` as in Windows
  `.url` files and `.desktop` links.
- You choose the name; `.url` is recommended. Hidden files, backups and temporary
  files are ignored.
- WebTray watches the folder: icons appear and disappear with the files, without a
  restart. If a file is removed, its window closes.
- These pages are not listed under *Configure URLs*. If a page is in both places,
  the configured one counts.

## Environment variables

| Variable | Effect |
|---|---|
| `WEBTRAY_GL=software` | always draw without the graphics card |
| `WEBTRAY_GL=gpu` | always use the graphics card, even if the check at the start fails |
| `WEBTRAY_DEBUG=1` | print messages of the web pages and the web engine to the terminal |

What the check is about is described under
[Troubleshooting](troubleshooting.md#the-start-aborts-with-qrhigles2-failed-to-create-context).
