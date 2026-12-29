import re
import xml.etree.ElementTree as ET
from nbase import CONF,KV,Issue,local
from edit import Edit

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


def redesign(cfg,svg):
    if not section(cfg,"Menu") or "prismtool-normal" not in svg or "novasheet-" in svg or "</svg>" not in svg:
        raise Issue("Ожидал исходный профиль Indigo Prism или Calm.")
    cfg=update(cfg,"%General",{"menu_shadow_depth":"0","menu_blur_radius":"12",
        "popup_blurring":"true","reduce_menu_opacity":"3","spread_menuitems":"false"})
    cfg=update(cfg,"Menu",{"frame":"true","interior":"true","frame.left":"12","frame.right":"12",
        "frame.top":"12","frame.bottom":"12","frame.expansion":"0",
        "frame.element":"novasheet","interior.element":"novasheet"})
    cfg=update(cfg,"MenuItem",{"frame":"true","interior":"true","frame.expansion":"24",
        "frame.element":"novarow","interior.element":"novarow","text.normal.color":"#ddeaff",
        "text.focus.color":"#f5faff","text.shadow":"false"})
    extra=[]
    for suffix in ("","-inactive"):
        extra.append(piece("novasheet-normal"+suffix,"#0e2037",.88,.21))
        for mode in ("","expand-"):
            for state,alpha in (("normal",0),("focused",.23),("pressed",.28),("toggled",.16)):
                extra.append(piece(mode+"novarow-"+state+suffix,"#78c7ff",alpha,alpha*.65))
    svg=svg.rsplit("</svg>",1)[0]+"".join(extra)+"</svg>\n"
    ET.fromstring(svg)
    return cfg.encode(),svg.encode()

class Menus(Edit):
    name="menus"
    root=CONF/"Kvantum"
    allowed=[n+"/"+n+"."+s for n in ("IndigoPrism","IndigoCalmDolphin") for s in ("kvconfig","svg")]
    desc="Меню приложений Kvantum · обновятся при их следующем открытии"
    def status(self):
        print(self.name+" · "+(self.desc if self.snapshot() else "нет установки"))
    def install(self):
        self.recover()
        if self.snapshot():return self.status()
        if local((KV,"General","theme"))!="IndigoPrism":
            raise Issue("Текущая тема Kvantum отличается от IndigoPrism.")
        orig={}; new={}
        for i in [0,2]:
            c,f=self.allowed[i:i+2]
            cfg=self.read(c);svg=self.read(f)
            if i and not cfg and not svg:continue
            if not cfg or not svg:raise Issue("Не хватает файлов профиля "+c)
            orig[c]=cfg;orig[f]=svg
            new[c],new[f]=redesign(cfg.decode(),svg.decode())
        self.commit(None,orig,new,{})
        print("✓ "+self.desc)
