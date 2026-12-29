#!/usr/bin/env python3
"""Indigo Glass, Plasma 6.8. Run the zip directly in Konsole."""
import argparse
import fcntl
import os
import shutil
import sys
import signal
import subprocess as sp
from infra import Issue, CMD, STATE
from curve import Curve
from buttons import Buttons
from icons import Icons
from temps import Temps


def interrupt(*args):
    raise KeyboardInterrupt


def main():
    parts={p.name:p for p in (Curve(),Buttons(),Icons(),Temps())}
    parser=argparse.ArgumentParser(prog=CMD,description="Indigo Glass · KDE Plasma 6.8")
    parser.add_argument("command",nargs="*",metavar="действие",
                        help="[curve | buttons | icons | temps] [apply | status | undo] либо compare")
    opt=parser.parse_args().command
    if opt==["compare"]:
        opt=["curve","compare"]
    which=opt.pop(0) if opt and opt[0] in parts else None
    action=opt[0] if opt else "apply"
    if len(opt)>1 or (action not in ("apply","undo","status") and not (which=="curve" and action=="compare")):
        parser.error("Нужен режим apply, status, undo или compare.")
    if os.geteuid()==0:
        raise Issue("Запусти из Konsole от своего имени, без sudo.")
    missing=[t for t in (("busctl",) if which in ("temps","buttons") else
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
            print("Indigo Glass · сохраняю настройки каждого модуля отдельно.",flush=True)
        for obj in selected:
            try:
                getattr(obj,"install" if action=="apply" else action)()
            except (Issue,ValueError,OSError,KeyError,TypeError,sp.SubprocessError) as err:
                result=1
                print("! "+obj.name+" · "+str(err),file=sys.stderr,flush=True)
        if action in ("apply","undo") and (not which or which in ("icons","buttons")):
            print("Открой Dolphin и Konsole заново, когда закончишь работу в текущих окнах.")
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
        print("Indigo Glass · "+str(err),file=sys.stderr)
        sys.exit(1)
