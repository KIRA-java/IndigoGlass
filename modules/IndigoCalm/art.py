"""Small line icons, plus softened copies of the user's installed Indigo assets."""
from base import DATA, Issue, get, Part, run
import os
import re
import shutil
import subprocess as sp
import xml.etree.ElementTree as ET

BASE="IndigoPrismApps"
FOLDERS="IndigoFjord"
NAME="IndigoCalmIcons"
PICK=("kdeglobals","Icons","Theme")
INDEX="""[Icon Theme]
Name=Indigo Calm
Comment=Glass applications, light outlines for small symbols
FollowsColorScheme=true
Inherits=IndigoPrismApps
Directories=places/small,places/large,places/symbolic,apps/scalable,status/scalable

[places/small]
Size=22
Type=Scalable
MinSize=8
MaxSize=29
Context=Places

[places/large]
Size=64
Type=Scalable
MinSize=30
MaxSize=1024
Context=Places

[places/symbolic]
Size=22
Type=Scalable
MinSize=8
MaxSize=512
Context=Places

[apps/scalable]
Size=64
Type=Scalable
MinSize=8
MaxSize=1024
Context=Applications

[status/scalable]
Size=22
Type=Scalable
MinSize=8
MaxSize=256
Context=Status
"""

# A shared 24-unit grid for the slim Places column and the panel.
PLACES=[
 ("folder folder-open folder-blue stock_folder inode-directory folder-publicshare-open",
  "M2.5 7V5.8Q2.5 4 4.5 4H9L11.5 6.5H19.5Q21.5 6.5 21.5 8.5V18Q21.5 20 19.5 20H4.5Q2.5 20 2.5 18Z M3 9H21"),
 ("user-home folder-home go-home", "M2.4 11L10.8 3.8Q12 2.8 13.2 3.8L21.6 11 M5 10V19Q5 20 6.5 20H9.8V13.8H14.2V20H17.5Q19 20 19 19V10"),
 ("user-desktop desktop folder-desktop","M4 4H20Q22 4 22 6V15Q22 17 20 17H4Q2 17 2 15V6Q2 4 4 4Z M12 17V20 M8 20.5H16"),
 ("folder-documents folder-text folder-txt", "M6.5 2.5H14L19 7.5V19.5Q19 21.5 17 21.5H6.5Q5 21.5 5 19.5V4Q5 2.5 6.5 2.5Z M13.5 3V8H18.5 M8.7 12H15.3 M8.7 16H13.4"),
 ("folder-download folder-downloads", "M12 2.8V15 M7 10L12 15L17 10 M3.5 14V17.7Q3.5 20 6 20H18Q20.5 20 20.5 17.7V14"),
 ("folder-video folder-videos folder-movies", "M4 4.5H20Q22 4.5 22 7V17Q22 19.5 20 19.5H4Q2 19.5 2 17V7Q2 4.5 4 4.5Z M10 8.6V15.4L15.5 12Z"),
 ("folder-pictures folder-images folder-image folder-picture", "M5 3.7H19Q21.5 3.7 21.5 6.2V17.8Q21.5 20.3 19 20.3H5Q2.5 20.3 2.5 17.8V6.2Q2.5 3.7 5 3.7Z M3 16.8L8.5 11.6L13 16 M12 14.5L16.3 10.3L21 15 M8.3 7.4a1.1 1.1 0 1 0 .1 0"),
 ("folder-music folder-sound library-music", "M9 17.5V5.7L20 3.2V15 M9 9L20 6.5 M9 17.5A3.1 2.8 0 1 1 2.8 17.5A3.1 2.8 0 1 1 9 17.5 M20 15A3.1 2.8 0 1 1 13.8 15A3.1 2.8 0 1 1 20 15"),
 ("folder-public folder-publicshare","M10 4A3.4 3.4 0 1 0 10.01 4 M3 19.5Q3 13 10 13Q17 13 17 19.5 M16 4.5Q21 7 16 10.5 M18 13.8Q21.5 15 21.5 19"),
 ("folder-templates", "M4 5H10 M4 5V20H19V14 M10 15L11 11L18.6 3.3Q19.5 2.4 20.4 3.3L21.1 4Q22 5 21 6L13.5 13.8Z"),
 ("folder-projects folder-development folder-build", "M7 7L2.5 12L7 17 M17 7L21.5 12L17 17 M14.5 4L9.5 20"),
 ("folder-recent document-open-recent recent-documents folder-recent-documents",
  "M4 7A9 9 0 1 1 3 14.4 M3 3.5V8H7.5 M12 6.5V12L15.6 14.2"),
 ("folder-network network-workgroup network-server network-server-database user-network",
  "M12 2.6A9.4 9.4 0 1 0 12.01 2.6 M2.8 12H21.2 M12 2.6C6.5 6.5 6.5 17.5 12 21.4C17.5 17.5 17.5 6.5 12 2.6Z"),
 ("user-trash","M3.5 6H20.5 M9 5V3H15V5 M5.5 6L6.5 19Q6.6 21 8.5 21H15.5Q17.4 21 17.5 19L18.5 6 M10 10V17 M14 10V17"),
 ("user-trash-full","M3.5 6H20.5 M9 5V3H15V5 M5.5 6L6.5 19Q6.6 21 8.5 21H15.5Q17.4 21 17.5 19L18.5 6 M9.5 11L14.5 16 M14.5 11L9.5 16"),
 ("folder-cloud","M7 18Q2 18 2 13.5Q2 10 5.5 9.5Q6 4 11 4Q16 4 17 9Q22 9 22 13.6Q22 18 17 18Z"),
 ("folder-favorites favorites","M12 20L3.8 11.6C-.5 6 6 0 12 6.5C18 0 24.5 6 20.2 11.6Z"),
 ("drive-harddisk drive-harddisk-solidstate drive-harddisk-root drive-harddisk-partition",
  "M4.6 5Q5 3.6 6.5 3.6H17.5Q19 3.6 19.4 5L21.5 14.5V18Q21.5 20 19.5 20H4.5Q2.5 20 2.5 18V14.5Z M2.8 13.3H21.2 M16.5 16.7H18.1"),
 ("folder-games","M3 11Q4 5 8 6Q12 7 16 6Q20 5 21 11L22 16Q22 21 17 17L15 15H9L7 17Q2 21 2 16Z M6 11H10 M8 9V13 M15.5 12h.2 M18 10h.2")
]
SPEAKER="M3 9H7L12 4.7V19.3L7 15H3Z"
SOUND1=" M15.5 8.7Q18.4 12 15.5 15.3"
SOUND2=" M18.5 5.6Q24 12 18.5 18.4"
LAN="M3.5 4H20.5V15H15V18H9V15H3.5Z M12 18V21 M6.5 7H6.6 M9.5 7H9.6"
STATUS=[
    ("audio-volume-high",SPEAKER+SOUND1+SOUND2),
    ("audio-volume-medium",SPEAKER+SOUND1),
    ("audio-volume-low",SPEAKER+" M15.8 10.5Q16.9 12 15.8 13.5"),
    ("audio-volume-muted",SPEAKER+" M16 9L21.5 15 M21.5 9L16 15"),
    ("network-wired-activated network-wired",LAN),
    ("network-wired-disconnected","M3 4H21V10 M3 4V15H9V18H12V21 M15 14L21 20 M21 14L15 20"),
    ("network-wired-available","M4 4H20V15H15V18H9V15H4Z M12 18V21"),
    ("arrow-up-small go-up-small","M5 15.5L12 8.5L19 15.5"),
]


def outline(d,opacity=.8,sw=1.65):
    # Dynamic ColorScheme-Text for panels that are recoloured by KDE.
    return (f'<svg xmlns="http://www.w3.org/2000/svg" width="22" height="22" viewBox="0 0 24 24">'
            '<style id="current-color-scheme" type="text/css">.ColorScheme-Text { color:#f3f8ff; }</style>'
            f'<path class="ColorScheme-Text" fill="none" stroke="currentColor" stroke-opacity="{opacity}" '
            f'stroke-width="{sw}" stroke-linecap="round" stroke-linejoin="round" d="{d}"/></svg>\n').encode()


def soften(blob,folder):
    # Only adjust paint colours. Preserve all SVG identifiers and vector geometry.
    def tone(m):
        rgb=bytes.fromhex(m[2])
        y=.2126*rgb[0]+.7152*rgb[1]+.0722*rgb[2]
        saturation=.78 if folder else .94
        gain=.945 if folder else .85
        # Keep small white pictograms readable.
        if min(rgb)>209 and max(rgb)-min(rgb)<39:
            gain=.97 if folder else .93
        cols=bytes(max(0,min(255,round((y+(v-y)*saturation)*gain))) for v in rgb)
        return m[1]+cols.hex()
    s=re.sub(r'((?:fill|stroke|stop-color)="#)([0-9A-Fa-f]{6})(?=")',tone,blob.decode())
    def rim(m):
        return re.sub(r'<stop\b[^>]*?/>',softstop,m[0])
    def softstop(m):
        if 'stop-opacity=' in m[0]:
            return re.sub('stop-opacity="([.0-9]+)"',lambda a:'stop-opacity="%.3f"'%(float(a[1])*.69),m[0])
        return m[0].replace('/>',' stop-opacity=".69"/>')
    s=re.sub(r'<linearGradient id="(?:rim|shine|lower)"[^>]*>.*?</linearGradient>',rim,s,flags=re.S)
    s=s.replace('stroke="#fff"','stroke="#d2dfeb"')
    ET.fromstring(s)
    return s.encode()


def theme_assets():
    root=DATA/"icons"
    files={"index.theme":INDEX.encode()}
    for parent,dst,folder in ((root/BASE/"apps/scalable","apps/scalable",False),
                               (root/FOLDERS/"places/scalable","places/large",True)):
        if not parent.is_dir():
            raise Issue("Не нашёл предыдущую тему "+str(parent))
        for p in sorted(parent.glob('*.svg')):
            if (not re.fullmatch(r'[A-Za-z0-9+._-]+\.svg',p.name) or p.is_symlink() or
                    not p.is_file() or p.stat().st_size>100_000):
                continue
            data=p.read_bytes()
            if b'id="rim"' not in data:
                continue
            files[dst+'/'+p.name]=soften(data,folder)
    if 'places/large/folder.svg' not in files or 'apps/scalable/org.kde.dolphin.svg' not in files:
        raise Issue("Не узнал исходные значки Indigo Glass.")
    for aliases,d in PLACES:
        for name in aliases.split():
            files["places/small/"+name+".svg"]=outline(d)
            files["places/symbolic/"+name+"-symbolic.svg"]=outline(d)
    for aliases,d in STATUS:
        for name in aliases.split():
            for suf in ('','-symbolic'):
                files["status/scalable/"+name+suf+".svg"]=outline(d)
    # A thin, unobtrusive mark for Peek at Desktop, still a clickable target.
    files["places/symbolic/user-desktop-symbolic.svg"]=outline("M5 5H19Q21 5 21 7V17Q21 19 19 19H5Q3 19 3 17V7Q3 5 5 5Z M3 15H21",.70,1.5)
    return files


def refresh(name):
    from paths6 import helper
    exe = helper("plasma-changeicons")
    if exe:
        try:
            run(exe,name)
        except (Issue,sp.SubprocessError,OSError):
            print("Значки обновятся при следующем входе в сеанс.")


class Icons(Part):
    name="icons"
    desc="Контурные значки, приглушённое стекло и мягкие блики"
    root=DATA/"icons"/NAME
    keys={PICK:NAME}

    def prepare(self):
        if get(PICK)!=BASE:
            raise Issue("Для обновления нужна активная тема Indigo Prism из IndigoGlass.zip.")
        return {}

    def assets(self,meta):
        return theme_assets()

    def activate(self,s):
        refresh(NAME)
        if get(PICK)!=NAME:
            raise Issue("KDE не подтвердила смену значков.")

    def deactivate(self,s):
        theme=get(PICK,"breeze-dark")
        if theme==NAME:
            raise Issue("Тема значков всё ещё используется.")
        if theme==BASE and s['prev'][0] is not None:
            refresh(theme)
