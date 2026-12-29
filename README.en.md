# Indigo Glass

[Русский](README.md) · [Credits and upstream links](CREDITS.md) · **2.0.0-beta.1**

A dark KDE Plasma 6 theme with a translucent panel, rounded surfaces, blue folder icons, a Konsole palette and adjustable System Settings opacity. The installer runs as your desktop user. It never installs system packages, downloads dependencies or compiles a KWin plugin.

Apps without an Indigo icon use your previous icon theme. The interface and installer messages are currently in Russian.

![System Settings opacity control](docs/panel.png)

## Quick start

Download and extract the source archive, then open a terminal in the folder containing `install.py`. Use Python 3.10+ in a running Plasma session. Save your changes and close System Settings first.

```bash
python3 install.py doctor
python3 install.py install
```

The first command reports capabilities. The second applies `portable`. Reopen applications to refresh their appearance. Existing Indigo v1 installations are detected and left alone. There is no in-place migration from v1. A separate KDE user profile is suitable for trying v2.

## Profiles

| Profile | Appearance | Requirements |
|---|---|---|
| `portable` | Plasma styling, translucent panel and popups, file and app icons, Konsole, cursor when available and System Settings opacity | KDE Plasma 6.3+ in the 6.x series, KWin, busctl, kreadconfig6, kwriteconfig6, plasma-apply-desktoptheme |
| `frost` | Adds translucent Qt Widgets, Dolphin, menu styling and a more transparent terminal | Qt 6 Kvantum, KvMojave, stock Dolphin desktop file. Blur depends on your compositor settings |
| `glass` | Adds refraction, Aurorae borders, a floating panel with shorter clock and compact tray, an Alt+Tab switcher and lock wallpaper | Plasma and KWin 6.8.x on Wayland, a matching [Glass plugin](https://github.com/4v3ngR/kwin-effects-glass/releases), Aurorae, a single editable bottom panel with the stock tray and digital clock |

Pick one profile. To switch, first undo the current one. For example, on a compatible desktop the full setup can be requested with

```bash
python3 install.py install --profile glass --wallpaper --width 95 --widgets
```

- `--wallpaper` opts into replacing static wallpapers for the active activity. Desktop wallpaper is kept by default.
- `--width` sets panel width from 40 to 100 percent for glass. The default is 95. Both other profiles keep the layout.
- `--opacity` sets System Settings opacity between 78 and 96 percent. Default 86. Text and icons are also affected.
- `--widgets` adds panel sensors, quick controls, graphs, task animations and an on-screen indicator. This needs Plasma and KWin 6.8.x on Wayland with a bottom panel, CPU and GPU temperature sensors in ksystemstats and the Plasma volume, brightness and media modules. The lowest available GPU sensor index is used. The feature uses private Plasma APIs and may restart Plasma Shell once.

## Distribution targets

| Family | Qt 6 Kvantum hints for frost and glass |
|---|---|
| Arch Linux, CachyOS, EndeavourOS, Manjaro | pacman · `kvantum` |
| Fedora KDE Plasma Desktop | dnf · `kvantum` and `kvantum-data` |
| Debian KDE, Kubuntu | apt · `qt-style-kvantum` and `qt-style-kvantum-themes`. Check Qt 6 support. Some releases use `qt6-style-` names |
| openSUSE Tumbleweed KDE | `zypper install kvantum-qt6 kvantum-themes` (includes KvMojave) |

| System and session | Version eligibility |
|---|---|
| Ubuntu Desktop with GNOME | Unsupported. Log into KDE Plasma with KWin |
| Ubuntu / Kubuntu 22.04 and 24.04 with stock Plasma 5 | Unsupported |
| Ubuntu / Kubuntu 26.04 with Plasma and KWin 6.6.4 | `portable` and `frost` with their dependencies |
| Any distribution with Plasma and KWin 6.8.x on Wayland | Also eligible for `glass` and `--widgets` subject to the requirements above |

**Ubuntu 26.04 test.** The `frost` installation succeeded in a live Plasma/KWin 6.6.4 Wayland session on Ubuntu Base with Kubuntu packages in QEMU. The nested session used QPainter software rendering. The Glass effect did not load without hardware OpenGL. Both the full `glass` profile and `--widgets` still require 6.8.x on Wayland.

If Xcursor does not search the user's icon directory, the installer keeps the current cursor and continues.

For `frost`, check `apt policy qt-style-kvantum qt-style-kvantum-themes dolphin` (Universe) and run `python3 install.py doctor`.

Actual Qt paths and Plasma versions determine eligibility. Check the installed plugin release against your KWin version. The probe only checks whether KWin lists the effect. GNOME, Cinnamon, Xfce and Plasma 5 are outside the target.

## Management

Run `python3 install.py` with one of these actions.

| Action | Purpose |
|---|---|
| `status` | Report the active Plasma style and installation state. A temporary KWin script can inspect System Settings opacity over session D-Bus. |
| `panel` | Preview and change System Settings opacity. Falls back to a console menu when the Qt 6 QML runner is unavailable. The rollback button here only removes the System Settings changes. |
| `export` | Create a runnable ZIP in your home directory containing installer code and selected options. Run that archive with `install` on the target machine. User files and rollback state stay local. |
| `undo` | Reverse the v2 install. Keep the state directory until rollback finishes. Base style assets, the bundled wallpaper and backup copies may remain. |

State uses `~/.local/state/cachy-indigo` or the corresponding XDG path. A failure during installation triggers a rollback attempt in reverse order. Run `undo` again after an interruption. Later edits can cause conflicts.

## Build and verification

```bash
python3 install.py build
python3 dist/IndigoGlass.zip doctor
python3 tests/run.py
```

The ZIP runs directly with Python. Tests also require Node.js and a non-root Linux user. They simulate desktop commands and D-Bus in an isolated home, including installation, export and rollback for all three profiles.

## License

© 2026 KIRA-java. Indigo Glass code, documentation and original artwork are available under the [MIT License](LICENSE). [External components](CREDITS.md) retain their own licenses.
