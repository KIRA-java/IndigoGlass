"""Locate Qt 6 resources independently of the distro's architecture or libdir."""
import os
from pathlib import Path
import shutil
import subprocess
from functools import lru_cache


def _absolute(values):
    return tuple(dict.fromkeys(Path(x) for x in values if x and Path(x).is_absolute()))


def _env(name):
    return os.getenv(name, '').split(os.pathsep)


@lru_cache(maxsize=1)
def _qt_query():
    for name in ('qtpaths6', 'qtpaths-qt6', 'qmake6', '/usr/lib/qt6/bin/qtpaths',
                 '/usr/lib64/qt6/bin/qtpaths'):
        exe = shutil.which(name)
        if not exe:
            continue
        try:
            run = subprocess.run([exe, '-query' if name == 'qmake6' else '--query'],
                                 capture_output=True, timeout=3, text=True, errors='replace')
        except (OSError, subprocess.SubprocessError):
            continue
        if not run.returncode:
            values = dict(line.split(':', 1) for line in run.stdout.splitlines() if ':' in line)
            if values.get("QT_VERSION", "6.").startswith("6."):
                return values
    return {}


def libs(prefix=Path('/usr')):
    # Debian uses a multiarch tuple, Arch uses lib, and Fedora uses lib64.
    return _absolute([prefix / 'lib', prefix / 'lib64',
                      *sorted((prefix / 'lib').glob('*-linux-*'))])


def locations(kind, prefix=Path('/usr'), query=None):
    info = _qt_query() if query is None else query
    name, qt_key = {'plugins': ('QT_PLUGIN_PATH', 'QT_INSTALL_PLUGINS'),
                    'qml': ('QML_IMPORT_PATH', 'QT_INSTALL_QML'),
                    'bin': ('', 'QT_INSTALL_BINS')}[kind]
    dirs = _env(name) if name else []
    if kind == 'qml':
        dirs += _env('QML2_IMPORT_PATH')
    dirs.append(info.get(qt_key))
    for base in (prefix, prefix/'local'):
        dirs.extend(path/'qt6'/kind for path in libs(base))
        if kind == 'plugins':
            dirs.extend(path/'qt6/plugins' for path in (base/'libexec', base/'share'))
    return _absolute(x for x in dirs if x and 'qt5' not in str(x).lower())


def pick(paths):
    paths = tuple(paths)
    return next((p for p in paths if p.is_file()), paths[0])


def plugin(name):
    return pick(d/name for d in locations('plugins'))


def aurorae():
    names = ('org.kde.kdecoration3', 'org.kde.kdecoration2')
    return pick(d/n/'org.kde.kwin.aurorae.v2.so' for d in locations('plugins') for n in names)


def shared(name):
    roots = _absolute([*_env('XDG_DATA_DIRS'), '/usr/local/share', '/usr/share'])
    return pick(d/name for d in roots)


def mojave():
    return shared('Kvantum/KvMojave/KvMojave.kvconfig').with_suffix('')


def has_kvantum():
    return plugin('styles/libkvantum.so').is_file() and all(
        mojave().with_suffix(ext).is_file() for ext in ('.kvconfig', '.svg'))


def helper(name):
    exe = shutil.which(name)
    if exe:
        return exe
    search = [Path('/usr/libexec'), *libs(), *locations('bin')]
    for d in search:
        for folder in (d, d/'libexec', d/'qt6/libexec', d/'kf6'):
            f = folder/name
            if f.is_file() and os.access(f, os.X_OK):
                return str(f)
    return None


def qml():
    for exe in ('qml6','qml-qt6'):
        if shutil.which(exe):
            return shutil.which(exe)
    for d in locations('bin'):
        for name in ('qml', 'qml6'):
            f = d/name
            if f.is_file() and os.access(f, os.X_OK):
                return str(f)
    return None
