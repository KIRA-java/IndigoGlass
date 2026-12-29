"""Small adapters for Plasma 6. Only panel visibility and two KConfig entries."""
from pathlib import Path
import json
import os
import shutil
import subprocess as sp
import time

from surfaces import values, THEME, PROFILE

HOME = Path.home()
CONFIG = Path(os.environ.get("XDG_CONFIG_HOME") or HOME/".config")
DATA = Path(os.environ.get("XDG_DATA_HOME") or HOME/".local/share")
STATE = Path(os.environ.get("XDG_STATE_HOME") or HOME/".local/state") / "cachy-indigo/apps-v1"
DEFAULTS = {
    "icons": ("kdeglobals", "Icons", "Theme", "breeze-dark", THEME),
    "terminal": ("konsolerc", "Desktop Entry", "DefaultProfile", "", PROFILE),
}
MODES = ("none","dodgewindows","autohide","windowsgobelow")


class Issue(Exception):
    pass


def command(*args, timeout=16):
    result = sp.run(list(map(str,args)), capture_output=True, timeout=timeout,
                    text=True, errors="replace")
    if result.returncode:
        raise Issue(str(args[0]) + " — " + (result.stderr or result.stdout or
                    "команда не выполнена").strip()[-320:])
    return result.stdout.strip()


def check_tools():
    missing = [c for c in ("busctl","kreadconfig6","kwriteconfig6") if not shutil.which(c)]
    if missing:
        raise Issue("В сеансе KDE нужны " + ", ".join(missing))


def current(key):
    file, section, field, default, _ = DEFAULTS[key]
    return command("kreadconfig6","--file",file,"--group",section,"--key",field,
                   "--default",default)


def capture(key):
    file, section, field, _, _ = DEFAULTS[key]
    f = CONFIG / file
    if f.is_symlink():
        raise Issue(str(f) + " является ссылкой. Сохраняю текущий профиль без изменений.")
    existing = values(f.read_text(),section) if f.is_file() else {}
    if any(k.startswith(field + "[$") for k in existing):
        raise Issue("В конфиге есть особые атрибуты " + field + ".")
    return {"value":current(key), "local":field in existing}


def change_key(key, state=None):
    file, section, field, default, enabled = DEFAULTS[key]
    value = state["value"] if state else enabled
    remove = state is not None and not state["local"]
    # Set or delete just this key. Plasma's helper refreshes existing apps.
    args = ["kwriteconfig6","--file",file,"--group",section,"--key",field,"--notify"]
    if current(key) != value or remove:
        command(*args, *(["--delete"] if remove else [value]))
    if current(key) != value:
        raise Issue("Не удалось записать " + file + " · " + field + ".")
    if key=="icons":
        from paths6 import helper
        program = helper("plasma-changeicons")
        if program:
            try:
                command(program, value or default)
            except (Issue,OSError,sp.SubprocessError):
                print("Уведомление о значках не доставлено. Открой приложения заново.")
            if remove:
                command(*args,"--delete")
    if current(key) != value:
        raise Issue("KDE не подтвердила настройку " + field + ".")


PANEL_JS = """
(function(request) {
 function report(obj){print('FJORD='+JSON.stringify(obj));}
 try {
   var list=panels(), bottom=[];
   for (var i=0;i<list.length;i++) {
     var x=list[i];
     if (x.screen>=0 && x.location==="bottom" &&
        (request.id===null || request.id===x.id)) bottom.push(x);
   }
   if (bottom.length!==1) return report({error:"Не удалось выбрать одну нижнюю панель."});
   var p=bottom[0];
   if (p.locked) return report({error:"Нижняя панель заблокирована."});
   if (request.mode!==null) p.hiding=request.mode;
   report({id:p.id, mode:p.hiding});
 } catch(e) {report({error:String(e)});}
})(%s);
"""


def panel(pid=None, mode=None):
    if mode is not None and (mode not in MODES or type(pid) is not int):
        raise Issue("Некорректный режим панели.")
    js = PANEL_JS % json.dumps({"id":pid,"mode":mode})
    msg = command("busctl","--user","--json=short","call","org.kde.plasmashell",
                  "/PlasmaShell","org.kde.PlasmaShell","evaluateScript","s",js)
    reply = json.loads(msg)["data"]
    if isinstance(reply,list) and reply:
        reply=reply[0]
    for line in str(reply).splitlines():
        if line.strip().startswith("FJORD="):
            data=json.loads(line.strip()[6:])
            if "error" in data:
                raise Issue(data["error"])
            if data.get("mode") not in MODES or type(data.get("id")) is not int:
                raise Issue("Неожиданный режим панели " + str(data.get("mode")))
            return data
    raise Issue("Нет ответа от панели. Используй обычную Konsole в сеансе KDE.")


def visibility(pid, mode):
    if panel(pid)["mode"] == mode:
        return
    panel(pid, mode)
    for delay in (.18,.45,.75):
        time.sleep(delay)
        if panel(pid)["mode"] == mode:
            return
    raise Issue("Plasma не подтвердила видимость панели " + mode + ".")


def refresh():
    if shutil.which("kbuildsycoca6"):
        try:
            command("kbuildsycoca6",timeout=30)
        except (Issue,OSError,sp.SubprocessError):
            print("Меню обновится при следующем входе в Plasma.")
