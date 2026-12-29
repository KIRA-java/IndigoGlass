#!/usr/bin/env python3
"""Indigo Liquid • Plasma 6.8 + Kvantum (Qt6) + 4v3ngR Glass 2ef07fa.
Run in Konsole: python3 GlassWindows.py [apply|status|test|undo]
No daemon, downloads or administrator privileges. Uses the user's installed KvMojave.
"""
import argparse
import contextlib
import fcntl
import hashlib
import json
import os
from pathlib import Path
import re
import shlex
import shutil
import stat
import subprocess as sp
import sys
import tempfile
import time
import xml.etree.ElementTree as ET

HOME = Path.home()
CFG = Path(os.getenv("XDG_CONFIG_HOME") or HOME/".config")
DATA = Path(os.getenv("XDG_DATA_HOME") or HOME/".local/share")
STATE = Path(os.getenv("XDG_STATE_HOME") or HOME/".local/state")/"cachy-indigo/windows-v1"
SAVE = STATE/"settings.json"
KV = CFG/"Kvantum/kvantum.kvconfig"
NAME = "IndigoLiquid"
STYLE = "indigo-liquid"
STYLES = DATA/"plasma/desktoptheme"
PROFILE = NAME+".profile"
from paths6 import plugin,mojave
MOJAVE = mojave()
PLUGIN = plugin("styles/libkvantum.so")
RUN = "python3 "+shlex.quote(str(Path(__file__).resolve()))
FX = ("org.kde.KWin", "/Effects", "org.kde.kwin.Effects")
GROUP = "Effect-blurplus"
ABSENT = "__indigo_liquid_unset_40e6__"
GLASS = {
    "RefractionExcludeWindows":"false", "RefractionExcludeMenus":"false",
    "RefractionExcludeTooltips":"false", "RefractionExcludeOSD":"false",
    "BlurStrength":"3", "BlurFinetune":"3", "DecorationBlurStrength":"3",
    "TopCornerRadius":"14", "BottomCornerRadius":"14", "MenuCornerRadius":"12",
    "RoundCornersOfMaximizedWindows":"false",
    # KWin subtracts opaque client regions from the frame on Wayland.
    # Respect client masks instead of forcing the entire surface to blur.
    "BlurDecorations":"true", "IgnoreContentBlurRegion":"false",
    "EdgeLighting":"true", "EdgeLightingDock":"true",
}
# In this Glass build EdgeLightingDock=true EXCLUDES the dock from edge lighting.
# Do not change refraction strength, dock radius, dock blur, panel layout or opacity.
KEYS = {("kwinrc",GROUP,k):v for k,v in GLASS.items()}
FROST = os.environ.get("INDIGO_PROFILE")=="frost"
if FROST: KEYS.clear()
KEYS.update({
    ("kdeglobals","Colors:Header","BackgroundNormal"):"18,33,55,115",
    ("kdeglobals","Colors:Header][Inactive","BackgroundNormal"):"17,30,51,129",
    ("kdeglobals","KDE","widgetStyle"):"kvantum",
    ("konsolerc","Desktop Entry","DefaultProfile"):PROFILE,
})


class Issue(Exception):
    pass


def run(*args):
    p=sp.run(args, text=True, errors="replace", timeout=20, capture_output=True)
    if p.returncode:
        raise Issue(args[0]+" — "+(p.stderr or p.stdout or str(p.returncode)).strip()[-320:])
    return p.stdout.rstrip("\r\n")


def read(path):
    if path.is_symlink() or (path.exists() and not path.is_file()):
        raise Issue("Необычный тип файла. Оставил как есть "+str(path))
    return path.read_bytes() if path.exists() else None


def atomic(path, data, mode=0o600):
    if path.is_symlink():
        raise Issue("Путь оказался ссылкой "+str(path))
    path.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.NamedTemporaryFile(dir=path.parent, delete=False) as out:
        tmp=Path(out.name)
        try:
            os.fchmod(out.fileno(),mode)
            out.write(data)
            out.flush()
            os.fsync(out.fileno())
            os.replace(tmp,path)
        finally:
            tmp.unlink(missing_ok=True)


def digest(blob):
    return hashlib.sha256(blob).hexdigest()


def fields(file, section, key):
    a=["--file",file]
    for part in section.split("]["):
        a+=["--group",part]
    return a+["--key",key]


def get(file, section, key, default=ABSENT):
    return run("kreadconfig6",*fields(file,section,key),"--default",default)


def local_value(item):
    file,section,key=item
    body=(read(CFG/file) or b"").decode("utf-8")
    keys=values(body,section)
    if any(n.startswith(key+"[$") for n in keys):
        raise Issue("В настройке "+key+" есть особые атрибуты KConfig.")
    return get(*item) if key in keys else None


def set_key(item, value):
    if local_value(item)==value:
        return
    args=fields(*item)
    if item[0]=="kdeglobals" and item[1].startswith("Colors:Header"):
        args+=["--notify"]
    run("kwriteconfig6",*args,*(["--delete"] if value is None else ["--",value]))
    if local_value(item)!=value:
        raise Issue("KDE не сохранила "+item[0]+" · "+item[2])


def desktop():
    return get("plasmarc","Theme","name","default")


def select_style(name):
    if desktop()==name:
        return
    run("plasma-apply-desktoptheme",name)
    for _ in range(10):
        if desktop()==name:
            return
        time.sleep(.15)
    raise Issue("Plasma не подтвердила стиль "+name)


def loaded():
    data=json.loads(run("busctl","--user","--json=short","get-property",*FX,"loadedEffects"))["data"]
    if isinstance(data,list) and len(data)==1 and isinstance(data[0],list):
        data=data[0]
    return set(data)


def reload_glass():
    run("busctl","--user","call",*FX,"reconfigureEffect","s","glass")
    time.sleep(.25)
    if "glass" not in loaded():
        raise Issue("KWin не подтвердил загрузку Glass.")


def span(text,section):
    start=re.search(r"^\["+re.escape(section)+r"\][ \t]*\r?$",text,re.M)
    if not start:
        return None
    end=re.search(r"^\[",text[start.end():],re.M)
    return (start.end(),start.end()+end.start() if end else len(text))


def values(text,section):
    bounds=span(text,section)
    data={}
    if bounds:
        for line in text[slice(*bounds)].splitlines():
            if "=" in line and not line.lstrip().startswith(("#",";")):
                k,v=line.split("=",1)
                data[k.strip()]=v.strip()
    return data


def edit(text,section,changes):
    if not span(text,section):
        if all(v is None for v in changes.values()):
            return text
        text=(text.rstrip()+"\n\n" if text else "")+"["+section+"]\n"
    left,right=span(text,section)
    body=text[left:right]
    for key,value in changes.items():
        pattern=r"^[ \t]*"+re.escape(key)+r"[ \t]*=[^\n]*(?:\n|$)"
        entry="" if value is None else key+"="+value+"\n"
        if re.search(pattern,body,re.M):
            body=re.sub(pattern,lambda _:entry,body,flags=re.M)
        elif entry:
            body=body.rstrip()+"\n"+entry
    return text[:left]+body+text[right:]


def chooser(text):
    # QSettings maps root keys to [General] and a real General group to [%General].
    # The earlier IndigoFjord assignment would override the new default for Dolphin.
    apps=values(text,"Applications")
    before=apps.get("IndigoFjord")
    if before:
        rest=[a.strip() for a in before.split(",") if a.strip().lower() not in ("dolphin","konsole")]
        text=edit(text,"Applications",{"IndigoFjord":", ".join(rest) or None})
    return edit(text,"General",{"theme":NAME})


def kvantum(conf,svg):
    if not all(span(conf,s) for s in ("%General","Window","GeneralColors","Hacks")):
        raise Issue("Не распознал локальную тему KvMojave.")
    conf=edit(conf,"%General",{
        "comment":"Indigo Liquid · local KvMojave variant for Plasma 6",
        "composite":"true","translucent_windows":"true","blurring":"true",
        "popup_blurring":"true","reduce_window_opacity":"8","reduce_menu_opacity":"31",
        "remove_extra_frames":"true","toolbar_icon_size":"20","layout_spacing":"5",
        "no_window_pattern":"true","menu_blur_radius":"6",
    })
    conf=edit(conf,"Hacks",{"transparent_dolphin_view":"true","blur_translucent":"true",
                            "blur_only_active_window":"false","transparent_ktitle_label":"true"})
    pal={
        "window.color":"#142740","inactive.window.color":"#152339",
        "base.color":"#0c182b55","inactive.base.color":"#0e1a2e66",
        "alt.base.color":"#3752742c","inactive.alt.base.color":"#394c672a",
        "button.color":"#293e59","light.color":"#627d9e","mid.light.color":"#466080",
        "mid.color":"#284362","dark.color":"#11223c","text.color":"#f3f8ff",
        "window.text.color":"#f0f7ff","button.text.color":"#e7f2ff",
        "inactive.window.text.color":"#dce8f8","inactive.text.color":"#e1eaf6",
        "disabled.text.color":"#93a9c5","highlight.color":"#90d8ff",
        "inactive.highlight.color":"#8bbddc","highlight.text.color":"#071728",
        "inactive.highlight.text.color":"#0b192c","link.color":"#86d9ff",
        "link.visited.color":"#c3c0ff","tooltip.base.color":"#13223c",
    }
    conf=edit(conf,"GeneralColors",pal)
    # Override only translucent surfaces. Keep KvMojave's opaque fallback, padding,
    # shadows, text and control artwork. Both [Dialog] and [Window] paths matter.
    layers={
        "WindowTranslucent":("igpane",(.59,.51,.56)),
        "DialogTranslucent":("igdialog",(.68,.58,.64)),
        "Toolbar":("igtools",(.23,.10,.16)),
        "MenuBar":("igtools",(.23,.10,.16)),
        "Dock":("igside",(.18,.12,.19)),
    }
    emitted=set()
    gradients=[]
    elements=[]
    for group,(base,steps) in layers.items():
        opts={"interior":"true","interior.element":base}
        if group in ("Toolbar","MenuBar","Dock"):
            opts["frame"]="false"
        conf=edit(conf,group,opts)
        if base in emitted:
            continue
        emitted.add(base)
        for suffix,extra in (("-normal",0),("-normal-inactive",.05),("-focused",0)):
            name=base+suffix
            stops="".join(f'<stop offset="{pos}" stop-color="{color}" stop-opacity="{v+extra:.2f}"/>'
                          for pos,color,v in zip(("0",".35","1"),("#203957","#0e1c34","#0a1930"),steps))
            gradients.append(f'<linearGradient id="{name}G" x1="0" x2=".12" y1="0" y2="1">{stops}</linearGradient>')
            elements.append(f'<rect id="{name}" width="100" height="100" fill="url(#{name}G)"/>')
    if "</svg>" not in svg:
        raise Issue("В KvMojave не нашёл конец SVG.")
    svg=svg.rsplit("</svg>",1)[0]+"\n<defs>"+"".join(gradients)+"</defs>\n"+"\n".join(elements)+"\n</svg>\n"
    ET.fromstring(svg)
    return conf,svg


def terminal():
    parent=get("konsolerc","Desktop Entry","DefaultProfile","")
    if parent in ("","Built-in","Built-in.profile","FALLBACK/"):
        parent="FALLBACK/"
    elif Path(parent).name!=parent or parent==PROFILE or not parent.endswith(".profile"):
        raise Issue("Нестандартное имя исходного профиля Konsole.")
    # Inherit the user's shell, font, scrollback and shortcuts without copying them.
    profile=f"[General]\nName={NAME}\nParent={parent}\n\n[Appearance]\nColorScheme={NAME}\n"
    source=DATA/"konsole/IndigoFjord.colorscheme"
    text=source.read_text() if source.is_file() else ""
    if not text:
        for suffix,palette in (
            ("","17233a ff899c 73e3bd ffd289 85baff c2a6ff 67dbec e1edff"),
            ("Intense","758bab ffa6b6 9cf1d2 ffe2a5 a7d5ff d9c3ff a5f5ff f8fbff"),
            ("Faint","11192a d57990 68c1ad e9b47e 72a3de b097db 63bacc c2d3ea")):
            for i,hexcode in enumerate(palette.split()):
                text=edit(text,"Color"+str(i)+suffix,{"Color":",".join(map(str,bytes.fromhex(hexcode)))})
    text=edit(text,"General",{"Description":"Indigo Liquid","Blur":"true","Opacity":"0.57",
                              "ColorRandomization":"false","Wallpaper":None})
    for suffix in ("","Intense","Faint"):
        text=edit(text,"Background"+suffix,{"Color":"10,23,43"})
        text=edit(text,"Foreground"+suffix,{"Color":"238,247,255" if suffix!="Faint" else "202,222,247"})
    return profile,text


def plasma_files():
    # Keep the existing GlassLens panels byte for byte. Only recolour popup fills
    # in an independent theme. No PlasmaShell script and no panel property writes.
    if desktop()!="indigo-lens" or not shutil.which("plasma-apply-desktoptheme"):
        return {}
    root=STYLES/"indigo-lens"
    meta=json.loads((root/"metadata.json").read_text())
    meta["KPlugin"].update(Id=STYLE,Name="Indigo Liquid",Description="Glass panel, menus and dialogs")
    items={"metadata.json":json.dumps(meta,indent=2).encode(),"plasmarc":(root/"plasmarc").read_bytes()}
    for mode in ("","translucent/","solid/","opaque/"):
        path=mode+"widgets/panel-background.svg"
        if (root/path).is_file():
            items[path]=(root/path).read_bytes()
    if "widgets/panel-background.svg" not in items:
        raise Issue("Не найден установленный фон панели.")
    count=0
    for mode in ("","translucent/","opaque/"):
        for name,alpha in (("dialogs/background.svg",".54"),("widgets/background.svg",".55"),
                           ("widgets/tooltip.svg",".65")):
            path=mode+name
            if (root/path).is_file():
                art=(root/path).read_text()
                if mode!="opaque/":
                    art,n=re.subn(r'fill="#141c35" fill-opacity="[0-9.]+"',
                                  f'fill="#10213a" fill-opacity="{alpha}"',art)
                    count+=n
                ET.fromstring(art)
                items[path]=art.encode()
    if count==0:
        return {}
    return {STYLES/STYLE/name:value for name,value in items.items()}


def generate():
    if not PLUGIN.is_file() or not all(MOJAVE.with_suffix(s).is_file() for s in (".kvconfig",".svg")):
        raise Issue("Нужны Kvantum для Qt 6 и KvMojave.")
    config,art=kvantum(MOJAVE.with_suffix(".kvconfig").read_text(),MOJAVE.with_suffix(".svg").read_text())
    profile,colors=terminal()
    path=CFG/"Kvantum"/NAME
    files={path/(NAME+".kvconfig"):config.encode(),path/(NAME+".svg"):art.encode(),
           DATA/"konsole"/PROFILE:profile.encode(),DATA/"konsole"/(NAME+".colorscheme"):colors.encode()}
    plasma=plasma_files()
    if plasma and (STYLES/STYLE).exists():
        raise Issue("В Plasma уже есть одноимённая тема "+STYLE)
    if path.exists():
        raise Issue("В Kvantum уже есть каталог "+str(path))
    files.update(plasma)
    for p in files:
        if read(p) is not None:
            raise Issue("Такой файл уже есть, сохранил оригинал "+str(p))
    return files,bool(plasma)


def check_effect():
    if FROST:return
    active=loaded()
    if "glass" not in active:
        raise Issue("Плагин Glass сейчас выключен. Включи Glass в эффектах KDE и запусти снова.")
    try:
        if not float(get("kwinrc",GROUP,"RefractionStrength","0"))>0:
            raise Issue("У Glass нулевая сила преломления. Сначала включи профиль для панели.")
    except ValueError:
        raise Issue("Не удалось прочитать силу преломления Glass.")
    if "blur" in active or "translucency" in active:
        print("Вместе с Glass активен другой эффект прозрачности. Проверь эффекты KWin.")
    allow=get("kwinrc",GROUP,"BlurMatching","false").lower() in ("true","1")
    names=set(get("kwinrc",GROUP,"WindowClasses","").splitlines())
    for name in ("dolphin","konsole"):
        match=bool(names & {name,"org.kde."+name})
        if bool(match)!=allow:
            raise Issue("Фильтр окон Glass исключает "+name+". Разреши его в настройках Glass.")


def remember(files,plasma):
    old=read(KV)
    text=old.decode() if old is not None else ""
    modified=chooser(text)
    if values(text,"General").get("theme")==NAME or desktop()==STYLE:
        raise Issue("Уже используется одноимённая тема. Сохранил её без изменений.")
    s={"version":1,"keys":[[list(item),local_value(item)] for item in KEYS],
       "kv":None if old is None else text,"mode":stat.S_IMODE(KV.stat().st_mode) if old is not None else 0o600,
       "plasma":plasma,"files":{str(p):digest(b) for p,b in files.items()}}
    atomic(SAVE,json.dumps(s,ensure_ascii=False,indent=2).encode())
    return s,modified.encode()


def allowed(path):
    if path in (DATA/"konsole"/PROFILE,DATA/"konsole"/(NAME+".colorscheme")):
        return True
    if path.parent==CFG/"Kvantum"/NAME and path.name in (NAME+".kvconfig",NAME+".svg"):
        return True
    root=STYLES/STYLE
    if not path.is_relative_to(root) or ".." in path.parts or not path.resolve().is_relative_to(root.resolve()):
        return False
    rel=path.relative_to(root).as_posix()
    return rel in ("metadata.json","plasmarc") or bool(re.fullmatch(
        r"(?:(?:translucent|opaque|solid)/)?(?:dialogs/background|widgets/(?:tooltip|panel-background|background))\.svg",rel))


def validate(s):
    if s.get("version")!=1 or [tuple(k) for k,v in s["keys"]]!=list(KEYS) or any(
            not allowed(Path(p)) for p in s["files"]):
        raise Issue("Копия настроек создана в другом окружении.")
    return s


def restore_kv(s):
    old=s["kv"]
    data=read(KV)
    if data==(None if old is None else old.encode()):
        return
    if data is None:
        return
    previous=old or ""
    if data==chooser(previous).encode():
        if old is None:
            KV.unlink()
        else:
            atomic(KV,old.encode(),s["mode"])
        return
    # Someone changed a different mapping since installation. Merge both edits.
    text=data.decode()
    for section,key in (("General","theme"),("Applications","IndigoFjord")):
        if values(text,section).get(key)==values(chooser(previous),section).get(key):
            text=edit(text,section,{key:values(previous,section).get(key)})
    if text.encode()!=data:
        atomic(KV,text.encode(),stat.S_IMODE(KV.stat().st_mode))


def restore(s):
    validate(s)
    errors=[]
    def attempt(fn,*args):
        try:
            fn(*args)
        except Exception as e:
            errors.append(str(e))
    def reset(key,prior):
        now=local_value(key)
        if now==KEYS[key]:
            set_key(key,prior)
        elif now!=prior:
            print("Сохранена более поздняя правка",key[-1])
    if s["plasma"] and desktop()==STYLE:
        attempt(select_style,"indigo-lens")
    for item,old in reversed(s["keys"]):
        attempt(reset,tuple(item),old)
    attempt(restore_kv,s)
    try:
        if not FROST and "glass" in loaded():
            reload_glass()
    except Exception:
        print("Параметры на диске восстановлены. KWin перечитает их при следующем входе.")
    if errors:
        raise Issue("Копия сохранена. "+errors[0]+"\nПовторить восстановление\n"+RUN+" undo")
    dirs=set()
    for rel,checksum in s["files"].items():
        path=Path(rel)
        if not path.exists():
            continue
        if not path.is_symlink() and digest(read(path))==checksum:
            path.unlink()
        else:
            print("Оставил изменённый вручную файл",path)
        for root in (STYLES/STYLE,CFG/"Kvantum"/NAME):
            if path.is_relative_to(root):
                dirs.update(q for q in path.parents if q.is_relative_to(root))
    for folder in sorted(dirs,key=lambda q:-len(q.parts)):
        with contextlib.suppress(OSError):
            folder.rmdir()
    SAVE.unlink(missing_ok=True)
    print("Вернул прежние параметры. Для проверки открой новые окна.")


def report():
    fx=loaded()
    print("Glass ·", "загружен" if "glass" in fx else "выключен",
          "· преломление",get("kwinrc",GROUP,"RefractionStrength","0")+"/20")
    print("Стиль KDE ·",get("kdeglobals","KDE","widgetStyle","Breeze"),
          "· Kvantum ·",values((read(KV) or b"").decode(),"General").get("theme","—"))
    print("Plasma ·",desktop(),"· Konsole ·",get("konsolerc","Desktop Entry","DefaultProfile","—"))
    for name in ("Windows","Menus","Tooltips","OSD"):
        excluded=get("kwinrc",GROUP,"RefractionExclude"+name,"false")
        print(name,"·","исключено" if excluded.lower() in ("true","1") else "преломление разрешено")
    if SAVE.exists():
        s=validate(json.loads(SAVE.read_text()))
        diff=[key[-1] for key,val in KEYS.items() if get(*key)!=val]
        diff+=[Path(f).name for f,h in s["files"].items() if digest(read(Path(f)) or b"")!=h]
        if diff:
            print("Отличаются от установленных ·",", ".join(diff))
    if os.getenv("QT_STYLE_OVERRIDE","").lower() not in ("","kvantum","kvantum-dark"):
        print("QT_STYLE_OVERRIDE меняет стиль при обычном запуске программ.")


def demo():
    # Existing app instances can retain the old opaque Qt surfaces. Launch two
    # independent processes. Do not terminate, replace or manipulate old windows.
    if not SAVE.exists() or not (DATA/"konsole"/PROFILE).is_file():
        raise Issue("Сначала запусти установку без аргументов.")
    procs=[]
    for args in (["dolphin","-style","kvantum","--new-window",str(HOME)],
                 ["konsole","-style","kvantum","--separate","--profile",NAME]):
        try:
            p=sp.Popen(args,stdin=sp.DEVNULL,stdout=sp.DEVNULL,stderr=sp.DEVNULL,
                       start_new_session=True,cwd=HOME)
            procs.append((args[0],p))
            time.sleep(.5)
        except OSError as e:
            print(args[0],"·",e)
    # Check only the Qt style module in our two children. Do not log paths.
    for name,proc in procs:
        ok=False
        for _ in range(13):
            if proc.poll() is not None:
                break
            try:
                with open(f"/proc/{proc.pid}/maps","rb") as lines:
                    ok=any(b"/libkvantum.so" in line for line in lines)
            except OSError:
                break
            if ok:
                break
            time.sleep(.15)
        print(name,"·","Kvantum загружен" if ok else "не удалось подтвердить загрузку Kvantum")
    print("Сдвинь новые окна поверх картинки. Проверь боковые края и меню правой кнопки.")


def apply():
    if SAVE.exists():
        report()
        print("Резервная копия уже есть. Для проверки используй\n"+RUN+" test\nДля отката\n"+RUN+" undo")
        return
    check_effect()
    files,plasma=generate()
    s,choice=remember(files,plasma)
    try:
        for path,blob in files.items():
            atomic(path,blob)
        atomic(KV,choice,s["mode"])
        for item,val in KEYS.items():
            set_key(item,val)
        if not FROST:reload_glass()
        if plasma:
            select_style(STYLE)
        if any(get(*item)!=val for item,val in KEYS.items()) or read(KV)!=choice:
            raise Issue("KDE не подтвердила параметры окон.")
        for path,blob in files.items():
            if read(path)!=blob:
                raise Issue("Изменилась копия "+str(path))
        check_effect()
    except (Exception,KeyboardInterrupt) as exc:
        print("Применение прервалось.",str(exc),file=sys.stderr)
        restore(s)
        raise Issue("Установка отменена.") from exc
    print("Установлен Indigo Liquid. Откат\n"+RUN+" undo",flush=True)
    # Never launch test windows during a multi-stage installation.


def main():
    parser=argparse.ArgumentParser(description="Стекло для приложений KDE и меню поверх настроенной панели GlassLens.")
    parser.add_argument("action",nargs="?",choices=("apply","undo","status","test"),default="apply")
    action=parser.parse_args().action
    if os.geteuid()==0:
        raise Issue("Открой обычную Konsole в сеансе Plasma и запусти без sudo.")
    missing=[n for n in ("kreadconfig6","kwriteconfig6","busctl") if not shutil.which(n)]
    if missing:
        raise Issue("Не найдены утилиты KDE · "+", ".join(missing))
    if action=="status":
        report()
        return
    if action=="test":
        demo()
        return
    os.umask(0o077)
    STATE.mkdir(parents=True,mode=0o700,exist_ok=True)
    if SAVE.is_symlink():
        raise Issue("Путь к резервной копии оказался ссылкой.")
    with (STATE/"lock").open("a") as lock:
        fcntl.flock(lock,fcntl.LOCK_EX|fcntl.LOCK_NB)
        if action=="undo":
            if SAVE.exists():
                restore(json.loads(SAVE.read_text()))
            else:
                print("Активной копии нет. Нечего отменять.")
        else:
            apply()


if __name__=="__main__":
    try:
        main()
    except Exception as exc:
        sys.exit("Indigo Liquid — "+str(exc))
