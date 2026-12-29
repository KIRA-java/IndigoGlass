"""Indigo Curve. Native Aurorae v2 and 4v3ngR Glass for Plasma 6.8."""
from pathlib import Path
import re
import subprocess as sp
import time
import xml.etree.ElementTree as ET
from infra import Issue, DATA, Part, bus, get, local, write, run

NAME="IndigoCurve18"
THEME="__aurorae__svg__"+NAME
ROOT=DATA/"aurorae/themes"/NAME
ENGINE="org.kde.kwin.aurorae.v2"
from paths6 import aurorae
PLUGIN=aurorae()
FX="Effect-blurplus"
DECO="org.kde.kdecoration2"
R=18
PAD=12
BAR=32
# 4v3ngR/kwin-effects-glass 2ef07fa. RefractionEdgeSize is in tens of px.
# Keep the previous lens index, bevel, and dispersion. The small dock has its
# own blur strength and its edge width is capped by the shader at 0.45 * height.
LENS={
    "RefractionExcludeWindows":"false", "PhysicallyBasedRefraction":"true",
    "RefractionEdgeSize":"6", "RefractionStrength":"14", "RefractionNormalPow":"2",
    "RefractionBevelIntensity":"11","RefractionOffsetStrength":"3",
    "BodyRefraction":"true","BodyRefractionReach":"80","BodyRefractionStrength":"26",
    "BlurStrength":"2","DecorationBlurStrength":"2","BlurFinetune":"3",
    "BlurDecorations":"true","UseDeclaredCornerRadius":"false",
    "TopCornerRadius":str(R),"BottomCornerRadius":str(R),
    "RoundCornersOfMaximizedWindows":"false","DynamicCornersExcludeWindows":"true"
}
FRAME={"theme":THEME,"BorderSizeAuto":"false","BorderSize":"None","library":ENGINE}
SCOPE={("kwinrc",FX,k):v for k,v in LENS.items()}
SCOPE.update({("kwinrc",DECO,k):v for k,v in FRAME.items()})
TEST=("kwinrc",FX,"RefractionExcludeWindows")


def make_xml(width,height,body):
    doc=(f'<svg width="{width}" height="{height}" viewBox="0 0 {width} {height}" '
         'xmlns="http://www.w3.org/2000/svg">'+body+'</svg>\n')
    root=ET.fromstring(doc)
    ids=[e.attrib["id"] for e in root.iter() if "id" in e.attrib]
    if len(set(ids))!=len(ids):
        raise Issue("Повторяющийся элемент SVG")
    return doc.encode()


def frame_svg():
    # Aurorae v2 paints the title area. KWin clips the client and the Glass
    # backdrop separately. All three radii refer to the outside of the frame.
    p=PAD
    a=R+p
    b=BAR+p
    mid=42
    w=a*2+mid
    h=b+mid+a
    out=[]
    def rect(x,y,width,height,paint,opacity=1):
        return f'<rect x="{x}" y="{y}" width="{width}" height="{height}" fill="{paint}" fill-opacity="{opacity}"/>'
    def stops(colors):
        return ''.join(f'<stop offset="{pos}" stop-color="{color}" stop-opacity="{alpha}"/>' for pos,color,alpha in colors)
    def define(name,tag,attributes,colors):
        out.append(f'<defs><{tag} id="{name}" {attributes}>{stops(colors)}</{tag}></defs>')
    for i,coords in enumerate(((0,p,0,0),(w-p,0,w,0),(0,h-p,0,h),(p,0,0,0))):
        x1,y1,x2,y2=coords
        define("side"+str(i),"linearGradient",f'gradientUnits="userSpaceOnUse" x1="{x1}" y1="{y1}" x2="{x2}" y2="{y2}"',
               [(0,"#000815",.24),(.25,"#000815",.12),(.6,"#000815",.031),(1,"#000815",0)])
    for i,(cx,cy) in enumerate(((a,a),(w-a,a),(w-a,h-a),(a,h-a))):
        define("rad"+str(i),"radialGradient",f'gradientUnits="userSpaceOnUse" cx="{cx}" cy="{cy}" r="{a}"',
               [(0,"#000815",0),((R-.2)/a,"#000815",0),(R/a,"#000815",.24),
                ((R+p*.25)/a,"#000815",.12),((R+p*.6)/a,"#000815",.031),(1,"#000815",0)])
    for prefix,active in (("decoration",True),("decoration-inactive",False)):
        color="#132945" if active else "#11243e"
        op=.56 if active else .63
        fill=prefix+"-fill"
        define(fill,"linearGradient",f'gradientUnits="userSpaceOnUse" x1="0" x2="0" y1="{p}" y2="{b}"',
               [(0,"#325575",op-.04),(.24,"#1b3858",op),(.95,color,op+.04),(1,color,op)])
        def piece(label,art):
            out.append(f'<g id="{prefix}-{label}">{art}</g>')
        piece("top",rect(a,0,mid,p,"url(#side0)")+rect(a,p,mid,BAR,"url(#"+fill+")")+
              rect(a,p,mid,1,"#d4f1ff",.45 if active else .26))
        for right in (False,True):
            x0=w-a if right else 0
            x1=w-p if right else p
            x2=w-a if right else a
            sign=1 if right else -1
            arc=1 if right else 0
            name="right" if right else "left"
            side="url(#side"+("1" if right else "3")+")"
            # Outer shadow, then title fill. No independent Breeze outline.
            path=f'M{x2} {p} A{R} {R} 0 0 {arc} {x1} {a} V{b} H{x2} Z'
            edge=(f'M{x2} {p} A{R} {R} 0 0 {arc} {x1} {a} h{-sign} '
                  f'A{R-1} {R-1} 0 0 {1-arc} {x2} {p+1} Z')
            piece("top"+name,
                rect(x0,0,a,a,"url(#rad"+str(int(right))+")")+
                rect(w-p if right else 0,a,p,b-a,side)+
                f'<path d="{path}" fill="url(#{fill})"/>'+
                f'<path d="{edge}" fill="#d4f1ff" fill-opacity="{.45 if active else .26}"/>')
            piece(name,rect(x0,b,a,mid,"#000",0)+rect(w-p if right else 0,b,p,mid,side))
            piece("bottom"+name,rect(x0,h-a,a,a,"url(#rad"+("2" if right else "3")+")"))
        piece("bottom",rect(a,h-a,mid,a,"#000",0)+rect(a,h-p,mid,p,"url(#side2)"))
        piece("center",rect(a,b,mid,mid,color,op))
        out.append(f'<rect id="{prefix}-hint-stretch-borders" x="0" y="0" width="1" height="1" fill="#ff00ff"/>')
        m="decoration-maximized"+("" if active else "-inactive")
        out.append(f'<g id="{m}-center">'+rect(0,0,mid,mid,color,.75)+'</g>')
    return make_xml(w,h,''.join(out))


SYMBOLS={
    "close":'M7 7 L15 15 M15 7 L7 15',
    "minimize":'M6.5 9 L11 13.5 L15.5 9',
    "maximize":'M6.5 13 L11 8.5 L15.5 13',
    "restore":'M7 9 H13 V15 H7 Z M9 7 H15 V13',
    "appmenu":'M6 7.5 H16 M6 11 H16 M6 14.5 H16',
    "alldesktops":'M7 6 H15 M8.5 6 V10 L6.5 13 H15.5 L13.5 10 V6 M11 13 V16',
    "keepabove":'M7 11 L11 7 L15 11 M7 15 L11 11 L15 15',
    "keepbelow":'M7 7 L11 11 L15 7 M7 11 L11 15 L15 11',
    "shade":'M6 6.5 H16 M7 14 L11 10 L15 14',
    "help":'M8 8.5 C8 4.7 14.2 4.7 14.2 8.4 C14.2 10.7 11 10.3 11 12.7 M11 15.7 v.3'
}


def button(name):
    parts=[]
    states=("active","inactive","hover","hover-inactive","pressed","pressed-inactive",
            "deactivated","deactivated-inactive")
    for state in states:
        hot=state.startswith(("pressed","hover"))
        color="#ff5268" if hot and name=="close" else "#b8e4ff"
        alpha=0
        if hot:
            alpha=(.96 if name=="close" else (.35 if state.startswith("pressed") else .21))
        if state.startswith("deactivated"):
            alpha=.15
        fg="#fff" if hot else ("#beccdf" if "inactive" in state else "#edf7ff")
        # Give every state the same 22x22 view box for KSvg, even at rest.
        parts.append(f'<g id="{state}-center"><rect width="22" height="22" fill="#000" opacity="0"/>'
                     f'<circle cx="11" cy="11" r="10" fill="{color}" fill-opacity="{alpha}"/>'
                     f'<path d="{SYMBOLS[name]}" stroke="{fg}" fill="none" stroke-width="1.55" '
                     'stroke-linecap="round" stroke-linejoin="round"/></g>')
    return make_xml(22,22,''.join(parts))


def assets():
    meta=f"""[Desktop Entry]
Name=Indigo Curve
Comment=Rounded glass window borders for Plasma 6.8
Type=Service
X-KDE-PluginInfo-Name={NAME}
X-KDE-PluginInfo-Author=KIRA-java
X-KDE-PluginInfo-Version=1.0
X-KDE-PluginInfo-License=MIT
"""
    rc=f"""[General]
ActiveTextColor=244,250,255
InactiveTextColor=207,224,244
TitleAlignment=Center
TitleVerticalAlignment=Center
DecorationPosition=0
ButtonGroupHover=false

[Layout]
BorderLeft=0
BorderRight=0
BorderTop=0
BorderBottom=0
TitleHeight=22
TitleEdgeTop=5
TitleEdgeBottom=5
TitleEdgeLeft=10
TitleEdgeRight=10
TitleEdgeTopMaximized=4
TitleEdgeBottomMaximized=4
TitleEdgeLeftMaximized=6
TitleEdgeRightMaximized=6
TitleBorderLeft=8
TitleBorderRight=8
ButtonWidth=22
ButtonHeight=22
ButtonSpacing=3
ButtonMarginTop=0
ButtonMarginTopMaximized=0
PaddingTop={PAD}
PaddingLeft={PAD}
PaddingRight={PAD}
PaddingBottom={PAD}
"""
    files={"metadata.desktop":meta.encode(),NAME+"rc":rc.encode(),"decoration.svg":frame_svg()}
    files.update({key+".svg":button(key) for key in SYMBOLS})
    return files

EFFECTS=("org.kde.KWin","/Effects","org.kde.kwin.Effects")
KWIN=("org.kde.KWin","/KWin","org.kde.KWin")


def loaded():
    return "glass" in bus("get-property",*EFFECTS,"loadedEffects")


def reload_glass():
    run("busctl","--user","call",*EFFECTS,"reconfigureEffect","s","glass")
    time.sleep(.28)
    if not loaded():
        raise Issue("KWin не подтвердил работу Glass.")


def active_theme():
    # Keep KWin diagnostic info in memory only. Don't print any of it.
    try:
        s=bus("call",*KWIN,"supportInformation")
        m=re.search(r"^[ \t]*Plugin:[ \t]*([^\n]*)\n[ \t]*Theme:[ \t]*([^\n]*)",str(s),re.M)
        if m:
            return tuple(v.strip() for v in m.groups())
    except (OSError,ValueError,sp.SubprocessError,Issue):
        pass
    return None


def reload_kwin(apply):
    run("busctl","--user","call",*KWIN,"reconfigure")
    time.sleep(.42)
    if apply or loaded():
        reload_glass()
    for _ in range(4):
        seen=active_theme()
        if not seen or (seen==(ENGINE,THEME))==apply:
            return bool(seen)
        time.sleep(.32)
    raise Issue("KWin не подтвердил переключение рамки.")


class Curve(Part):
    name="curve"
    root=ROOT
    keys=SCOPE
    desc="Стекло · край 60 px, скругление 18 px, рамка Indigo Curve"

    def prepare(self):
        if not loaded():
            raise Issue("Включи установленный эффект Glass в настройках KDE.")
        if not PLUGIN.is_file() and not list(PLUGIN.parent.parent.glob("org.kde.kdecoration*/"+ENGINE+".so")):
            raise Issue("Не нашёл движок оформления Aurorae. Проверь пакет aurorae.")
        if get(("kwinrc",DECO,"theme"))==THEME:
            raise Issue("Уже выбрана одноимённая рамка.")
        return {}

    def assets(self,meta):
        return assets()

    def activate(self,s):
        if not reload_kwin(True):
            print("Настройки записаны. KWin не сообщил имя активной рамки.")

    def deactivate(self,s):
        if get(("kwinrc",DECO,"theme"))==THEME:
            raise Issue("Рамка ещё используется.")
        reload_kwin(False)

    def label(self,s):
        if not loaded():
            raise Issue("Glass сейчас выключен.")
        return self.desc

    def compare(self):
        self.status()
        if not self.snapshot() or local(TEST)!="false" or not loaded():
            raise Issue("Сначала установи модуль curve.")
        print("Положи край Dolphin поверх текста или полос. Сравнение начнётся через 4 секунды.",flush=True)
        time.sleep(4)
        try:
            write(TEST,"true")
            reload_glass()
            print("4 секунды без преломления окон…",flush=True)
            time.sleep(4)
        finally:
            if local(TEST)=="true":
                write(TEST,"false")
            reload_glass()
        print("Преломление возвращено.")
