import xml.etree.ElementTree as ET

# A nine-part KSvg surface. Radius comes from the live panel's logical height.
# The separate binary mask is the region Plasma passes to KWin for blur and refraction.
def surface(height):
    r=height//2
    mid=44
    size=2*r+mid
    defs=[]
    shapes=[]
    def rect(i,x,y,w,h,fill):
        shapes.append(f'<rect id="{i}" x="{x}" y="{y}" width="{w}" height="{h}" fill="{fill}"/>')
    def path(i,d,fill):
        shapes.append(f'<path id="{i}" d="{d}" fill="{fill}"/>')
    def gradient(kind, name, xy):
        # Stops go from the core to the outermost edge of the lens.
        stops=[(0,"#10223e",.285),(.27,"#142949",.26),(.58,"#244568",.17),
               (.78,"#457ca4",.12),(.91,"#9ee3ff",.17),(.952,"#d1efff",.27),
               (.975,"#ebfaff",.70),(1,"#e1f3ff",.44)]
        defs.append('<'+kind+' id="'+name+'" '+xy+'>'+
                    ''.join(f'<stop offset="{d}" stop-color="{c}" stop-opacity="{a}"/>' for d,c,a in stops)
                    +'</'+kind+'>')
    corners=("topleft","topright","bottomright","bottomleft")
    sides=("top","right","bottom","left")
    for idx, (dx,dy) in enumerate(((0,-1),(1,0),(0,1),(-1,0))):
        x1,y1=int(dx<0),int(dy<0)
        gradient("linearGradient","side"+str(idx),f'x1="{x1}" y1="{y1}" x2="{x1+dx}" y2="{y1+dy}"')
        cx=int(idx in (0,3))
        cy=int(idx<2)
        gradient("radialGradient","curve"+str(idx),f'cx="{cx}" cy="{cy}" r="1" fx="{cx}" fy="{cy}"')
    for row,prefix in enumerate(("", "mask-", "floating-", "mask-floating-")):
        mask=prefix.startswith("mask")
        x=10
        y=10+row*(size+20)
        fill="#000000" if mask else "#10223e"
        rect(prefix+"center",x+r,y+r,mid,mid,fill)
        if not mask:
            shapes[-1]=shapes[-1].replace('/>',' fill-opacity="0.285"/>')
        for i in range(4):
            sx,sy=(1 if i in (1,2) else -1),(1 if i>=2 else -1)
            cx=x+r+(mid if sx>0 else 0)
            cy=y+r+(mid if sy>0 else 0)
            sweep=int(sx==sy)
            d=f'M{cx} {cy} L{cx+sx*r} {cy} A{r} {r} 0 0 {sweep} {cx} {cy+sy*r} Z'
            path(prefix+corners[i],d,fill if mask else f'url(#curve{i})')
            rect(prefix+sides[i],(x+r,x+r+mid,x+r,x)[i],(y,y+r,y+r+mid,y+r)[i],
                 r if i%2 else mid,mid if i%2 else r,fill if mask else f'url(#side{i})')
            if not mask:
                # Floating margins separate all four sides from screen and window.
                gap=6 if prefix=="floating-" else (min(16,r) if i%2 else 5)
                rect(prefix+"hint-"+sides[i]+"-margin",x+size+6,y+i*15,
                     gap if i%2 else 1,1 if i%2 else gap,"#ff00cc")
        rect(prefix+"hint-stretch-borders",x+size+26,y,2,2,"#ff00cc")
    w,h=size+52,(size+20)*4
    svg=(f'<svg xmlns="http://www.w3.org/2000/svg" width="{w}" height="{h}" viewBox="0 0 {w} {h}">'
         +'<defs>'+''.join(defs)+'</defs>'+''.join(shapes)+'</svg>\n')
    ET.fromstring(svg)
    return svg.encode()
