"""One Kvantum override, scoped to Dolphin. Preserve user-selected thumbnailers."""
import os
from pathlib import Path
import re
import stat
import xml.etree.ElementTree as ET
from base import CONF,DATA,KV,Issue,Part,MARK,get,local,sha,atomic

SOURCE="IndigoPrism"
NAME="IndigoCalmDolphin"
CURRENT=(KV,"General","theme")
CHOOSER=CONF/KV
PREVIEW=("dolphinrc","PreviewSettings","Plugins")
SIZE=("dolphinrc","PlacesPanel","IconSize")
BAR=("dolphinrc","General","ShowStatusBar")
ZOOM=("dolphinrc","General","ShowZoomSlider")


def available():
    # Match KIO 6 PreviewJob::defaultPlugins, including standard .thumbnailer files.
    from paths6 import locations
    roots=locations("plugins")
    ids=set()
    for path in roots:
        for p in (path/"kf6/thumbcreator").glob("*.so"):
            if p.is_file():
                ids.add(p.stem)
    if not ids.intersection(("imagethumbnail","jpegthumbnail","directorythumbnail")):
        return None
    data=[DATA]+[Path(p) for p in (os.environ.get("XDG_DATA_DIRS") or "/usr/local/share:/usr/share").split(":") if p.startswith("/")]
    for path in data:
        for p in (path/"thumbnailers").glob("*.thumbnailer"):
            if not p.is_file() or p.stat().st_size>131072:
                continue
            body=p.read_text(errors="replace")
            if re.search(r"(?m)^Exec=.+",body) and re.search(r"(?m)^MimeType=.+",body):
                ids.add(p.stem)
    return sorted(x for x in ids if re.fullmatch(r"[a-zA-Z0-9+._-]+",x) and x!="textthumbnail")


def allowed_previews():
    current=get(PREVIEW)
    if current==MARK:
        current=get(("kdeglobals","PreviewSettings","Plugins"))
    if current==MARK:
        values=available()
        if not values:
            print("Не нашёл список модулей миниатюр. Сохранил прежние настройки эскизов.")
            return local(PREVIEW)
    else:
        values=current.split(",")
    if "directorythumbnail" not in values:
        return local(PREVIEW)
    return ",".join(x for x in values if x!="directorythumbnail")


def section(text,group):
    m=re.search(r"(?m)^\["+re.escape(group)+r"\][ \t]*\r?(?:\n|$)",text)
    if not m:
        return None
    n=re.search(r"(?m)^\[",text[m.end():])
    return (m.end(),m.end()+n.start() if n else len(text))


def update(text,group,values):
    if not section(text,group):
        text=text.rstrip()+"\n\n["+group+"]\n"
    a,b=section(text,group)
    v=text[a:b]
    for key,value in values.items():
        pat="(?m)^"+re.escape(key)+r"[ \t]*=.*$"
        if re.search(pat,v):
            v=re.sub(pat,key+"="+value,v)
        else:
            v=v.rstrip()+"\n"+key+"="+value+"\n"
    return text[:a]+v+text[b:]


def selector(text):
    # This file uses QSettings, not the KConfig escaping rules.
    pos=section(text,"Applications")
    if pos:
        body=text[pos[0]:pos[1]]
        for x in body.splitlines():
            if '=' not in x or x.strip().startswith(('#',';')):
                continue
            n,v=x.split("=",1)
            if n.strip()==NAME or "dolphin" in [a.strip().strip('"').lower() for a in v.split(',')]:
                raise Issue("В Kvantum уже задан отдельный профиль Dolphin. Сохранил его.")
    lf="\r\n" if "\r\n" in text else "\n"
    start=pos[0] if pos else len(text)
    header="" if pos else "[Applications]"+lf
    if start and text[start-1]!="\n":
        header=lf+header
    addition=header+NAME+"=dolphin"+lf
    return text[:start]+addition+text[start:],addition


def read_selector():
    if CHOOSER.is_symlink() or not CHOOSER.is_file():
        raise Issue("Проверь активный профиль Kvantum.")
    return CHOOSER.read_bytes().decode()


def write_selector(t):
    atomic(CHOOSER,t.encode(),stat.S_IMODE(CHOOSER.stat().st_mode))


def install_selector(meta):
    orig=read_selector()
    if sha(orig.encode())!=meta["oldHash"]:
        raise Issue("Список профилей успел измениться.")
    write_selector(selector(orig)[0])


def undo_selector(meta):
    current=read_selector()
    pos=section(current,"Applications")
    if not pos:
        return
    a,b=pos
    body=current[a:b]
    m=re.search(r'(?m)^'+NAME+r'[ \t]*=([^\r\n]*)\r?(?:\n|$)',body)
    if not m:
        return
    if m[1].strip()!="dolphin":
        raise Issue("Список приложений профиля изменён вручную. Профиль сохранён.")
    marker=meta["entry"]
    if current.count(marker)==1:
        orig=current.replace(marker,"",1)
        if sha(orig.encode())==meta["oldHash"]:
            write_selector(orig)
            return
    # Keep any other mappings added since installation.
    write_selector(current[:a+m.start()]+current[a+m.end():])


def piece(name,ink,alpha,border):
    # For ItemView Kvantum may expand just the painted frame, leaving the
    # content margins intact. The nine SVG tiles use a 24 px diameter.
    out=[]
    def add(suffix,body):
        out.append(f'<g id="{name}{suffix}">{body}</g>')
    def fill(x,y,w,h,colour,opacity):
        return f'<rect x="{x}" y="{y}" width="{w}" height="{h}" fill="{colour}" fill-opacity="{opacity:.4f}"/>'
    base=fill(0,0,12,12,ink,alpha)
    add("",base)
    for side,x,y,w,h in (("top",0,0,12,1),("bottom",0,11,12,1),("left",0,0,1,12),("right",11,0,1,12)):
        add("-"+side,base+fill(x,y,w,h,"#ceeaff",border))
    for side,dx,dy in (("topleft",1,1),("topright",-1,1),("bottomleft",1,-1),("bottomright",-1,-1)):
        trans=f'translate({12 if dx<0 else 0} {12 if dy<0 else 0}) scale({dx} {dy})'
        add("-"+side,f'<g transform="{trans}"><path d="M0 12A12 12 0 0 1 12 0V12Z" fill="{ink}" fill-opacity="{alpha:.4f}"/>'
            f'<path d="M0 12A12 12 0 0 1 12 0V1A11 11 0 0 0 1 12Z" fill="#ceeaff" fill-opacity="{border:.4f}"/></g>')
    return "".join(out)


def style(cfg,svg):
    if "prismtool-normal" not in svg or "igpane-normal" not in svg or not section(cfg,"ItemView"):
        raise Issue("Для Dolphin нужна предыдущая версия Indigo Prism.")
    cfg=update(cfg,"%General",{"comment":"Indigo Calm for Dolphin"})
    cfg=update(cfg,"ItemView",{
        "frame":"true","interior":"true","frame.element":"calmitem","interior.element":"calmitem",
        "frame.expansion":"24","frame.top":"2","frame.bottom":"2","frame.left":"3","frame.right":"3",
        "text.normal.color":"#dee9f5","text.focus.color":"#f4f9ff","text.toggle.color":"#f3f8ff",
        "text.press.color":"#f7faff","text.toggle.inactive.color":"#dfebf7","text.shadow":"false"})
    cfg=update(cfg,"GeneralColors",{
        "window.text.color":"#c7d6e7","inactive.window.text.color":"#adbed3",
        "highlight.color":"#315475","inactive.highlight.color":"#324863"})
    cfg=update(cfg,"StatusBar",{"frame":"false","interior":"false","text.normal.color":"#aebfd1"})
    # Preserve keyboard navigation with a narrow lower focus mark, instead
    # of the generic square dotted box that crosses the rounded corners.
    cfg=update(cfg,"Focus",{"frame":"true","interior":"false","frame.element":"calmfocus",
         "frame.top":"0","frame.left":"0","frame.right":"0","frame.bottom":"2","frame.expansion":"0"})
    extra=['<g id="calmfocus-bottom"><rect width="100" height="2" fill="#000" fill-opacity="0"/>'
           '<rect x="34" y="0" rx="1" width="32" height="2" fill="#abddff" fill-opacity=".72"/></g>']
    for state,ink,a,b in (("normal","#cfefff",0,0),("focused","#bfdeff",.082,.065),
                          ("pressed","#75c5ff",.195,.16),("toggled","#86c2f6",.145,.105)):
        for suffix,weight in (("",1),("-inactive",.81)):
            for mode in ("","expand-"):
                extra.append(piece(mode+"calmitem-"+state+suffix,ink,a*weight,b*weight))
    svg=svg.rsplit("</svg>",1)[0]+"".join(extra)+"</svg>\n"
    ET.fromstring(svg)
    return cfg,svg


class Dolphin(Part):
    name="dolphin"
    root=CONF/"Kvantum"/NAME
    keys={BAR:"FullWidth",ZOOM:"false",SIZE:"22",PREVIEW:None}
    desc="Dolphin · прозрачная строка состояния, мягкое выделение и контурные значки слева"

    def prepare(self):
        if local(CURRENT)!=SOURCE:
            raise Issue("Для этой версии нужен активный Kvantum IndigoPrism.")
        source=read_selector()
        new,add=selector(source)
        size=local(SIZE)
        return {"oldHash":sha(source.encode()),"entry":add,"previews":allowed_previews(),
                "size":size if size in ("16","18","20","22","24") else "22"}

    def desired(self,s):
        return {**self.keys,SIZE:s["meta"]["size"],PREVIEW:s["meta"]["previews"]}

    def assets(self,meta):
        src=CONF/"Kvantum"/SOURCE/SOURCE
        cfg,svg=style(src.with_suffix(".kvconfig").read_text(),src.with_suffix(".svg").read_text())
        return {NAME+".kvconfig":cfg.encode(),NAME+".svg":svg.encode()}

    def label(self,s):
        if local((KV,"Applications",NAME))!="dolphin":
            raise Issue("Профиль Dolphin не выбран.")
        return self.desc

    def activate(self,s):
        install_selector(s["meta"])

    def deactivate(self,s):
        undo_selector(s["meta"])
        if local(CURRENT)==NAME or local((KV,"Applications",NAME)) is not None:
            raise Issue("Профиль используется. Оставил его на диске.")
