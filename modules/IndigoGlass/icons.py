"""Scalable app art. Inherit all folders, status and other icons from the user's theme."""
from infra import Issue, DATA, Part, get, run
import os
import re
import shutil
import subprocess as sp
import xml.etree.ElementTree as ET

NAME="IndigoPrismApps"
PICK=("kdeglobals","Icons","Theme")
INDEX="""[Icon Theme]
Name=Indigo Prism
Comment=Glazed application icons
Inherits={parent}
FollowsColorScheme=true
Directories=apps/scalable

[apps/scalable]
Context=Applications
Type=Scalable
Size=64
MinSize=12
MaxSize=512
"""
WHITE="url(#milk)"

def line(d,sw=7,c="#f6fcff"):
    return f'<path d="{d}" fill="none" stroke="{c}" stroke-width="{sw}" stroke-linecap="round" stroke-linejoin="round"/>'

def fill(d,c=WHITE):
    return f'<path d="{d}" fill="{c}"/>'

def dot(x,y,r,c=WHITE):
    return f'<circle cx="{x}" cy="{y}" r="{r}" fill="{c}"/>'

def rect(x,y,w,h,r,c=WHITE):
    return f'<rect x="{x}" y="{y}" width="{w}" height="{h}" rx="{r}" fill="{c}"/>'

def ring(x,y,r,sw=7,c="#f8fcff"):
    return f'<circle cx="{x}" cy="{y}" r="{r}" stroke-width="{sw}" stroke="{c}" fill="none"/>'

def linear(name,colors,diagonal=False):
    a=1 if diagonal else 0
    colors=colors.split()
    stops="".join(f'<stop offset="{i/(len(colors)-1):.3f}" stop-color="#{rgb}"/>' for i,rgb in enumerate(colors))
    return f'<linearGradient id="{name}" x1="0" x2="{a}" y1="0" y2="1">{stops}</linearGradient>'

def tile(colours,mark):
    base="M64 7 C87 7 100 8 109 18 C120 28 121 41 121 64 C121 87 120 100 110 110 C100 120 87 121 64 121 C41 121 28 120 18 110 C8 100 7 87 7 64 C7 41 8 28 18 18 C28 8 41 7 64 7Z"
    c=colours.split()
    gradients=linear("base",' '.join(c[:3]),True)+linear("milk","ffffff f6fbff c5e6ff")+linear("wave","ceffff 69d8ff 378fff")+linear("fire","ffed79 ff912e ff4137 e42290",True)+linear("ice","ffffff affbff 55c8fa")
    for idx,(x,y) in enumerate(((.18,.92),(.96,.43),(.34,.05))):
        gradients+=f'<radialGradient id="l{idx}" cx="{x}" cy="{y}" r=".64"><stop stop-color="#{c[3+idx]}" stop-opacity=".85"/><stop offset="1" stop-color="#{c[3+idx]}" stop-opacity="0"/></radialGradient>'
    gradients+='''<linearGradient id="shine" x1="0" x2=".28" y1="0" y2="1">
    <stop stop-color="#fff" stop-opacity=".54"/><stop offset=".31" stop-color="#eaffff" stop-opacity=".09"/>
    <stop offset="1" stop-color="#bdedff" stop-opacity="0"/></linearGradient>
    <linearGradient id="rim" x1=".3" y1="0" x2=".65" y2="1"><stop stop-color="#fff"/><stop offset=".33" stop-color="#f8ffff" stop-opacity=".55"/>
    <stop offset=".6" stop-color="#e8faff" stop-opacity=".26"/><stop offset="1" stop-color="#dfffff" stop-opacity=".84"/></linearGradient>
    <linearGradient id="lower" x1="0" x2="0" y1="1" y2=".6">
    <stop stop-color="#c1fbff" stop-opacity=".7"/><stop offset="1" stop-color="#e1fbff" stop-opacity="0"/></linearGradient>'''
    body='<g transform="translate(0 3)" opacity=".37">'+fill(base,"#051336")+'</g>'
    body+='<g opacity=".94">'+fill(base,"url(#base)")+"".join(fill(base,f"url(#l{i})") for i in range(3))+'</g>'
    body+=fill("M10 69 C10 23 14 10 61 10 C104 10 114 16 117 44 C93 44 43 50 10 78Z","url(#shine)")
    body+=fill("M11 70 C14 107 29 111 64 109 Q110 107 117 70 C117 108 108 117 64 118 Q10 121 11 70Z","url(#lower)")
    body+='<g transform="translate(3.84 3.84) scale(.94)" opacity=".32">'+line(base,1.9,"url(#rim)")+'</g>'
    body+='<g transform="translate(0 3)" opacity=".24">'+re.sub(r'(fill|stroke)="(?!none)[^"]+"',r'\1="#081635"',mark)+'</g>'+mark
    body+=line(base,2.4,"url(#rim)")+line("M17 28 Q23 10 55 10",1.9,"#f0ffff")
    svg=f'<svg xmlns="http://www.w3.org/2000/svg" width="128" height="128" viewBox="0 0 128 128"><defs>{gradients}</defs>{body}</svg>\n'
    ET.fromstring(svg)
    return svg.encode()


def collection():
    blue="2e9fe7 186cd8 182996 36deff 5798fc acfbff"
    cyan="22a1dd 047497 112657 1ae5c3 517fff aefeff"
    deep="113263 0c1a45 07132d 11609b 1561aa 4b779d"
    slate="395477 172843 070f24 24799c 48699a 6b8eb6"
    purple="5f64ed 573acf 2e1666 32bafa c25aff b7c6ff"
    red="eb4371 b12650 6a183c ff8a62 f62178 ffbea3"
    gold="feb62a ea6724 9e2823 ffd237 ff7b44 ffe4a9"
    mint="13bda9 019782 0b3e50 3bf59a 04bac2 9cffee"
    ls=[]
    def add(aliases,palette,symbol):
        ls.append((aliases.split(),tile(palette,symbol)))

    folder=fill("M23 51 Q23 36 35 36 H49 Q53 36 58 41 L63 46 H94 Q105 46 105 59 V84 Q105 94 93 94 H35 Q23 94 23 82Z")
    folder+=rect(27,52,74,35,6,"#337cca")+rect(27,55,74,34,6,"#e3fbff")
    folder+=fill("M21 68 Q20 60 31 60 H97 Q108 60 107 68 L104 88 Q103 96 94 96 H34 Q25 96 24 88Z","url(#wave)")
    folder+=line("M24 64 Q25 61 31 61 H97 Q102 61 105 64",2)+line("M55 79 H73",4)
    add("org.kde.dolphin dolphin system-file-manager",blue,folder)
    add("systemsettings systemsettings5 systemsettings6 org.kde.systemsettings preferences-system-settings",slate,
        line("M29 40 H99 M29 64 H99 M29 88 H99",6,"#cfeaff")+
        ''.join(dot(x,y,12,"#274263")+dot(x,y,9,c) for x,y,c in ((50,40,"#94f4ff"),(79,64,"#f6fcff"),(57,88,"#c6baff"))))
    add("utilities-terminal org.kde.konsole konsole Alacritty kitty", "203854 0b1c2c 040c20 1f5669 424379 597b91",line("M35 42 57 64 35 86",9)+line("M66 86 H94",8,"#73eeff"))
    add("plasmadiscover org.kde.discover plasma-discover muon-discover",cyan,fill("M31 48 H97 L102 88 Q103 99 90 99 H38 Q25 99 26 88Z")+line("M46 51 V43 A18 18 0 0 1 82 43 V51",7)+line("M64 63 V86 M53 75 L64 86 L75 75",6,"#1773a8"))
    add("utilities-system-monitor org.kde.plasma-systemmonitor plasma-systemmonitor ksysguard",mint,line("M23 67 H40 L53 38 L69 91 L84 55 L91 67 H105",7))
    add("spectacle org.kde.spectacle accessories-screenshot",purple,line("M43 32 H32 V43 M85 32 H96 V43 M43 96 H32 V85 M85 96 H96 V85",6)+ring(64,64,21,6)+dot(59,59,5,"#99edff"))
    add("org.kde.kate kate kwrite org.kde.kwrite accessories-text-editor",blue,rect(34,28,58,74,9)+line("M46 46 H77 M46 58 H62 M46 70 H56",4,"#3d80c3")+fill("M53 93 L58 78 L90 46 Q96 41 102 47 L105 50 Q109 55 103 61 L70 91Z","#234883")+line("M65 82 L95 52",8,"#75edff"))
    add("gwenview org.kde.gwenview image-viewer",cyan,dot(83,43,11,"#ffe7a7")+fill("M22 89 L49 48 Q53 42 58 48 L87 89Z")+fill("M46 92 L79 61 Q83 57 87 62 L108 92Z","url(#ice)"))
    add("org.kde.okular okular application-pdf-reader",red,rect(36,26,56,76,8)+line("M47 48 H80 M47 61 H71 M47 74 H63",5,"#ba3154")+fill("M66 26 H82 Q92 26 92 36 V53 L79 43 L66 53Z","#ff98a0"))
    add("org.kde.ark ark utilities-file-archiver",gold,rect(33,31,62,68,10)+''.join(rect(54+((j%2)*10),32+j*8,10,8,1,"#a54a26") for j in range(5))+rect(53,71,22,21,5,"#d3691c")+rect(59,76,10,10,3))
    add("accessories-calculator kcalc org.kde.kcalc",slate,line("M32 46 H56 M44 34 V58 M73 46 H97 M35 73 L53 91 M53 73 L35 91 M73 76 H97 M73 88 H97",6)+line("M73 76 H97 M73 88 H97",6,"#ffc58a"))
    add("org.kde.elisa elisa multimedia-audio-player",red,fill("M49 42 L91 31 V81 H82 V55 L58 61 V89 H49Z")+dot(46,87,12)+dot(79,79,12))
    add("org.kde.kdeconnect.app kdeconnect kdeconnectindicator",cyan,line("M50 82 H33 V37 H94 V49 M34 94 H53",6)+rect(61,53,37,51,7)+rect(66,59,27,34,4,"#347eb7")+dot(79,98,2,"#266ab4"))
    return ls


def notify(theme):
    from paths6 import helper
    exe = helper("plasma-changeicons")
    if exe:
        try:
            run(exe,theme)
        except (Issue,sp.SubprocessError,OSError):
            print("Значки обновятся при следующем входе в Plasma.")


class Icons(Part):
    name="icons"
    root=DATA/"icons"/NAME
    keys={PICK:NAME}
    desc="Стеклянные значки приложений · "+str(len(collection()))+" рисунков"

    def prepare(self):
        previous=get(PICK,"breeze-dark")
        if not re.fullmatch(r"[a-zA-Z0-9._+ -]+",previous) or previous in (NAME,"..","."):
            raise Issue("Не удалось определить прежний набор иконок.")
        return {"parent":previous}

    def assets(self,meta):
        items={"index.theme":INDEX.format(parent=meta["parent"]).encode()}
        for names,svg in collection():
            for n in names:
                items["apps/scalable/"+n+".svg"]=svg
        return items

    def activate(self,s):
        notify(NAME)
        if get(PICK)!=NAME:
            raise Issue("KDE не подтвердила тему значков.")

    def deactivate(self,s):
        current=get(PICK,"breeze-dark")
        if current==NAME:
            raise Issue("Значки Indigo Prism ещё используются.")
        if current==s["meta"]["parent"] and s["prev"][0] is not None:
            notify(current)
