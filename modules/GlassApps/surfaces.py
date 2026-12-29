"""Indigo Glass assets for KDE. Pure transformations, no session access."""
import re
import xml.etree.ElementTree as ET

THEME = "IndigoFjord"
PROFILE = THEME + ".profile"
DESKTOP = "org.kde.dolphin.desktop"
KVFILE = "Kvantum/kvantum.kvconfig"
ICONS = {
    "folder": "folder folder-open folder-blue stock_folder inode-directory",
    "doc": "folder-documents folder-text folder-txt",
    "music": "folder-sound folder-music library-music",
    "movies": "folder-video folder-videos",
    "download": "folder-download folder-downloads",
    "images": "folder-image folder-images folder-picture folder-pictures",
    "desktop": "folder-desktop user-desktop desktop",
    "share": "folder-public folder-publicshare",
    "templates": "folder-templates",
    "fav": "folder-favorites favorites",
    "code": "folder-development folder-build folder-projects",
    "clock": "folder-recent",
    "game": "folder-games",
    "home": "user-home folder-home",
    "cloud": "folder-cloud",
}


def icon_files(previous, archive):
    if not previous or any(c in previous for c in ",;\n\r/") or previous == THEME:
        previous = "breeze-dark"
    root = "icons/" + THEME + "/"
    theme = """[Icon Theme]
Name=Indigo Glass
Comment=Glacier blue folders and terminal
FollowsColorScheme=true
Inherits=""" + previous + """
Directories=places/scalable,apps/scalable

[places/scalable]
Context=Places
Size=64
Type=Scalable
MinSize=12
MaxSize=512

[apps/scalable]
Context=Applications
Size=64
Type=Scalable
MinSize=12
MaxSize=512
"""
    data = {root + "index.theme": theme.encode()}
    for key, names in ICONS.items():
        art = archive.read("art/" + key + ".svg")
        for name in names.split():
            data[root + "places/scalable/" + name + ".svg"] = art
    for app, which in (("org.kde.dolphin", "folder"), ("org.kde.konsole", "terminal")):
        data[root + "apps/scalable/" + app + ".svg"] = archive.read("art/" + which + ".svg")
    return data


def group(source, section):
    pattern = r"(?m)^\[" + re.escape(section) + r"\][ \t]*\r?$"
    match = re.search(pattern, source)
    if not match:
        return None
    start = match.end()
    end = re.search(r"(?m)^\[", source[start:])
    return start, start + end.start() if end else len(source)


def values(source, section):
    limits = group(source, section)
    if not limits:
        return {}
    out = {}
    for line in source[slice(*limits)].splitlines():
        if line.strip().startswith(("#", ";")) or "=" not in line:
            continue
        key, val = line.split("=", 1)
        out[key.strip()] = val.strip()
    return out


def patch(source, section, updates):
    # Preserve other sections, order, comments, translated names and key case.
    limits = group(source, section)
    if not limits:
        source = source.rstrip() + ("\n\n" if source.strip() else "") + "[" + section + "]\n"
        limits = group(source, section)
    left, right = limits
    block = source[left:right]
    for key, value in updates.items():
        expr = r"(?m)^[ \t]*" + re.escape(key) + r"[ \t]*=[^\n]*(?:\n|$)"
        if re.search(expr, block):
            block = re.sub(expr, lambda _: "" if value is None else key+"="+value+"\n", block)
        elif value is not None:
            block = block.rstrip() + "\n" + key + "=" + value + "\n"
    return source[:left] + block + source[right:]


def desktop(source):
    args = values(source, "Desktop Entry").get("Exec", "")
    match = re.fullmatch(r'((?:/usr/bin/)?dolphin)(\s.*)?', args)
    if not match or re.search(r"(^|\s)--?style[= ]", args):
        raise ValueError("У Dolphin нестандартная команда запуска. Локальный ярлык оставлен как есть.")
    # QApplication handles -style before Dolphin parses its own arguments.
    # No QT_STYLE_OVERRIDE leaks to applications launched from the file manager.
    new = match.group(1) + " -style kvantum" + (match.group(2) or "")
    return patch(source, "Desktop Entry", {"Exec":new, "DBusActivatable":"false"})


def kv_mapping(source):
    settings = values(source, "Applications")
    if THEME in settings:
        raise ValueError("В Kvantum уже есть запись с именем " + THEME + ".")
    edits = {}
    for key, raw in settings.items():
        entries = [x.strip() for x in raw.split(",")]
        if "dolphin" in entries:
            keep = [x for x in entries if x != "dolphin"]
            edits[key] = ", ".join(keep) or None
    edits[THEME] = "dolphin"
    return patch(source, "Applications", edits)


def widget_style(conf, svg):
    # The user's local KvMojave supplies controls. Keep every other app on
    # its existing style, including Konsole with native background blur.
    if "[%General]" not in conf or "[Window]" not in conf or "[Hacks]" not in conf:
        raise ValueError("Неизвестный формат темы KvMojave.")
    conf = patch(conf, "%General", {
        "composite":"true", "translucent_windows":"true", "blurring":"true",
        "popup_blurring":"true", "reduce_window_opacity":"0",
        "remove_extra_frames":"true", "layout_spacing":"5", "toolbar_icon_size":"20",
        "comment":"Indigo Glass for Dolphin · derived locally from KvMojave",
    })
    conf = patch(conf, "Hacks", {"transparent_dolphin_view":"true", "blur_translucent":"true"})
    conf = patch(conf, "GeneralColors", {
        "window.color":"#18263a", "inactive.window.color":"#162235",
        "base.color":"#111e31d5", "inactive.base.color":"#131f32dd",
        "alt.base.color":"#223858", "inactive.alt.base.color":"#1d304b",
        "button.color":"#2c415f", "light.color":"#586e91", "mid.light.color":"#425775",
        "mid.color":"#273c59", "dark.color":"#101d2e", "text.color":"#eff6ff",
        "window.text.color":"#e6f0ff", "button.text.color":"#e3efff",
        "inactive.window.text.color":"#cbdcf1", "inactive.text.color":"#cbdcf1",
        "disabled.text.color":"#93a9c5", "highlight.color":"#78c9ff",
        "inactive.highlight.color":"#84addc", "highlight.text.color":"#0a1a31",
        "inactive.highlight.text.color":"#0c1a31", "link.color":"#7edcff",
        "link.visited.color":"#bbbcff", "tooltip.base.color":"#162335"
    })
    # Match the actual window state IDs in this version. Fall back to the
    # packaged translucent window if Kvantum changes its SVG naming scheme.
    theme = ET.fromstring(svg)
    element = values(conf,"Window").get("interior.element","window")
    ids = {x.get("id","") for x in theme.iter()}
    states = sorted(i[len(element):] for i in ids if i.startswith(element) and
                    i[len(element):] in ("","-normal","-inactive","-normal-inactive","-inactive-normal"))
    if ("-normal" in states or "" in states) and "</svg>" in svg:
        additions = ['''<defs>
<linearGradient id="indigoFjordWindow" x1="0" x2="0.13" y1="0" y2="1">
 <stop stop-color="#1b304a" stop-opacity="0.81"/>
 <stop offset="0.33" stop-color="#121f34" stop-opacity="0.78"/>
 <stop offset="1" stop-color="#0e1a2e" stop-opacity="0.86"/>
</linearGradient></defs>''']
        for state in states:
            fill = 'fill="#152338" fill-opacity="0.85"' if "inactive" in state else 'fill="url(#indigoFjordWindow)"'
            additions.append('<rect id="indigofjord'+state+'" width="120" height="120" '+fill+'/>')
        svg = svg.rsplit("</svg>",1)[0] + "\n".join(additions) + "\n</svg>\n"
        ET.fromstring(svg)
        conf = patch(conf,"Window",{"interior":"true","interior.element":"indigofjord"})
    return conf, svg


def profile(source):
    if not source.strip():
        source = "[General]\nParent=FALLBACK/\n"
    # Preserve shell, font, history, encoding, mouse and key bindings.
    changes = {key: None for key in values(source,"General") if key.startswith("Name[")}
    changes.update({"Name":THEME, "TerminalMargin":"10"})
    source = patch(source,"General",changes)
    return patch(source,"Appearance",{"ColorScheme":THEME})


def konsole_colors():
    normal = "17233a ff899c 73e3bd ffd289 85baff c2a6ff 67dbec e1edff".split()
    bright = "758bab ffa6b6 9cf1d2 ffe2a5 a7d5ff d9c3ff a5f5ff f8fbff".split()
    faint = "11192a d57990 68c1ad e9b47e 72a3de b097db 63bacc c2d3ea".split()
    text = ["[General]", "Description=Indigo Glass", "Blur=true", "Opacity=0.79",
            "ColorRandomization=false"]
    for suffix,bg,fg,colors in (("", "0e1a2d","e6f1ff",normal),
                                ("Intense","122038","ffffff",bright),
                                ("Faint","101d31","b4c6de",faint)):
        for name, rgb in [("Background",bg),("Foreground",fg)] + [
                ("Color"+str(i),v) for i,v in enumerate(colors)]:
            text += ["", "["+name+suffix+"]",
                     "Color="+",".join(str(c) for c in bytes.fromhex(rgb))]
    return "\n".join(text) + "\n"
