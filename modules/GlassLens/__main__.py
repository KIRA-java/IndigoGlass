#!/usr/bin/env python3
"""Indigo Lens for Plasma 6.8 and the installed 4v3ngR Glass effect.
Run as the Plasma session user. The original theme stays on disk.
    python3 GlassLens.py
    python3 GlassLens.py status
    python3 GlassLens.py undo
"""
import argparse
import contextlib
import fcntl
import json
import os
from pathlib import Path
import re
import shlex
import shutil
import subprocess as sp
import sys
import tempfile
import time
import xml.etree.ElementTree as ET

DATA = Path(os.getenv("XDG_DATA_HOME") or Path.home()/".local/share")
STATE = Path(os.getenv("XDG_STATE_HOME") or Path.home()/".local/state") / "cachy-indigo"
SAVE = STATE/"panel-lens-v1.json"
STYLES = DATA/"plasma/desktoptheme"
STYLE = "indigo-lens"
ROOT = STYLES/STYLE
CMD = "python3 " + shlex.quote(str(Path(__file__).resolve()))
FX = ("org.kde.KWin", "/Effects", "org.kde.kwin.Effects")
GROUP = "Effect-blurplus"
MARK = "__INDIGO_NO_VALUE_8f26__"
TYPES = ("none","dodgewindows","autohide","windowsgobelow")


class Issue(Exception):
    pass


def run(*args):
    p = sp.run(args, capture_output=True, timeout=16, text=True, errors="replace")
    if p.returncode:
        raise Issue(args[0]+" — "+(p.stderr or p.stdout or str(p.returncode)).strip()[-320:])
    return p.stdout.strip()


def bus(method, *args):
    out = run("busctl","--user","--json=short",method,*args)
    return json.loads(out)["data"] if out else None


def effects(prop="loadedEffects"):
    v = bus("get-property", *FX, prop)
    if isinstance(v,list) and len(v)==1 and isinstance(v[0],list):
        v=v[0]
    if not isinstance(v,list) or not all(isinstance(s,str) for s in v):
        raise Issue("KWin не вернул список эффектов.")
    return set(v)


def switch(effect, enable):
    if (effect in effects()) == enable:
        return
    bus("call",*FX,"loadEffect" if enable else "unloadEffect","s",effect)
    for _ in range(12):
        if (effect in effects()) == enable:
            return
        time.sleep(.14)
    raise Issue("KWin не подтвердил переключение "+effect+".")


def reload_glass():
    # The same entry point as the Glass configuration dialog.
    run("busctl","--user","call",*FX,"reconfigureEffect","s","glass")
    time.sleep(.22)
    if "glass" not in effects():
        raise Issue("KWin не подтвердил работу Glass.")


def read(group,key,default=MARK,file="kwinrc"):
    return run("kreadconfig6","--file",file,"--group",group,"--key",key,"--default",default)


def write(group,key,val):
    args = ("kwriteconfig6","--file","kwinrc","--group",group,"--key",key)
    if read(group,key) != val:
        run(*args,"--delete" if val==MARK else val)
    if read(group,key) != val:
        raise Issue("KDE не сохранила настройку "+key+".")


def theme():
    return read("Theme","name","default","plasmarc") or "default"


def select(style):
    if not style or style.startswith("-") or "/" in style:
        raise Issue("Неверное имя стиля Plasma.")
    if theme()!=style:
        run("plasma-apply-desktoptheme",style)
    for _ in range(12):
        if theme()==style:
            return
        time.sleep(.15)
    raise Issue("Не удалось выбрать стиль "+style+".")


PANEL = """
(function(dest) {
 function reply(obj){print('LENS='+JSON.stringify(obj));}
 try {
    var ps=panels(), selected=[];
    for (var i=0;i<ps.length;i++){
       var p=ps[i];
       if (p.location==='bottom' && p.screen>=0 && (!dest || p.id===dest.id)) selected.push(p);
    }
    if (selected.length!==1) return reply({error:'Не удалось определить одну нижнюю панель.'});
    var p=selected[0];
    if (p.locked) return reply({error:'Редактирование панели заблокировано.'});
    if (dest) {
       // In Plasma 6.8 the floating target watches floating and opacity changes.
       // Set visibility first, then refresh floating so a maximized window cannot dock it.
       p.hiding=dest.hiding;
       p.opacity=dest.opacity;
       if (dest.floating && p.floating) p.floating=false;
       p.floating=dest.floating;
    }
    reply({id:p.id, height:p.height, hiding:p.hiding, floating:p.floating, opacity:p.opacity});
 }catch(e){reply({error:String(e)});}
})(%s);
"""


def panel(dest=None):
    raw=bus("call","org.kde.plasmashell","/PlasmaShell","org.kde.PlasmaShell",
            "evaluateScript","s",PANEL%json.dumps(dest))
    if isinstance(raw,list) and raw:
        raw=raw[0]
    for line in str(raw).splitlines():
        if line.strip().startswith("LENS="):
            p=json.loads(line.strip()[5:])
            if "error" in p:
                raise Issue(p["error"])
            if (type(p.get("height")) is not int or type(p.get("id")) is not int or
                type(p.get("floating")) is not bool or p.get("hiding") not in TYPES or
                p.get("opacity") not in ("opaque","adaptive","translucent")):
                raise Issue("У этой панели недоступны параметры стиля.")
            return p
    raise Issue("Запусти из Konsole в своём сеансе Plasma.")


def set_panel(dest):
    panel(dest)
    for pause in (.44,.35,.55):
        time.sleep(pause)
        now=panel()
        if all(now[k]==dest[k] for k in ("id","hiding","floating","opacity")):
            return
    raise Issue("Plasma не подтвердила плавающую панель.")


def parameters(height):
    # Units of 4v3ngR/kwin-effects-glass 2ef07fa, src/blur.kcfg and settings.cpp.
    # Strength /20 -> refractive index minus one, edge size *10 -> pixels.
    # Refraction and blur strength are independent. Use the actual dock slider.
    return {
        "DockCornerRadius":str(height//2), "DynamicCornersExcludeDocks":"true",
        "UseDeclaredCornerRadius":"false", "DockBlurStrength":"2",
        "DockBlurFinetune":"2", "DockNoiseStrength":"0",
        "PhysicallyBasedRefraction":"true", "RefractionStrength":"14",
        "RefractionEdgeSize":"2", "RefractionNormalPow":"2",
        "RefractionBevelIntensity":"11", "RefractionRGBFringing":"2",
        "RefractionOffsetStrength":"3", "BodyRefraction":"true",
        "BodyRefractionReach":str(min(height//2+4,80)), "BodyRefractionStrength":"26",
        "RefractionExcludeDocks":"false", "RefractionExcludeWindows":"true",
        "RefractionExcludeMenus":"true", "RefractionExcludeTooltips":"true",
        "RefractionExcludeOSD":"true",
    }


from surface import surface

def write_style(where, height, prior):
    # Reuse only the known appearance assets of the original Indigo theme.
    if prior=="indigo-glass":
        for variant in ("","opaque","translucent"):
            for name in ("dialogs/background.svg","widgets/tooltip.svg","widgets/background.svg"):
                src=STYLES/prior/variant/name
                if src.is_file() and not src.is_symlink():
                    dest=where/variant/name
                    dest.parent.mkdir(parents=True,exist_ok=True)
                    dest.write_bytes(src.read_bytes())
    meta={"KPlugin":{"Id":STYLE,"Name":"Indigo Lens","Authors":[{"Name":"KIRA-java"}],
                     "Description":"Floating glass capsule for Plasma 6","Version":"1.0","License":"MIT"},
          "X-Plasma-API":"5.0"}
    (where/"metadata.json").write_text(json.dumps(meta,indent=2))
    (where/"plasmarc").write_text("[Settings]\nFallbackTheme=default\n\n[BlurBehindEffect]\nenabled=true\n"
        "\n[ContrastEffect]\nenabled=true\ncontrast=0.46\nintensity=1.28\nsaturation=1.45\n")
    art=surface(height)
    for variant in ("","translucent","solid","opaque"):
        dest=where/variant/"widgets/panel-background.svg"
        dest.parent.mkdir(parents=True,exist_ok=True)
        dest.write_bytes(art)


def snapshot(s):
    if SAVE.is_symlink():
        raise Issue("Резервная копия оказалась ссылкой.")
    with tempfile.NamedTemporaryFile(mode="w",dir=STATE,delete=False) as out:
        json.dump(s,out,ensure_ascii=False,indent=2)
        out.flush()
        os.fsync(out.fileno())
    os.replace(out.name,SAVE)


def check_filter():
    whitelist=read(GROUP,"BlurMatching","false").lower() in ("true","1")
    names=read(GROUP,"WindowClasses","").splitlines()
    plasma=any(x.strip() in ("plasmashell","org.kde.plasmashell") for x in names)
    if whitelist!=plasma:
        raise Issue("В настройках Glass фильтр окон исключает plasmashell. "
                    "Разреши plasmashell в фильтре Glass и повтори запуск.")


def report():
    p=panel()
    print("Тема Plasma —",theme())
    print("Нижняя панель ·",p["height"],"px ·",p["hiding"],"·",p["opacity"],
          "· плавающая" if p["floating"] else "· примыкает к краю")
    print("Glass загружен —","да" if "glass" in effects() else "нет")
    print("Преломление —",read(GROUP,"RefractionStrength","0")+"/20",
          "· физическая модель —",read(GROUP,"PhysicallyBasedRefraction","false"),
          "· радиус —",read(GROUP,"DockCornerRadius","0"),"px")
    print("Исключение панели из преломления —",read(GROUP,"RefractionExcludeDocks","false"))


def restore(s):
    if s.get("format")!=1:
        raise Issue("Неизвестный формат копии.")
    errors=[]
    def attempt(fn,*args):
        try:
            fn(*args)
        except Exception as exc:
            errors.append(str(exc))
    def restore_theme():
        if theme()==STYLE:
            select(s["theme"])
    attempt(restore_theme)
    attempt(set_panel,s["panel"])
    for group,entries in s["original"].items():
        if group not in (GROUP,"Plugins"):
            raise Issue("Неверное имя группы настроек.")
        for key,val in entries.items():
            attempt(write,group,key,val)
    if not s["hadGlass"]:
        attempt(switch,"glass",False)
    if s["hadBlur"]:
        attempt(switch,"blur",True)
    if s["hadGlass"]:
        attempt(switch,"glass",True)
        attempt(reload_glass)
    if errors:
        raise Issue("Часть настроек ещё не восстановлена. "+errors[0]+"\nКопия сохранена. Повтори\n"+CMD+" undo")
    # Keep any user edits to the generated style, including unrecognized files.
    if ROOT.is_dir() and not ROOT.is_symlink():
        import hashlib
        dirs=set()
        for rel,digest in s["created"].items():
            file=ROOT/rel
            if (not file.is_relative_to(ROOT) or ".." in file.parts or
                    not file.resolve().is_relative_to(ROOT.resolve()) or file.is_symlink()):
                continue
            if file.is_file() and hashlib.sha256(file.read_bytes()).hexdigest()==digest:
                file.unlink()
            for parent in file.parents:
                if parent==ROOT:
                    break
                dirs.add(parent)
        for directory in sorted(dirs,key=lambda x:-len(x.parts))+[ROOT]:
            with contextlib.suppress(OSError):
                directory.rmdir()
        if ROOT.exists():
            print("Изменённые после установки файлы оставлены в",ROOT)
    SAVE.unlink(missing_ok=True)
    print("Прежние настройки панели, темы и Glass восстановлены.")


def apply():
    import hashlib
    if ROOT.exists() or ROOT.is_symlink() or theme()==STYLE:
        raise Issue("Стиль Indigo Lens уже существует без исходной копии. Он сохранён.")
    p=panel()
    if not 30<=p["height"]<=128:
        raise Issue("Необычная высота нижней панели. Для этого стиля нужно 30–128 пикселей.")
    previous=theme()
    live=effects()
    if "glass" not in live and "glass" not in effects("listOfEffects"):
        raise Issue("Установленный ранее эффект Glass не виден в этом сеансе KWin.")
    check_filter()
    target=parameters(p["height"])
    old={key:read(GROUP,key) for key in target}
    print("До настройки · сила преломления",old["RefractionStrength"] if old["RefractionStrength"]!=MARK else "0",
          "из 20 · высота",p["height"],"px",flush=True)
    needs_switch="glass" not in live or "blur" in live
    originals={GROUP:old}
    if needs_switch:
        originals["Plugins"]={k:read("Plugins",k) for k in ("glassEnabled","blurEnabled")}
    s={"format":1,"panel":p,"theme":previous,"original":originals,
       "hadGlass":"glass" in live,"hadBlur":"blur" in live}
    # Build the whole theme first. Do not overwrite any existing style.
    STYLES.mkdir(parents=True,exist_ok=True)
    tmp=Path(tempfile.mkdtemp(prefix=".indigo-lens-",dir=STYLES))
    try:
        write_style(tmp,p["height"],previous)
        s["created"]={str(f.relative_to(tmp)):hashlib.sha256(f.read_bytes()).hexdigest()
                      for f in tmp.rglob("*") if f.is_file()}
        snapshot(s)
        tmp.rename(ROOT)
    finally:
        if tmp.exists():
            shutil.rmtree(tmp)
    try:
        for key,v in target.items():
            write(GROUP,key,v)
        if needs_switch:
            switch("blur",False)
            switch("glass",True)
            write("Plugins","blurEnabled","false")
            write("Plugins","glassEnabled","true")
        reload_glass()
        select(STYLE)
        time.sleep(.28)
        visibility="autohide" if p["hiding"]=="autohide" else "dodgewindows"
        set_panel(dict(p,opacity="translucent",floating=True,hiding=visibility))
        reload_glass()
        if theme()!=STYLE or any(read(GROUP,k)!=v for k,v in target.items()):
            raise Issue("KDE изменила часть параметров после перезагрузки эффекта.")
    except (Exception, KeyboardInterrupt) as exc:
        print("Настройка прервалась.",str(exc),file=sys.stderr)
        restore(s)
        raise Issue("Применение не завершилось.") from exc
    report()
    print("Проверь панель на фоне яркой картинки или окна. Для возврата\n"+CMD+" undo")


def main():
    parser=argparse.ArgumentParser(description="Скругление панели и преломление Glass в Plasma 6.8")
    parser.add_argument("action",nargs="?",choices=("apply","undo","status"),default="apply")
    a=parser.parse_args()
    if os.geteuid()==0:
        raise Issue("Запусти в обычной Konsole без sudo.")
    missing=[c for c in ("busctl","kreadconfig6","kwriteconfig6","plasma-apply-desktoptheme")
             if not shutil.which(c)]
    if missing:
        raise Issue("Нужны утилиты Plasma 6 — "+", ".join(missing))
    if a.action=="status":
        report()
        return
    os.umask(0o077)
    STATE.mkdir(mode=0o700,parents=True,exist_ok=True)
    with (STATE/"panel-lens.lock").open("a") as lock:
        fcntl.flock(lock,fcntl.LOCK_EX|fcntl.LOCK_NB)
        if SAVE.exists():
            if a.action=="undo":
                restore(json.loads(SAVE.read_text()))
            else:
                report()
                print("Уже есть сохранённые настройки. Чтобы вернуть их, выполни\n"+CMD+" undo")
        elif a.action=="undo":
            print("Эта настройка ещё не применялась или уже отменена.")
        else:
            apply()


if __name__=="__main__":
    try:
        main()
    except Exception as problem:
        sys.exit("Indigo Lens — "+str(problem))
