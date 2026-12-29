#!/usr/bin/env python3
"""Indigo Nova • reversible update for Indigo Prism + Calm, KDE Plasma 6."""
import argparse,fcntl,os,signal,sys,shutil
from nbase import STATE,CONF,DATA,CMD,Issue
from styles import Style,Lock,Switcher,Cursor
from widget import Panel,NAMES
from menus import Menus
COMPONENTS=(Style,Menus,Cursor,Switcher,Lock)
CHOICES=tuple(c.name for c in COMPONENTS)+NAMES
def main():
    parser=argparse.ArgumentParser(description="Indigo Nova · KDE Plasma 6",
        epilog="Без аргументов — установить всё. Общий откат — "+CMD+" undo\n"
        "Отдельный откат, например — "+CMD+" island undo\nМодули — "+", ".join(CHOICES),formatter_class=argparse.RawTextHelpFormatter)
    parser.add_argument("actions",nargs="*",metavar="действие или модуль")
    args=parser.parse_args().actions
    modes=[a for a in args if a in ("apply","status","undo")]
    if len(modes)>1 or not set(args)<=set(CHOICES+("apply","status","undo","all")):
        parser.error("Допустимы apply, status, undo и "+", ".join(CHOICES))
    mode=(modes or ["apply"])[0]
    parts=set(args)&set(CHOICES)
    if not parts or "all" in args:parts=set(CHOICES)
    if os.geteuid()==0:raise Issue("Запусти от своего пользователя, без sudo.")
    if not all(p.is_absolute() for p in (STATE,CONF,DATA)):raise Issue("Нужны абсолютные пути XDG.")
    if not os.getenv("DBUS_SESSION_BUS_ADDRESS") or not all(shutil.which(x) for x in ("kreadconfig6","kwriteconfig6","busctl")):
        raise Issue("Открой Konsole в своём сеансе KDE Plasma 6 и повтори запуск.")
    if STATE.is_symlink():raise Issue("Путь к снимкам заменён ссылкой.")
    STATE.mkdir(mode=0o700,parents=True,exist_ok=True)
    fd=os.open(STATE/".lock",os.O_RDWR|os.O_CREAT|os.O_NOFOLLOW,0o600)
    try:fcntl.flock(fd,fcntl.LOCK_EX|fcntl.LOCK_NB)
    except BlockingIOError:raise Issue("Другая копия установщика уже работает.")
    print("Indigo Nova 1.0   /   "+dict(apply="Установка",undo="Откат",status="Проверка")[mode],flush=True)
    tasks=[(c.name,getattr(c(),"install" if mode=="apply" else mode)) for c in COMPONENTS if c.name in parts]
    if parts&set(NAMES):
        panel=Panel()
        tasks.append(("widget", panel.status if mode=="status" else lambda:panel.update(parts&set(NAMES),mode=="undo")))
    if mode=="undo":tasks.reverse()
    failures=[]
    for name,task in tasks:
        try:
            task()
        except Exception as e:
            failures.append(name)
            print("! "+name+" · "+str(e),file=sys.stderr,flush=True)
    if failures:print("Проверь модули · "+", ".join(failures),file=sys.stderr)
    if mode=="apply":
        print("Копии · "+str(STATE))
        print("Откат текущего набора — "+CMD+" "+(" ".join(sorted(parts))+" " if parts!=set(CHOICES) else "")+"undo")
    os.close(fd)
    return 1 if failures else 0
def stop(*args):
    raise KeyboardInterrupt
if __name__=="__main__":
    for sig in (signal.SIGTERM,signal.SIGHUP):signal.signal(sig,stop)
    try:sys.exit(main())
    except KeyboardInterrupt:
        print("Прервано. Для проверки — "+CMD+" status",file=sys.stderr)
        sys.exit(130)
    except (OSError,Issue) as e:
        print("Indigo Nova · "+str(e),file=sys.stderr)
        sys.exit(1)
