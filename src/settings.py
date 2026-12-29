"""Indigo Final. Manage one KWin rule and a private colors overlay for System Settings."""
import os, re, json, shutil, uuid, subprocess, time
from pathlib import Path
from kfiles import (CONF,DATA,SAVE,APP,KWIN,TX,Stop,Config,read,blocks,groupnames,commit,
                    encoded,files,locked,recover,sha)

PATTERN=r"^(org[.]kde[.])?(kde)?systemsettings(5|6)?([.]desktop)?$"
TITLE="Indigo Glass · Параметры системы"
DEFAULT=86

def rule(level):
    if type(level)!=int or not 78<=level<=96:raise Stop("Непрозрачность от 78 до 96 процентов.")
    # KWin 6.8: NormalMask=1, RegExpMatch=3, Force=2. A window's title is never inspected.
    return {"Description":TITLE,"wmclass":PATTERN,"wmclassmatch":"3","types":"1",
        "opacityactive":str(level),"opacityactiverule":"2",
        "opacityinactive":str(level),"opacityinactiverule":"2"}

def palette(icons):
    # The sidebar's own Quick surface can have an opaque clear color. Keep the underlying
    # View color dark. The KCM uses a transparent clear color, so Window can use extra alpha.
    colors={
        "View":("9,20,35","14,30,49","231,242,254","158,181,209"),
        "Window":("13,26,44,220","20,37,59,228","242,248,255","178,200,225"),
        "Header":("18,36,58,231","20,42,66,235","239,248,255","185,210,231"),
        "Selection":("38,87,130","45,99,144","255,255,255","215,239,255"),
        "Button":("28,47,70","31,54,78","239,246,255","174,195,220")}
    result={}
    for name,p in colors.items():
        d=dict(zip(("BackgroundNormal","BackgroundAlternate","ForegroundNormal","ForegroundInactive"),p))
        d.update(DecorationFocus="125,215,252",DecorationHover="115,191,240")
        result["Colors:"+name]=d
    if icons:result["Icons"]={"Theme":"breeze-dark"}
    return result

def icon_support():
    paths=os.getenv("XDG_DATA_DIRS") or "/usr/local/share:/usr/share"
    return any((Path(p)/"icons/breeze-dark/index.theme").is_file() for p in (DATA,*paths.split(":")) if p and Path(p).is_absolute())

def cli(*args,timeout=8):
    r=subprocess.run(args,timeout=timeout,text=True,capture_output=True,errors="replace")
    if r.returncode:raise Stop(args[0]+" · "+(r.stderr or r.stdout or "ошибка вызова").strip()[-200:])
    return r.stdout.strip()

def bus(action,*args):
    text=cli("busctl","--user","--json=short",action,*args)
    if not text:return None
    d=json.loads(text)["data"]
    if isinstance(d,list) and len(d)==1 and (action=="call" or isinstance(d[0],list)):return d[0]
    return d

def owner(name):
    return bus("call","org.freedesktop.DBus","/org/freedesktop/DBus","org.freedesktop.DBus","NameHasOwner","s",name) is True

def refresh():
    bus("call","org.kde.KWin","/KWin","org.kde.KWin","reconfigure")

def kde():
    if os.geteuid()==0:raise Stop("Запусти от своего пользователя, без sudo.")
    if not shutil.which("busctl") or not os.environ.get("DBUS_SESSION_BUS_ADDRESS") or not owner("org.kde.KWin"):
        raise Stop("Открой Konsole в работающем сеансе KDE Plasma.")


def config(k,g,d=""):
    return cli("kreadconfig6","--file","kwinrc","--group",g,"--key",k,"--default",d)

def glass():
    try:
        active=bus("get-property","org.kde.KWin","/Effects","org.kde.kwin.Effects","loadedEffects") or []
        if "glass" not in active:return "Glass не загружен. Сработает только прозрачность самого окна."
        mode=config("BlurMatching","Effect-blurplus","false").lower() in ("1","true","yes")
        classes=config("WindowClasses","Effect-blurplus").splitlines()
        match=any(re.fullmatch(PATTERN,c.strip()) for c in classes)
        if mode!=match:return "Проверь фильтр окон Glass для systemsettings. Оставил твой фильтр без изменений."
        if config("RefractionExcludeWindows","Effect-blurplus","false").lower() in ("1","true","yes"):
            return "Glass загружен. Для окон отключено преломление."
        if "blur" in active or "translucency" in active:return "Вместе с Glass загружен другой эффект прозрачности."
        return "Glass загружен"
    except (OSError,ValueError,Stop,subprocess.SubprocessError):return "Не удалось опросить эффект Glass"

def ordered(cfg,key):
    val=cfg.get("General",key)
    if not val:return []
    ids=val.split(",")
    if len(set(ids))!=len(ids) or any(not x or x.strip()!=x or "\\" in x for x in ids):
        raise Stop("Нестандартный порядок правил KWin. Файл сохранён без изменений.")
    return ids

def change_order(cfg,uid,add,legacy_format=False):
    # 6.8 reads Order and migrates legacy 'rules'. Never rebuild the list from scratch
    # or discard other entries, even if a rule was added after the initial install.
    legacy=ordered(cfg,"rules")
    order=ordered(cfg,"Order")
    groups=[g for g in groupnames(cfg.text) if g!="General" and not g.startswith("$")]
    if legacy and any(x!=uid and x not in legacy for x in groups):
        raise Stop("В kwinrulesrc есть несогласованные старые правила. Открой «Правила для окон» и сохрани их в KDE.")
    if add:
        ids=legacy or order or [x for x in groups if x!=uid]
        count=cfg.get("General","count")
        if not (legacy or order) and count and count!="0":
            if not count.isdecimal() or int(count)!=len(ids) or set(ids)!={str(i+1) for i in range(len(ids))}:
                raise Stop("Неполная нумерация правил KWin.")
            ids=sorted(ids,key=int)
        if legacy_format and order and not legacy:
            raise Stop("Новый файл правил обнаружен на старой версии KWin.")
        if uid not in ids:ids=ids+[uid]
        cfg.set("General","rules" if legacy or legacy_format else "Order",",".join(ids))
    else:
        for key,seq in [("rules",legacy),("Order",order)]:
            if uid in seq:cfg.set("General",key,",".join(x for x in seq if x!=uid) or None)

def read_state(body):
    if body is None:return None
    state=json.loads(body)
    if state.get("version")!=1 or state.get("conf")!=str(CONF) or not re.fullmatch(r"[a-z0-9-]{36}",state.get("uid","")):
        raise Stop("Другой профиль или неверный снимок Indigo Final.")
    rule(state["level"])
    for g,d in palette(state["icons"]).items():
        if set(d)!=set(state["previous"][g]):raise Stop("Неполный снимок группы "+g)
    return state

def create_state(a,r,original,level):
    if any((r.get(g,"Description") or "")==TITLE for g in groupnames(r.text) if g!="General"):
        raise Stop("Уже есть правило Indigo без снимка. Сохранил его без изменений.")
    icons=icon_support() and a.get("Icons","Theme") in (None,"","IndigoPrismApps","IndigoCalmIcons","IndigoFjord","breeze-dark")
    pal=palette(icons)
    return {"version":1,"conf":str(CONF),"uid":str(uuid.uuid4()),"level":level,"icons":icons,
        "previous":{g:{k:a.get(g,k) for k in d} for g,d in pal.items()},
        "groups":list(g for g in pal if blocks(a.text,g)),
        "general":bool(blocks(r.text,"General")),"exists":[b is not None for b in original[:2]],
        "original_sha":[sha(b) for b in original[:2]],
        "order":r.get("General","Order"),"legacy":r.get("General","rules"),
        "initial_groups":[g for g in groupnames(r.text) if g!="General" and not g.startswith("$")]}

def original_order_if_unchanged(cfg,st):
    if st["order"] is not None or st["legacy"] is not None:return
    # Don't remove indices for new/rearranged rules created since the install.
    for key in ("rules","Order"):
        seq=ordered(cfg,key)
        if seq and (seq==st["initial_groups"] or
                    (cfg.get("General","count")==str(len(seq)) and
                     seq==[str(i+1) for i in range(len(seq))] and
                     set(seq)==set(st["initial_groups"]))):
            cfg.set("General",key,None)

def verify_rule(cfg,st):
    uid=st["uid"]
    if cfg.fields(uid)!=rule(st["level"]):
        raise Stop("Правило Indigo изменено вручную. Сохранил твои настройки. Снимок · "+str(SAVE))

def apply(level=None,*,legacy_format=False):
    if level is not None:rule(level)
    with locked():
        recover()
        orig=tuple(read(p) for p in files())
        a,r=Config(orig[0]),Config(orig[1])
        st=read_state(orig[2])
        if st is None:
            st=create_state(a,r,orig,DEFAULT if level is None else level)
            for g,d in palette(st["icons"]).items():
                for k,v in d.items():a.set(g,k,v)
        else:
            verify_rule(r,st)
            if level is not None:st["level"]=level
        uid=st["uid"]
        change_order(r,uid,True,legacy_format)
        for k,v in rule(st["level"]).items():r.set(uid,k,v)
        new=(a.result(True),r.result(True),encoded(st))
        verify_rule(Config(new[1]),st)
        commit(orig,new,refresh)
        return st,orig!=new

def restore_trailing(data,digest):
    # Newly appended groups may have required a separator. Only remove it if doing
    # so verifies the original bytes. Never adjust the end of a user-edited file.
    if data is None or sha(data)==digest:return data
    for end in (b"",b"\n",b"\r\n",b"\n\n",b"\r\n\r\n"):
        candidate=data.rstrip(b"\r\n")+end
        if sha(candidate)==digest:return candidate
    return data

def undo():
    with locked():
        recover()
        orig=tuple(read(p) for p in files())
        st=read_state(orig[2])
        if not st:return False
        a,r=Config(orig[0]),Config(orig[1])
        uid=st["uid"]
        if blocks(r.text,uid):verify_rule(r,st)
        change_order(r,uid,False)
        for k in rule(st["level"]):r.set(uid,k,None)
        r.trim(uid)
        original_order_if_unchanged(r,st)
        if not st["general"]:r.trim("General")
        kept=0
        for g,d in reversed(list(palette(st["icons"]).items())):
            for k,v in d.items():
                old=st["previous"][g][k]
                if a.get(g,k)==v:a.set(g,k,old)
                elif a.get(g,k)!=old:kept+=1
            if g not in st["groups"]:a.trim(g)
        new=tuple(restore_trailing(obj.result(st["exists"][i]),st["original_sha"][i]) for i,obj in enumerate((a,r)))+(None,)
        commit(orig,new,refresh)
        if kept:print("Сохранены вручную изменённые параметры ·",kept)
        return True

def check():
    if TX.exists():raise Stop("Прошлый запуск прерван. Повтори установку или откат.")
    st=read_state(read(SAVE))
    if st is None:return None
    a=Config(read(APP));r=Config(read(KWIN))
    verify_rule(r,st)
    if st["uid"] not in (ordered(r,"rules") or ordered(r,"Order")):raise Stop("KWin больше не перечисляет правило Indigo.")
    delta=sum(a.get(g,k)!=v for g,d in palette(st["icons"]).items() for k,v in d.items())
    if delta:print("• Число изменённых после установки цветов или значков ·",delta)
    return st
