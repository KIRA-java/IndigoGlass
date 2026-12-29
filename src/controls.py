#!/usr/bin/env python3
"""Indigo Final · local edition for KDE Plasma."""
import argparse, io, json, os, re, shlex, shutil, subprocess as sp, sys, tempfile, time, zipfile
from pathlib import Path
import kfiles as k
import settings as s
import installer as kit
import paths6

CMD="python3 "+shlex.quote(str(kit.ARCHIVE))
def console_panel(level,ready):
    print("Indigo Glass · Параметры системы")
    print("Выбрано",str(level)+"%. Введи число от 78 до 96 или команду.")
    print("  status   Проверка")
    if ready:print("  export   Экспорт\n  undo     Вернуть вид настроек")
    if not sys.stdin.isatty():return None
    raw=input("Enter — выйти   › ").strip()
    if not raw:return None
    if raw in ("status","export","undo"):
        if raw=="undo" and input("Вернуть прежний вид настроек? [да/нет] ").lower()!="да":return None
        return raw
    if not re.fullmatch(r"[0-9]{2}",raw):raise k.Stop("Нужно целое число от 78 до 96.")
    s.rule(int(raw))
    return "set-"+raw

def panel():
    st=s.check()
    level=st["level"] if st else 86
    runner=paths6.qml()
    if runner:
        with tempfile.TemporaryDirectory(prefix="indigo-controls-") as work:
            ui=Path(work)/"Panel.qml"
            txt=kit.resource("Panel.qml").decode().replace("__VALUE__",str(level)).replace("__READY__",json.dumps(bool(st)))
            ui.write_text(txt,encoding="utf-8")
            with zipfile.ZipFile(io.BytesIO(kit.resource("kits/IndigoNova.zip"))) as z:
                (ui.parent/"Indigo.png").write_bytes(z.read("assets/Indigo.png"))
            env=dict(os.environ,QT_QUICK_CONTROLS_STYLE="Basic",QT_LOGGING_RULES="qml.debug=true",QT_MESSAGE_PATTERN="%{message}")
            result=sp.run([runner,str(ui)],env=env,capture_output=True,text=True,errors="replace")
            action=re.findall(r"INDIGO_ACTION=(status|export|undo|set-[0-9]{2})\b",result.stderr+"\n"+result.stdout)
            if action:return action[-1]
            if result.returncode==0:return None
    print("Графическая панель Qt 6 недоступна. Настройка в Konsole.")
    return console_panel(level,bool(st))

def measure():
    # Keep optional KWin introspection outside the process that owns the transaction.
    try:
        r=sp.run([sys.executable,"-I",str(kit.ARCHIVE),"_probe"],text=True,timeout=12,
                 capture_output=True,errors="replace")
        if r.returncode==0:return json.loads(r.stdout)
    except (OSError,ValueError,sp.SubprocessError):pass
    return None

def report(st,inspect=False):
    if not st:
        print("Профиль настроек не установлен.")
        return
    print("Непрозрачность в правиле KWin · "+str(st["level"])+"%")
    print("Значки разделов · "+("Breeze Dark" if st["icons"] else "текущая тема"))
    print(s.glass())
    if inspect:
        answer=measure()
        if answer is None:print("KWin не подтвердил вид окна. Проверь результат глазами.")
        elif not answer:print("Окно настроек не найдено. Открой его и повтори проверку.")
        elif all(n==st["level"] for n in answer):
            print("✓ KWin подтвердил непрозрачность окна · "+str(st["level"])+"%")
        else:
            print("Фактически у окна · "+", ".join(str(n)+"%" for n in answer))
            print("Закрой и снова открой настройки. Проверь приоритет других правил в KWin.")
