"""Non-destructive Kvantum variant built locally from the installed IndigoLiquid."""
import re
import xml.etree.ElementTree as ET
from infra import Issue, Part, KV, CONF, local
NAME="IndigoPrism"
BASE="IndigoLiquid"
PICK=(KV,"General","theme")


def edit(s,section,changes):
    m=re.search(r"^\["+re.escape(section)+r"\][ \t]*\r?$",s,re.M)
    if not m:
        raise Issue("Не нашёл раздел "+section+" в теме Indigo Liquid.")
    start=m.end()+1
    end=s.find("\n[",start)
    end=len(s) if end<0 else end+1
    block=s[start:end]
    for k,v in changes.items():
        pat=r"^"+re.escape(k)+r"\s*=.*$"
        if re.search(pat,block,re.M):
            block=re.sub(pat,k+"="+v,block,flags=re.M)
        else:
            block=block.rstrip()+"\n"+k+"="+v+"\n"
    return s[:start]+block+s[end:]


def slices(name,colour,alpha,shine):
    # Nine alpha-only pieces. Each face has the same edge colour on both
    # sides of every slice, even in a group of joined toolbar buttons.
    parts=[]
    def add(suffix,body):
        parts.append('<g id="'+name+suffix+'">'+body+'</g>')
    def rect(x,y,w,h,fill,op):
        return f'<rect x="{x}" y="{y}" width="{w}" height="{h}" fill="{fill}" fill-opacity="{op:.3f}"/>'
    def surface(w,h):
        return rect(0,0,w,h,colour,alpha)
    add("",surface(20,20))
    for label in ("left","right","top","bottom"):
        hor=label in ("top","bottom")
        edge={"top":shine,"left":shine*.5,"right":shine*.49,"bottom":shine*.32}[label]
        add("-"+label,surface(20,5)+rect(0,0 if label=="top" else 4,20,1,"#e3f7ff",edge)
            if hor else surface(5,20)+rect(0 if label=="left" else 4,0,1,20,"#e3f7ff",edge))
    for label,tx,ty,bright in (("topleft",1,1,.8),("topright",-1,1,.78),
                               ("bottomleft",1,-1,.42),("bottomright",-1,-1,.4)):
        transform=f'translate({5 if tx<0 else 0} {5 if ty<0 else 0}) scale({tx} {ty})'
        add("-"+label,f'<g transform="{transform}"><path d="M0 5 A5 5 0 0 1 5 0 V5 Z" fill="{colour}" fill-opacity="{alpha:.3f}"/>'
            f'<path d="M0 5 A5 5 0 0 1 5 0 V1 A4 4 0 0 0 1 5 Z" fill="#ecfbff" fill-opacity="{shine*bright:.3f}"/></g>')
    return ''.join(parts)


def build(conf,svg):
    if 'igpane-normal' not in svg or 'prismtool-normal' in svg or '</svg>' not in svg:
        raise Issue("В качестве основы нужна предыдущая тема Indigo Liquid.")
    conf=edit(conf,"%General",{"comment":"Indigo Prism · clear controls"})
    conf=edit(conf,"GeneralColors",{
        "button.color":"#243f5b","button.text.color":"#f2faff",
        "highlight.color":"#286594","inactive.highlight.color":"#355577",
        "highlight.text.color":"#f4fcff","inactive.highlight.text.color":"#deedff"})
    controls={"PanelButtonCommand":"prismcmd","PanelButtonTool":"prismtool",
              "ToolbarButton":"prismtool","ToolbarLineEdit":"prismfield",
              "LineEdit":"prismfield","Tab":"prismtool","ItemView":"prismitem"}
    for group,base in controls.items():
        # Leave global spacing and the dimensions of inherited controls intact.
        opts={"frame":"true","interior":"true","interior.element":base,"frame.element":base,
              "text.normal.color":"#e7f5ff","text.focus.color":"#ffffff","text.press.color":"#ffffff",
              "text.toggle.color":"#ffffff","text.normal.inactive.color":"#d5e5f7",
              "text.toggle.inactive.color":"#e0eeff","text.press.inactive.color":"#e0eeff",
              "text.shadow":"false"}
        if group!="PanelButtonCommand":
            opts.update({"frame.expansion":"0","frame.left":"5","frame.right":"5",
                         "frame.top":"4","frame.bottom":"4"})
        if group=="LineEdit" or group=="ToolbarLineEdit":
            opts.update({"frame.expandedElement":base,"interior.expandedElement":base})
        if group in ("ToolbarButton","PanelButtonTool","Tab"):
            opts.update({"text.margin.top":"1","text.margin.bottom":"1"})
        if group=="ItemView":
            opts.update({"frame.top":"2","frame.bottom":"2","frame.left":"3","frame.right":"3"})
        conf=edit(conf,group,opts)
    out=[]
    for base,rgb,a,b in (("prismcmd","#a7d6ff",.145,.27),("prismtool","#aadfff",.095,.20),
                         ("prismfield","#071933",.25,.23),("prismitem","#7ddaff",0,0)):
        for state,col,alpha,edge in (
                ("normal",rgb,a,b),("focused","#87d9ff",.205,.43),
                ("pressed","#388eda",.46,.30),("toggled","#45aeff",.37,.39),
                ("disabled",rgb,a*.65,b*.52)):
            if state=="focused" and base=="prismfield":
                col,alpha,edge="#0a2b4d",.42,.58
            if state=="focused" and base=="prismitem":
                alpha,edge=.14,.14
            for suffix,m in (("",1),("-inactive",.78)):
                out.append(slices(base+"-"+state+suffix,col,alpha*m,edge*m))
    svg=svg.rsplit('</svg>',1)[0]+''.join(out)+'</svg>\n'
    ET.fromstring(svg)
    return conf,svg


class Buttons(Part):
    name="buttons"
    root=CONF/"Kvantum"/NAME
    keys={PICK:NAME}
    desc="Полупрозрачные кнопки, вкладки и строка пути Kvantum"

    def prepare(self):
        if local(PICK)!=BASE:
            raise Issue("Текущая тема Kvantum отличается от Indigo Liquid. Сохранил её.")
        return {}

    def assets(self,meta):
        src=CONF/"Kvantum"/BASE/BASE
        conf,svg=build(src.with_suffix(".kvconfig").read_text(),src.with_suffix(".svg").read_text())
        return {NAME+".kvconfig":conf.encode(),NAME+".svg":svg.encode()}

    def deactivate(self,s):
        if local(PICK)==NAME:
            raise Issue("Новая тема ещё выбрана в Kvantum.")
