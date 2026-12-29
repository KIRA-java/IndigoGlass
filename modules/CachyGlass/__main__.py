#!/usr/bin/env python3
"""Indigo Glass · KDE Plasma 6. Run with Python 3 as a ZIP application."""
import argparse
import contextlib
import datetime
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
import zipfile

HOME=Path.home()
DATA=Path(os.environ.get("XDG_DATA_HOME") or HOME/".local/share")
CFG=Path(os.environ.get("XDG_CONFIG_HOME") or HOME/".config")
STATE=Path(os.environ.get("XDG_STATE_HOME") or HOME/".local/state")/"cachy-indigo"
ROOT=DATA/"cachy-indigo"
STYLE="indigo-glass"
THEME=DATA/"plasma/desktoptheme"/STYLE
BG=ROOT/"Indigo.png"
SAVE=STATE/"original.json"
APP=Path(sys.argv[0]).resolve()
EFFECTS=["org.kde.KWin","/Effects","org.kde.kwin.Effects"]
KEYS=["glassEnabled","blurEnabled","translucencyEnabled"]
MISSING="__CACHY_INDIGO_UNSET__"

class Error(Exception):
    pass

def call(*args,timeout=15,interactive=False,cwd=None):
    try:
        p=sp.run([str(x) for x in args],cwd=cwd,timeout=timeout,text=True,
                 capture_output=not interactive,errors="replace")
    except (OSError,sp.TimeoutExpired) as ex:
        raise Error(f"Не удалось выполнить {args[0]} ({ex}).") from ex
    if p.returncode:
        reason=(p.stderr or p.stdout or "").strip()[-350:]
        raise Error(f"{args[0]} завершился с кодом {p.returncode}. {reason}")
    return (p.stdout or "").strip()

def require(*tools):
    missed=[t for t in tools if not shutil.which(t)]
    if missed:
        raise Error("Не найдены команды "+", ".join(missed))

def atomic(path,data):
    if path.is_symlink():
        raise Error("Пропускаю символьную ссылку "+str(path))
    path.parent.mkdir(parents=True,exist_ok=True)
    with tempfile.NamedTemporaryFile(dir=path.parent,delete=False) as f:
        f.write(data)
    os.replace(f.name,path)

def save(s):
    atomic(SAVE,json.dumps(s,ensure_ascii=False,indent=2).encode())

def load():
    if not SAVE.exists():
        raise Error("Нет сохранённого состояния. Сначала запусти оформление без аргументов.")
    return json.loads(SAVE.read_text(encoding="utf-8"))

def read_key(file,group,key,default):
    return call("kreadconfig6","--file",file,"--group",group,"--key",key,"--default",default)

def write_key(key,value):
    args=["kwriteconfig6","--file","kwinrc","--group","Plugins","--key",key]
    call(*(args+(["--delete"] if value==MISSING else [value])))

def bus(kind,*args):
    raw=call("busctl","--user","--json=short",kind,*args,timeout=12)
    if not raw:return None
    try:
        v=json.loads(raw)["data"]
    except (ValueError,TypeError,KeyError) as ex:
        raise Error("D-Bus вернул неожиданный формат.") from ex
    return v

def plasma(body):
    # Plasma Desktop Scripting. Only literal JS from this program and JSON data.
    script='(function(){function send(obj){print("INDIGO="+JSON.stringify(obj));}\n'+body+'\n})();'
    value=bus("call","org.kde.plasmashell","/PlasmaShell","org.kde.PlasmaShell","evaluateScript","s",script)
    if isinstance(value,list) and value:value=value[0]
    for line in str(value).splitlines():
        if line.strip().startswith("INDIGO="):
            return json.loads(line.strip()[7:])
    raise Error("Plasma Shell не вернула состояние рабочего стола.")

QUERY=r'''
var ps=panels(), out={panels:[],walls:[]};
for(var i=0;i<ps.length;i++){
    var p=ps[i];
    if(p.location!="bottom" || p.screen<0)continue;
    var info={id:p.id,screen:p.screen,height:p.height,alignment:p.alignment,offset:p.offset,
              lengthMode:p.lengthMode,locked:!!p.locked};
    if(typeof p.floating=="boolean")info.floating=p.floating;
    if(typeof p.opacity=="string" && ["adaptive","opaque","translucent"].indexOf(p.opacity)>=0)info.opacity=p.opacity;
    out.panels.push(info);
}
try{
    var desks=desktopsForActivity(currentActivity());
    for(var i=0;i<desks.length;i++){
        var d=desks[i];
        if(d.screen<0 || d.wallpaperPlugin!="org.kde.image")continue;
        d.currentConfigGroup=["Wallpaper","org.kde.image","General"];
        var prev=d.readConfig("Image","");
        if(prev)out.walls.push({id:d.id,screen:d.screen,image:String(prev)});
    }
}catch(err){out.skippedWall=true;}
send(out);
'''

def panel_values(info):
    panels=info["panels"]
    if len(panels)!=1:return None
    p=panels[0]
    if (p.get("locked") or p.get("lengthMode") not in ("fit","fill")
        or p.get("alignment") not in ("left","right","center") or not isinstance(p.get("height"),int)
        or not isinstance(p.get("offset"),int) or not isinstance(p.get("id"),int)):
        return None
    return p

def desk_change(s,undo):
    data={"panel":s["panel"],"walls":s["walls"],"undo":undo,"new":BG.as_uri()}
    js='var plan='+json.dumps(data,ensure_ascii=True,separators=(',',':'))+';\n'+r'''
var result={changed:false,wallpapers:0,skips:[],problems:[]};
var p0=plan.panel;
if(p0){
    var p=panelById(p0.id);
    if(p && p.location=="bottom" && !p.locked){
        try{
            var dest=plan.undo?p0:{lengthMode:"fit",alignment:"center",offset:0,height:52,floating:true,opacity:"translucent"};
            p.alignment=dest.alignment;
            p.lengthMode=dest.lengthMode;
            p.offset=dest.offset;
            p.height=dest.height;
            if(typeof p0.floating=="boolean")p.floating=dest.floating;
            if(typeof p0.opacity=="string")p.opacity=dest.opacity;
            result.changed=true;
        }catch(e){result.problems.push("параметры панели");}
    }else result.problems.push("нижняя панель не найдена или заблокирована");
}
if(plan.walls.length){
    var list=desktopsForActivity(currentActivity());
    for(var i=0;i<plan.walls.length;i++){
        var orig=plan.walls[i], d=null;
        for(var j=0;j<list.length;j++){if(list[j].id==orig.id){d=list[j];break;}}
        if(!d || d.screen<0){result.problems.push("рабочий стол "+orig.id+" сейчас недоступен");continue;}
        if(d.wallpaperPlugin!="org.kde.image"){result.skips.push(orig.id);continue;}
        try{
            d.currentConfigGroup=["Wallpaper","org.kde.image","General"];
            var now=String(d.readConfig("Image",""));
            if(plan.undo && now!=plan.new && now!=decodeURI(plan.new).replace(/^file:\/\//,"") && now!=orig.image){
                result.skips.push(orig.id); continue;
            }
            d.writeConfig("Image",plan.undo?orig.image:plan.new);
            result.wallpapers++;
        }catch(e){result.problems.push("обои "+orig.id);}
    }
}
send(result);
'''
    if data["panel"] or data["walls"]:
        reply=plasma(js)
        print("Панель:", "настройки переданы" if reply['changed'] else "без изменения",
              "· обновлено фонов:",reply["wallpapers"])
        if reply["skips"]:print("Сохранены вручную изменённые обои.")
        if reply["problems"]:
            print("Пропущено:",", ".join(reply["problems"]))
            return False
    return True

def effects(prop="loadedEffects"):
    vals=bus("get-property",*EFFECTS,prop)
    if isinstance(vals,list) and len(vals)==1 and isinstance(vals[0],list):vals=vals[0]
    if not isinstance(vals,list) or not all(isinstance(s,str) for s in vals):
        raise Error("Не удалось прочитать список эффектов KWin.")
    return set(vals)

def report():
    print("Indigo Glass · KDE Plasma")
    print("Стиль Plasma:",read_key("plasmarc","Theme","name","default"))
    try:
        active=effects()
        print("Размытие:",", ".join(sorted(x for x in active if "blur" in x.lower() or "glass" in x.lower())) or "не обнаружено")
    except Error as ex:
        print("Проверка эффектов недоступна.",ex)
    try:
        snap=plasma(QUERY)
        p=panel_values(snap)
        if p: print("Нижняя панель:",p["height"],"px ·",p["lengthMode"],"·",p["alignment"])
        else: print("Панель с нестандартной разметкой. Автоматическое изменение пропущено.")
    except Error as ex:
        print("Проверка панели недоступна.",ex)

def resources():
    with zipfile.ZipFile(APP) as archive:
        for entry in archive.namelist():
            if entry=="Indigo.png":
                yield BG,archive.read(entry)
            elif re.fullmatch(r"indigo-glass/(?:[A-Za-z0-9_-]+/)*[A-Za-z0-9_-]+(?:\.svg|\.json)?",entry):
                yield THEME/entry.split("/",1)[1],archive.read(entry)

def install_files():
    files=list(resources())
    if not any(path.name=="metadata.json" for path,_ in files):
        raise Error("В архиве отсутствуют данные стиля.")
    for path in (THEME,ROOT):
        if path.is_symlink():raise Error("Каталог занят символьной ссылкой: "+str(path))
    for path,data in files:
        if path.is_symlink() or (path.exists() and path.read_bytes()!=data):
            raise Error("Чужой или изменённый файл, оставляю его без изменений: "+str(path))
    for path,data in files:
        if not path.exists():atomic(path,data)

def backup(old,info,keep_wall):
    stamp=datetime.datetime.now().strftime("%Y%m%d-%H%M%S-%f")
    location=STATE/"backups"/stamp
    location.mkdir(parents=True)
    for f in ("plasmarc","plasmashellrc","plasma-org.kde.plasma.desktop-appletsrc","kwinrc"):
        path=CFG/f
        if path.is_file() and not path.is_symlink():
            atomic(location/f,path.read_bytes())
    # Preserve the distinction between an unset KWin option and an explicit value.
    state={"theme":old,"panel":panel_values(info),"walls":[] if keep_wall else info['walls'],
           "lens":False,"originalKeys":{},"backup":str(location)}
    atomic(location/"layout.json",json.dumps(state,ensure_ascii=False,indent=2).encode())
    save(state)
    print("Резервная копия:",location)
    return state

def theme_name():
    return read_key("plasmarc","Theme","name","default") or "default"

def set_theme(name):
    if not name or name.startswith("-") or "/" in name:
        raise Error("Неизвестный идентификатор стиля.")
    if theme_name()!=name:
        call("plasma-apply-desktoptheme",name)
    for i in range(10):
        if theme_name()==name:return
        time.sleep(.15)
    raise Error("Plasma не подтвердила выбор стиля "+name+".")

def apply(keep_wall=False,keep_layout=False):
    require("plasma-apply-desktoptheme","busctl","kreadconfig6")
    if SAVE.exists():
        print("Оформление уже установлено. Исходная копия сохранена.")
        report()
        return
    old=theme_name()
    if old==STYLE:raise Error("Стиль уже выбран вручную. Сначала верни прежний стиль Plasma.")
    try:
        snap=plasma(QUERY)
    except Error as ex:
        print("Настройки панели и фон не меняю.",ex)
        snap={"panels":[],"walls":[]}
    if keep_layout:snap["panels"]=[]
    s=backup(old,snap,keep_wall)
    try:
        install_files()
        set_theme(STYLE)
        desk_change(s,False)
    except (Exception,KeyboardInterrupt):
        print("Применение не завершилось. Возвращаю оформление.")
        undo()
        raise
    if not s["panel"]:
        print("Если нужно, в режиме редактирования панели выбери высоту 52, длину по содержимому и выравнивание по центру.")
    if not s["walls"] and not keep_wall:
        print("Текущие обои сохранены. Новые можно выбрать вручную:",BG)
    report()
    print("Вернуться к исходному виду:",command("undo"))

def command(action):
    return shlex.join(["python3",str(APP),action])

def reconfigure():
    call("busctl","--user","call","org.kde.KWin","/KWin","org.kde.KWin","reconfigure")

MANAGED={"glass","blur","translucency"}


def live_names():
    return effects() & MANAGED


def names(live):
    return ", ".join(sorted(live)) or "нет"


def switch_call(method,name):
    if name not in MANAGED or method not in ("loadEffect","unloadEffect","isEffectSupported"):
        raise Error("Неизвестный запрос эффекта.")
    output=bus("call",*EFFECTS,method,"s",name)
    if isinstance(output,list) and len(output)==1:output=output[0]
    return output


def switch_one(name,on):
    if (name in live_names())==on:return
    method="loadEffect" if on else "unloadEffect"
    result=switch_call(method,name)
    for i in range(12):
        if (name in live_names())==on:
            print("Включён" if on else "Отключён",name)
            return
        time.sleep(.15)
    note=f"{method}({name}) → {result!s}. Сейчас загружены {names(live_names())}."
    if on:
        try:note+=" Поддержка по данным KWin: "+str(switch_call("isEffectSupported",name))+"."
        except Error:pass
    raise Error(note)


def live_switch(target):
    # Avoid loading two blur providers at the same time.
    for name in ("glass","translucency","blur"):
        if name not in target:switch_one(name,False)
    for name in ("blur","translucency","glass"):
        if name in target:switch_one(name,True)
    time.sleep(.35)
    seen=live_names()
    if seen!=target:
        raise Error(f"Ожидались {names(target)}. Загружены {names(seen)}.")


def basic(s):
    if not s.get("lens"):return
    prior=s.get("originalKeys",{})
    if not all(isinstance(prior.get(k),str) for k in KEYS):raise Error("Копия ключей KWin неполная.")
    for key in KEYS:
        if read_key("kwinrc","Plugins",key,MISSING)!=prior[key]:
            write_key(key,prior[key])
    reconfigure()
    time.sleep(.32)
    if "priorLive" in s:
        target=set(s["priorLive"]) & MANAGED
        live_switch(target)
    elif "glass" in live_names() and prior["glassEnabled"] not in ("true","1"):
        switch_one("glass",False)
        if prior["blurEnabled"] not in ("false","0"):switch_one("blur",True)
    s["lens"]=False
    save(s)
    print("Возвращены настройки эффектов. Загружены",names(live_names()))


def activate(s):
    active=effects()
    other=[i for i in active if ("blur" in i.lower() or "glass" in i.lower()) and i not in MANAGED]
    if other:raise Error("Обнаружены другие эффекты размытия: "+", ".join(other))
    old=active & MANAGED
    print("До переключения:",names(old),flush=True)
    if old=={"glass"}:
        print("Glass уже активен.")
        return
    if "glass" not in effects("listOfEffects"):
        raise Error("Сеанс KWin ещё не видит Glass. Выйди из сеанса KDE, войди снова и повтори запуск.")
    if not s.get("lens"):
        s["originalKeys"]={k:read_key("kwinrc","Plugins",k,MISSING) for k in KEYS}
        s["priorLive"]=sorted(old)
        s["lens"]=True
        save(s)
    try:
        # First test the plugin in this session. Persist only after confirmation.
        live_switch({"glass"})
        for key,value in (("blurEnabled","false"),("translucencyEnabled","false"),("glassEnabled","true")):
            write_key(key,value)
        reconfigure()
        time.sleep(.5)
        live_switch({"glass"})
        time.sleep(.5)
        if live_names()!={"glass"}:raise Error("После применения настроек эффект выгрузился.")
        print("Активен Glass. Выключить только его:",command("basic"))
    except (Exception,KeyboardInterrupt) as ex:
        print("Переключение не подтверждено.",str(ex),file=sys.stderr,flush=True)
        try:
            basic(s)
        except Exception as undo_error:
            raise Error("Не удалось подтвердить откат. "+str(undo_error)+" Повтори "+command("basic")) from ex
        raise Error("Glass не включён. Сохрани последние строки вывода.") from ex


def undo():
    if not SAVE.exists():
        print("Активных изменений Indigo Glass нет.")
        return
    s=load()
    failures=[]
    try:basic(s)
    except Error as ex:failures.append(str(ex))
    try:
        if theme_name()==STYLE:set_theme(s["theme"])
    except Error as ex:failures.append(str(ex))
    try:
        if not desk_change(s,True):failures.append("Подключи нужные мониторы, открой исходную комнату Plasma и повтори откат.")
    except Error as ex:failures.append(str(ex))
    if failures:raise Error("Копия сохранена. "+' '.join(failures))
    SAVE.unlink()
    print("Предыдущий вид восстановлен. Файлы стиля, обои и резервные копии оставлены на диске.")


def main():
    parser=argparse.ArgumentParser(description="Indigo Glass · оформление Plasma 6")
    parser.add_argument("mode",nargs="?",choices=("apply","lens","basic","status","undo"),default="apply")
    parser.add_argument("--keep-wallpaper",action="store_true",help="Оставить текущие обои")
    parser.add_argument("--keep-layout",action="store_true")
    args=parser.parse_args()
    if os.getuid()==0:raise Error("Запусти от обычного пользователя в Konsole без sudo.")
    if not zipfile.is_zipfile(APP):raise Error("Запусти ZIP-файл через Python без распаковки.")
    if not all(p.is_absolute() for p in (HOME,DATA,STATE,CFG)):
        raise Error("Проверь пути XDG в пользовательском окружении.")
    if args.mode=="status":return report()
    os.umask(0o077)
    STATE.mkdir(parents=True,exist_ok=True)
    if STATE.is_symlink() or STATE.stat().st_uid!=os.getuid():
        raise Error("Неверный владелец папки состояния.")
    with (STATE/"lock").open("a") as f:
        try:fcntl.flock(f,fcntl.LOCK_EX|fcntl.LOCK_NB)
        except BlockingIOError:raise Error("Другая копия программы ещё работает.")
        if args.mode=="undo":return undo()
        if args.mode=="basic":return basic(load())
        if args.mode=="lens":return activate(load())
        apply(args.keep_wallpaper, args.keep_layout)


if __name__=="__main__":
    try:main()
    except (KeyboardInterrupt,EOFError):
        print("\nОстановлено. Для отката:",command("undo"))
        sys.exit(1)
    except (Error,ValueError,OSError,zipfile.BadZipFile) as ex:
        print("Indigo Glass —",ex,file=sys.stderr)
        sys.exit(1)
