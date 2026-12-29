# Indigo Glass · credits

[KIRA-java](https://github.com/KIRA-java) created Indigo Glass with assistance from ChatGPT. The [MIT License](LICENSE) covers the project's own code, documentation and original artwork, including the Indigo wallpaper, Xcursor set, SVG decorations, folder and application icons, and illustrated settings panel.

## External components

These dependencies retain their own licenses. The release does not redistribute them. Product names identify compatible software.

- KDE Plasma, KWin, KConfig tools, Qt 6 and systemd's busctl provide desktop integration. The installer uses Python 3. Tests also use Node.js.
- Applications such as Dolphin and Konsole are configured locally. Missing application icons come from the user's existing icon theme.
- The frost and glass profiles use Qt 6 Kvantum and KvMojave. The installer derives local variants from the installed KvMojave SVG and configuration. Their upstream terms still apply.
- The glass profile additionally requires Aurorae and a compatible KWin Glass effect installed separately.

## Upstream references

- [KDE Plasma scripting](https://develop.kde.org/docs/plasma/scripting/)
- [KWin 6.7 rule book](https://github.com/KDE/kwin/blob/v6.7.0/src/rulebooksettings.cpp) and [KWin 6.8 rule book](https://github.com/KDE/kwin/blob/v6.8.4/src/rulebooksettings.cpp)
- [Qt 6 library paths](https://doc.qt.io/qt-6/qlibraryinfo.html)
- [Kvantum by tsujan](https://github.com/tsujan/Kvantum)
- [KWin Glass by 4v3ngR](https://github.com/4v3ngR/kwin-effects-glass/releases)

## Package directories

- [Arch Linux](https://archlinux.org/packages/extra/x86_64/kvantum/files/)
- [Fedora](https://packages.fedoraproject.org/pkgs/kvantum/)
- [Debian](https://packages.debian.org/trixie/qt-style-kvantum) · [themes](https://packages.debian.org/trixie/qt-style-kvantum-themes)
- [Ubuntu](https://packages.ubuntu.com/source/resolute/kvantum)
- [openSUSE](https://software.opensuse.org/package/kvantum-qt6)
