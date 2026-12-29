"""FrameSvg production and source checks shared with Indigo Tips."""
import math
import re
import xml.etree.ElementTree as ET
import nbase

NAME="indigo-tips"
BASES=("indigo-liquid","indigo-lens","indigo-glass")
FX="Effect-blurplus"
PAN="widgets/panel-background.svg"
Problem=nbase.Issue

def get(f,g,k,d):
    return nbase.get((f,g,k),d)

def radii():
    # This build of Glass uses the normal window radii for Wayland tooltips.
    # No changes to the effect or to the rounding of any other type of window.
    if get("kwinrc",FX,"UseDeclaredCornerRadius","false").lower() in ("true","1","yes","on"):
        return 16,16
    def read(side):
        try:
            n=float(get("kwinrc",FX,side+"CornerRadius","18"))
        except ValueError:
            return 18
        # A tooltip can be just one short line. Keep nine-slice tiles small.
        return min(22,max(4,math.floor(n+.5))) if math.isfinite(n) and n>0 else 16
    return read("Top"),read("Bottom")


def tooltip(top,bottom,opaque=False):
    """KSvg nine-slice frames. One shared silhouette, a hairline and exterior shadow."""
    # Keep tile boundaries on full device pixels at 100%, 125%, 150% and 175%.
    # Only the tile beyond the tangent grows. The two painted radii stay exact.
    n=4*((max(top,bottom)+3)//4)
    m=40
    pad=12
    margin=max(12,n-6)
    full=2*n+m
    defs=[]
    tiles=[]
    ink="#10213a"
    opacity="1" if opaque else ".65"
    light="#d5eaff"
    strengths={"top":.305,"left":.178,"right":.178,"bottom":.122}

    def rect(x,y,w,h,color,alpha=1):
        return f'<rect x="{x}" y="{y}" width="{w}" height="{h}" fill="{color}" fill-opacity="{alpha}"/>'
    def path(d,color,alpha=1):
        return f'<path d="{d}" fill="{color}" fill-opacity="{alpha}"/>'
    def gradient(kind,key,axis,stops):
        colors=''.join(f'<stop offset="{offset:.7f}" stop-color="{color}" stop-opacity="{a}"/>' for offset,color,a in stops)
        defs.append(f'<{kind} id="{key}" gradientUnits="userSpaceOnUse" {axis}>{colors}</{kind}>')
        return 'url(#'+key+')'
    def place(key,x,y,art,sx=1,sy=1):
        # The child transform is also respected by render(elementId) in Qt SVG.
        tiles.append(f'<g id="{key}"><g transform="translate({x} {y}) scale({sx} {sy})">{art}</g></g>')

    for row,prefix in enumerate(("","mask-","shadow-")):
        mask=prefix=="mask-"
        shadow=prefix=="shadow-"
        p=pad if shadow else 0
        k=n+p
        x=6
        y=6+row*(full+2*pad+12)
        width=2*k+m
        color="#000000" if mask else ink
        a=1 if mask else opacity
        place(prefix+"center",x+k,y+k,rect(0,0,m,m,color,0 if shadow else a))
        # Fade to zero just inside the silhouette. No dark band under the glass.
        fade=((0,0),(.20,.016),(.48,.068),(.76,.15),(.93,.22),(1,0))
        for i,side in enumerate(("top","right","bottom","left")):
            horiz=(i%2==0)
            w,h=(m,k) if horiz else (k,m)
            if shadow:
                axis='x1="0" y1="0" '+(f'x2="0" y2="{pad}"' if horiz else f'x2="{pad}" y2="0"')
                brush=gradient("linearGradient","shade-"+side,axis,[(v,"#010712",b) for v,b in fade])
                art=rect(0,0,w,h,brush)
            else:
                art=rect(0,0,w,h,color,a)
                if not mask:
                    # Inset one pixel from the compositor's antialiased outer edge.
                    art+=rect(0,1,w,1,light,strengths[side]) if horiz else rect(1,0,1,h,light,strengths[side])
            place(prefix+side,x+(k if horiz else width if i==1 else 0),
                  y+(k if not horiz else width if i==2 else 0),art,-1 if i==1 else 1,-1 if i==2 else 1)
            gap=pad if shadow else margin
            place(prefix+"hint-"+side+"-margin",x+width+4,y+i*18,rect(0,0,1 if horiz else gap,gap if horiz else 1,"#e700ff"))

        for v,r in (("top",top),("bottom",bottom)):
            for h in ("left","right"):
                label=v+h
                if shadow:
                    j=r+pad
                    axis=f'cx="{j}" cy="{j}" r="{j}" fx="{j}" fy="{j}"'
                    brush=gradient("radialGradient","shade-"+label,axis,
                                   [(1-(pad*step/j),"#010712",b) for step,b in reversed(fade)])
                    art=rect(0,0,j,j,brush)
                    if k>j:
                        art+=rect(j,0,k-j,k,"url(#shade-"+v+")")+rect(0,j,j,k-j,"url(#shade-"+h+")")
                else:
                    d=f'M0 {n}V{r}A{r} {r} 0 0 1 {r} 0H{n}V{n}Z'
                    art=path(d,color,a)
                    if not mask:
                        # Both tangents meet the matching side at exactly equal opacity.
                        axis=f'x1="{r-1}" y1="1" x2="1" y2="{r-1}"'
                        brush=gradient("linearGradient","pearl-"+label,axis,
                                       [(0,light,strengths[v]),(1,light,strengths[h])])
                        line=(f'M{n} 1H{r}A{r-1} {r-1} 0 0 0 1 {r}V{n}H2V{r}'
                              f'A{r-2} {r-2} 0 0 1 {r} 2H{n}Z')
                        art+=path(line,brush)
                place(prefix+label,x+(width if h=="right" else 0),y+(width if v=="bottom" else 0),
                      art,1 if h=="left" else -1,1 if v=="top" else -1)
        place(prefix+"hint-stretch-borders",x+width+23,y,rect(0,0,2,2,"#e700ff"))
    w=full+2*pad+38
    height=(full+2*pad+12)*3
    svg=(f'<svg xmlns="http://www.w3.org/2000/svg" width="{w}" height="{height}" viewBox="0 0 {w} {height}">'
         '<defs>'+''.join(defs)+'</defs>'+''.join(tiles)+'</svg>\n')
    doc=ET.fromstring(svg)
    ids=[e.get("id") for e in doc.iter() if e.get("id")]
    if len(set(ids))!=len(ids) or not all(prefix+part in ids for prefix in ("","shadow-","mask-")
            for part in ("center","left","top","right","bottom","topleft","topright","bottomleft","bottomright")):
        raise Problem("Не удалось проверить контур SVG.")
    return svg.encode()


def manifest(root):
    if root.is_symlink() or not root.is_dir():
        raise Problem("Не найден локальный каталог стиля "+root.name+".")
    result={}
    for f in root.rglob("*"):
        rel=f.relative_to(root).as_posix()
        if f.is_symlink():
            raise Problem("Сохранил каталог с символической ссылкой · "+rel)
        if f.is_dir() or f.name==".directory":
            continue
        if not (rel in ("metadata.json","plasmarc") or re.fullmatch(
                r"(?:(?:translucent|opaque|solid)/)?(?:dialogs/background|widgets/(?:tooltip|panel-background|background))\.svg",rel)):
            raise Problem("Нашёл дополнительный файл темы, оставил его на месте · "+rel)
        if not f.is_file() or f.stat().st_size>4*1024*1024:
            raise Problem("Необычный файл в теме · "+rel)
        result[rel]=f.read_bytes()
    if not {"metadata.json","plasmarc",PAN}<=result.keys():
        raise Problem("Не хватает файлов исходной темы Indigo.")
    return result
