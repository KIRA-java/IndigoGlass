#!/usr/bin/env python3
"""Indigo Calm, Plasma 6.8. Run the zip directly in Konsole."""
import argparse
import fcntl
import os
import shutil
import sys
import signal
import subprocess as sp
from base import Issue, CMD, STATE
from art import Icons
from files import Dolphin
from panel import Panel

def interrupt(*args):
    raise KeyboardInterrupt


def main():
    parts={p.name:p for p in (Icons(),Dolphin(),Panel())}
    parser=argparse.ArgumentParser(prog=CMD,description="Indigo Calm · KDE Plasma 6.8")
    parser.add_argument("command",nargs="*",metavar="действие",
                        help="[icons | dolphin | panel] [apply | status | undo]")
    opt=parser.parse_args().command
    which=opt.pop(0) if opt and opt[0] in parts else None
    action=opt[0] if opt else "apply"
    if len(opt)>1 or (action not in ("apply","undo","status") ):
        parser.error("Нужен режим apply, status, или undo.")
    if os.geteuid()==0:
        raise Issue("Запусти из Konsole от своего имени, без sudo.")
    missing=[t for t in (("busctl",) if which in ("panel",) else
                         ("busctl","kwriteconfig6","kreadconfig6")) if not shutil.which(t)]
    if missing:
        raise Issue("В сеансе KDE нужны "+", ".join(missing))
    if not os.environ.get("DBUS_SESSION_BUS_ADDRESS") and action!="status":
        raise Issue("Запусти из Konsole в графическом сеансе KDE.")
    if action!="apply" and not STATE.exists():
        print("Для этой версии нет активной установки.")
        return 0
    os.umask(0o077)
    STATE.mkdir(mode=0o700,parents=True,exist_ok=True)
    lock=os.open(STATE,os.O_DIRECTORY|os.O_RDONLY|os.O_NOFOLLOW)
    try:
        try:
            fcntl.flock(lock,fcntl.LOCK_EX|fcntl.LOCK_NB)
        except BlockingIOError:
            raise Issue("Установщик уже запущен.")
        result=0
        selected=[parts[which]] if which else list(parts.values())
        if action=="undo":
            selected.reverse()
        if action=="apply":
            print("Indigo Calm · сохраняю настройки каждого модуля отдельно.",flush=True)
        for obj in selected:
            try:
                getattr(obj,"install" if action=="apply" else action)()
            except (Issue,ValueError,OSError,KeyError,TypeError,sp.SubprocessError) as err:
                result=1
                print("! "+obj.name+" · "+str(err),file=sys.stderr,flush=True)
        if action in ("apply","undo") and (not which or which in ("icons","dolphin")):
            print("Для обновления оформления закрой все окна Dolphin и открой его заново.")
        if action=="apply":
            print("Проверить — "+CMD+" status\nОткатить эту установку — "+CMD+" undo")
        return result
    finally:
        os.close(lock)


if __name__=="__main__":
    for sig in (signal.SIGHUP,signal.SIGTERM):
        signal.signal(sig,interrupt)
    try:
        sys.exit(main())
    except KeyboardInterrupt:
        print("Прервано. Проверь состояние командой "+CMD+" status",file=sys.stderr)
        sys.exit(130)
    except (Issue,OSError,ValueError,sp.SubprocessError) as err:
        print("Indigo Calm · "+str(err),file=sys.stderr)
        sys.exit(1)
