"""Plasma, KWin and Xcursor assets. Keep the existing desktop and window layout."""
import json
import re
import shutil
import time
import xml.etree.ElementTree as ET
import tips
from surface import surface
from nbase import DATA,Issue,Part,resource,dump,run,write,local,get

def frame_svg(field=False):
    # Plasma FrameSvg. The visible inset is inside each tile, independent of content margins.
    art=[]
    def add(key,x,y,body):
        art.append(f'<g id="{key}" transform="translate({x} {y})">{body}</g>')
    def rect(x,y,w,h,tint,alpha):
        return f'<rect x="{x}" y="{y}" width="{w}" height="{h}" fill="{tint}" fill-opacity="{alpha}"/>'
    states=(["","base","hover","focus","focusframe","disabled"] if field else
            ["","normal","focus","attention","minimized","hover","launcher","launcher-hover",
             "normal-hover","focus-hover","attention-hover","minimized-hover","progress"])
    for row,s in enumerate(states):
        p=s+"-" if s else ""
        hover="hover" in s
        active="focus" in s
        accent="attention" in s
        dot=not field and s.split("-")[0] in ("normal","focus","attention","minimized")
        if field:
            a,rim=(.05,.68) if active else (.04,.35) if hover else (.62,.21)
            ink="#84d2ff" if hover or active else "#0a192d"
            line="#a2dcff"
        else:
            a=.21 if hover else .15 if accent else .1 if active else .19 if s=="progress" else 0
            rim=.27 if hover else .15 if accent else .13 if active else 0
            ink="#ffbf90" if accent else "#87c7fc" if active else "#a5d9ff"
            line="#ffdfae" if accent else "#d2f2ff"
        y=2+row*68
        n=10 if field else 14
        u=0 if field else 2
        r=n-u
        m=24
        add(p+"center",n,n+y,rect(0,0,m,m,ink,a))
        for h in ["top","bottom","left","right"]:
            vertical=h in ("left","right")
            far=h in ("bottom","right")
            w,b=(n,m) if vertical else (m,n)
            bg=rect(0,0,w,b,"#001222",0)
            x1=u if vertical and not far else 0
            y1=u if not vertical and not far else 0
            bg+=rect(x1,y1,w-u*vertical,b-u*(not vertical),ink,a)
            bg+=rect((n-u-1 if far else u) if vertical else 0,(n-u-1 if far else u) if not vertical else 0,
                     1 if vertical else w,b if vertical else 1,line,rim)
            if h=="bottom" and dot:
                hue="#ffce91" if accent else "#9be9ff" if active else "#bed6f9"
                x=m/2
                for l,t,alpha in ((6,4,.09),(4.5,3,.18),(3.4 if active else 2,1.9,.97 if s!="minimized" else .62)):
                    bg+=f'<ellipse cx="{x}" cy="{n-4.6}" rx="{l}" ry="{t}" fill="{hue}" fill-opacity="{alpha}"/>'
            add(p+h,(n+m if far else 0) if vertical else n,y+(n if vertical else n+m if far else 0),bg)
            margin= (2 if active or hover else 7) if field else 6
            add(p+"hint-"+h+"-margin",60+8*["top","bottom","left","right"].index(h),y,rect(0,0,margin,margin,"#ed0aff",1))
        for v,dy in (("top",1),("bottom",-1)):
            for h,dx in (("left",1),("right",-1)):
                bg=rect(0,0,n,n,"#050d23",0)
                bg+=f'<g transform="translate({n if dx<0 else 0} {n if dy<0 else 0}) scale({dx} {dy})">'
                bg+=f'<path fill="{ink}" fill-opacity="{a}" d="M{u} {n} A{r} {r} 0 0 1 {n} {u}V{n}Z"/>'
                bg+=f'<path fill="{line}" fill-opacity="{rim}" d="M{u} {n}A{r} {r} 0 0 1 {n} {u}v1A{r-1} {r-1} 0 0 0 {u+1} {n}Z"/></g>'
                add(p+v+h,0 if dx==1 else n+m,y+(0 if dy==1 else n+m),bg)
        add(p+"hint-stretch-borders",96,y,rect(0,0,2,2,"#ff00ea",1))
    b=(f'<svg xmlns="http://www.w3.org/2000/svg" width="104" height="{len(states)*68}">'+''.join(art)+'</svg>').encode()
    tree=ET.fromstring(b)
    ids=[p.get("id") for p in tree.iter() if p.get("id")]
    if len(set(ids))!=len(ids):raise Issue("Ошибка проверки кадров.")
    return b

class Select(Part):
    def prepare(self):
        if not shutil.which(self.command):raise Issue("Нужна утилита "+self.command)
        orig=get(self.key,self.default)
        if orig==self.root.name or not re.fullmatch(r"[\w .+_-]+",orig) or orig.startswith(("-",".")):
            raise Issue("Не удалось определить исходную тему.")
        return dict(orig=orig,raw=local(self.key))

    def select(self,name):
        if get(self.key,self.default)!=name:
            run(self.command,name)
        for _ in range(14):
            if get(self.key,self.default)==name:return
            time.sleep(.14)
        raise Issue("KDE не подтвердила выбор "+name)

    def label(self,s):
        return self.desc if get(self.key,self.default)==self.root.name else "установлено, выбрана другая тема"

    def activate(self,s):
        self.select(self.root.name)

    def deactivate(self,s):
        if get(self.key,self.default)==self.root.name:
            self.select(s["meta"]["orig"])
            write(self.key,s["meta"]["raw"])

class Style(Select):
    name="style"
    desc="Indigo Nova · панель, карточки и уведомления Plasma"
    root=DATA/"plasma/desktoptheme/indigo-nova"
    command="plasma-apply-desktoptheme"
    key=("plasmarc","Theme","name")
    default="default"
    def assets(self,meta):
        if meta["orig"] not in (*tips.BASES,tips.NAME):
            raise Issue("Для панели нужен выбранный стиль Indigo Tips, Liquid, Lens или Glass.")
        files=tips.manifest(self.root.parent/meta["orig"])
        doc=json.loads(files["metadata.json"])
        if doc["KPlugin"]["Id"]!=meta["orig"]:raise Issue("Проверь метаданные исходной темы.")
        doc["KPlugin"].update(Id=self.root.name,Name="Indigo Nova",Description="Ice blue Plasma theme with floating indicators",Version="1.0")
        files["metadata.json"]=dump(doc)
        borders=tips.radii()
        dialogs=[tips.tooltip(*borders,o) for o in (False,True)]
        tasks=frame_svg(); field=frame_svg(True)
        for v in ("","translucent/","opaque/","solid/"):
            if meta["orig"]=="indigo-glass" and v in ("","translucent/"):
                files[v+"widgets/panel-background.svg"]=surface(44)
            files[v+"widgets/tasks.svg"]=tasks
            files[v+"widgets/lineedit.svg"]=field
            files[v+"dialogs/background.svg"]=dialogs[v in ("opaque/","solid/")]
            if meta["orig"]!=tips.NAME:
                files[v+"widgets/tooltip.svg"]=dialogs[v in ("opaque/","solid/")]
        return files

def package(kind,name,title,icon):
    return {"KPackageStructure":kind,"X-Plasma-API-Minimum-Version":"6.0",
            "KPlugin":{"Id":name,"Name":title,"Version":"1.0","Icon":icon,"License":"MIT","Authors":[{"Name":"KIRA-java"}]}}

def kcfg(entry=""):
    return ('<?xml version="1.0" encoding="UTF-8"?>\n<kcfg xmlns="http://www.kde.org/standards/kcfg/1.0">'
            '<kcfgfile/><group name="General">'+entry+'</group></kcfg>\n').encode()

class Lock(Part):
    name="lock"
    desc="Часы за волной · фон блокировки Plasma"
    root=DATA/"plasma/wallpapers/local.indigo.nova"
    keys={("kscreenlockerrc","Greeter","WallpaperPlugin"):root.name,
          ("kscreenlockerrc","Greeter][LnF][General","alwaysShowClock"):"false"}
    def assets(self,meta):
        doc=package("Plasma/Wallpaper",self.root.name,"Indigo Nova · Wave","preferences-desktop-wallpaper")
        return {"metadata.json":dump(doc),"contents/ui/main.qml":resource("qml/Lock.qml"),
                "contents/config/main.xml":kcfg(),"contents/ui/Indigo.png":resource("assets/Indigo.png")}

class Switcher(Part):
    name="switcher"
    desc="Alt+Tab · сетка миниатюр Indigo"
    root=DATA/"kwin/tabbox/indigo-nova"
    keys={("kwinrc","TabBox","LayoutName"):root.name,("kwinrc","TabBox","ShowTabBox"):"true"}
    def assets(self,meta):
        doc=package("KWin/WindowSwitcher",self.root.name,"Indigo Nova","preferences-system-windows")
        doc["X-Plasma-API"]="declarativeappletscript"
        return {"metadata.json":dump(doc),"contents/ui/main.qml":resource("qml/Switcher.qml")}
    def activate(self,s):
        run("busctl","--user","call","org.kde.KWin","/KWin","org.kde.KWin","reconfigure")
    deactivate=activate

class Cursor(Select):
    name="cursor"
    root=DATA/"icons/IndigoIce"
    key=("kcminputrc","Mouse","cursorTheme")
    command="plasma-apply-cursortheme"
    default="breeze_cursors"
    desc="Indigo Ice · курсор и указатели"
    def assets(self,meta):
        out={"index.theme":("[Icon Theme]\nName=Indigo Ice\nComment=Ice blue pointers\nInherits="+meta["orig"]+"\n").encode()}
        for name,aliases in json.loads(resource("assets/cursors.json")).items():
            data=resource("assets/cursors/"+name)
            for alias in [name]+aliases:
                out["cursors/"+alias]=data
        return out
