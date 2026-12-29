"""Read-only platform probe. The distro selects hints, never commands to execute."""
from dataclasses import dataclass
import os
import platform
import re
import shutil
import subprocess
import paths6
import settings

HINTS = {
    'arch': 'pacman -S --needed kvantum',
    'fedora': 'dnf install kvantum kvantum-data',
    'debian': 'apt install qt-style-kvantum qt-style-kvantum-themes',
    'suse': 'zypper search -s kvantum   (Qt 6: kvantum-qt6 + kvantum-themes)',
    'other': 'Kvantum Qt 6 + KvMojave',
}
NAMES = {
    'arch': {'arch','cachyos','manjaro','endeavouros','garuda'},
    'fedora': {'fedora','nobara','rhel'},
    'debian': {'debian','ubuntu','kubuntu','neon','linuxmint'},
    'suse': {'suse','opensuse','opensuse-tumbleweed','opensuse-leap'},
}


def family(info):
    for value in [info.get('ID',''), *info.get('ID_LIKE','').split()]:
        for group, values in NAMES.items():
            if value.lower() in values:
                return group
    return 'other'


def version(*programs):
    for program in programs:
        if not shutil.which(program):
            continue
        try:
            r = subprocess.run([program, '--version'], text=True, capture_output=True,
                               timeout=5, errors='replace', env=dict(os.environ,LC_ALL='C'))
        except (OSError,subprocess.SubprocessError):
            continue
        match = re.search(r'(?:plasmashell|kwin(?:_x11|_wayland)?)\s+(\d+)\.(\d+)',
                          r.stdout+'\n'+r.stderr, re.I)
        if r.returncode==0 and match:
            return tuple(map(int,match.groups()))
    return (0,0)


def effect_list():
    try:
        return settings.bus('get-property','org.kde.KWin','/Effects',
                            'org.kde.kwin.Effects','listOfEffects') or []
    except (OSError,ValueError,settings.Stop,subprocess.SubprocessError):
        return []


@dataclass(frozen=True)
class Machine:
    name: str
    group: str
    shell: tuple
    kwin: tuple
    session: str
    kv: bool
    aurorae: bool
    glass: bool
    missing: tuple

    @property
    def legacy(self):
        return (self.kwin if self.kwin[0] else self.shell) < (6,8)

    def needs(self, profile, widgets=False):
        issues = list(self.missing)
        if self.shell[0]!=6 or self.shell < (6,3):
            issues.append('Plasma 6.3+ (6.x)')
        if self.kwin[0] not in (0,6):
            issues.append('KWin 6')
        if profile in ('frost','glass'):
            if not self.kv:
                issues.append('Kvantum Qt 6 + KvMojave')
            if not paths6.shared('applications/org.kde.dolphin.desktop').is_file():
                issues.append('org.kde.dolphin.desktop')
        if profile=='glass' or widgets:
            if self.shell!=(6,8) or self.kwin!=(6,8):
                issues.append('Plasma/KWin 6.8.x')
            if self.session!='wayland':
                issues.append('Wayland')
        if profile=='glass':
            if not self.aurorae:
                issues.append('Aurorae (org.kde.kwin.aurorae.v2)')
            if not self.glass:
                issues.append('KWin Glass для 6.8')
        return issues


def os_info():
    try:
        return platform.freedesktop_os_release()
    except OSError:
        return {}


def detect():
    info=os_info()
    session=os.getenv('XDG_SESSION_TYPE') or ('wayland' if os.getenv('WAYLAND_DISPLAY') else '?')
    win=version('kwin_x11' if session=='x11' else 'kwin_wayland','kwin')
    need=('busctl','kreadconfig6','kwriteconfig6','plasma-apply-desktoptheme')
    return Machine(info.get('PRETTY_NAME','Linux'), family(info), version('plasmashell'), win,
                   session,paths6.has_kvantum(),paths6.aurorae().is_file(),
                   'glass' in effect_list(),tuple(x for x in need if not shutil.which(x)))


def ubuntu_advice(info, shell, desktop):
    if info.get('ID') not in ('ubuntu', 'kubuntu'):
        return ''
    if 'gnome' in desktop.lower().split(':'):
        return 'В GNOME оформление недоступно. Войди в сеанс KDE Plasma 6.3+ (6.x).'
    if shell[0] != 6 and info.get('VERSION_ID') in ('22.04', '24.04'):
        return 'Штатная Plasma 5 не поддерживается. Для всех профилей нужна Plasma 6.3+ (6.x).'
    return ''


def doctor(m):
    def fmt(v):
        return '.'.join(map(str,v)) if v[0] else '?'
    print(m.name,'·',m.session,'· Plasma',fmt(m.shell),'· KWin',fmt(m.kwin))
    for label, item in (('Kvantum', paths6.plugin('styles/libkvantum.so')),
                        ('KvMojave', paths6.mojave().with_suffix('.kvconfig')),
                        ('Aurorae', paths6.aurorae())):
        print(label,'·',item if item.is_file() else 'не найдено')
    advice=ubuntu_advice(os_info(), m.shell, os.getenv('XDG_CURRENT_DESKTOP',''))
    if advice:
        print(advice)
    elif not m.kv:
        print('Подсказка для пакетов ·', HINTS[m.group])
    if m.group=='arch':
        if not paths6.shared('applications/org.kde.dolphin.desktop').is_file():
            print('frost / glass · pacman -S --needed dolphin')
        if not m.aurorae and not m.legacy:
            print('glass · pacman -S --needed aurorae')
    for name in ('portable','frost','glass'):
        need=m.needs(name)
        print(name,'·',('нужно '+', '.join(need)) if need else 'основные зависимости найдены')
    print('Проверка сессии, панели и датчиков выполняется отдельно при установке.')
