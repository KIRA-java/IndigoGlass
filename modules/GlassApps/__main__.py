#!/usr/bin/env python3
"""Indigo Glass for Dolphin and Konsole. User session only."""
import argparse
import base64
import contextlib
import fcntl
import hashlib
import json
import os
from pathlib import Path
import shlex
import stat
import sys
import tempfile
import zipfile

from session import (CONFIG, DATA, STATE, DEFAULTS, Issue, capture, change_key,
                     check_tools, current, panel, refresh, visibility)
from surfaces import (THEME, PROFILE, DESKTOP, KVFILE, desktop, icon_files, kv_mapping,
                      widget_style, konsole_colors, profile, values)

SOURCE = Path(sys.argv[0]).resolve()
COMMAND = "python3 " + shlex.quote(str(SOURCE))
SAVE = STATE / "installation.json"
APP = DATA / "applications" / DESKTOP
KV = CONFIG / KVFILE
from paths6 import plugin,mojave,shared
KVPLUGIN = plugin("styles/libkvantum.so")
MOJAVE = mojave()
SYSTEM_DESKTOP = shared("applications/"+DESKTOP)
SHARED = (APP, KV)


def atomic(path, content, mode=0o600):
    if path.is_symlink():
        raise Issue("Не перезаписываю ссылку " + str(path))
    path.parent.mkdir(parents=True,exist_ok=True)
    with tempfile.NamedTemporaryFile(dir=path.parent,delete=False) as out:
        file = Path(out.name)
        try:
            os.fchmod(out.fileno(),mode)
            out.write(content)
            out.flush()
            os.fsync(out.fileno())
            os.replace(file,path)
        finally:
            file.unlink(missing_ok=True)


def save(data):
    atomic(SAVE, json.dumps(data,ensure_ascii=False,indent=2).encode())


def checksum(blob):
    return hashlib.sha256(blob).hexdigest() if blob is not None else None


def read(path):
    if path.is_symlink():
        raise Issue("Путь является ссылкой " + str(path))
    return path.read_bytes() if path.exists() else None


def safe_name(path):
    if ".." in path.parts or not path.is_absolute():
        return False
    if path in SHARED or path in (DATA/"konsole"/PROFILE, DATA/"konsole"/(THEME+".colorscheme")):
        return True
    if path.parent == CONFIG/"Kvantum"/THEME:
        return path.name in (THEME+".svg", THEME+".kvconfig")
    root = DATA/"icons"/THEME
    return path == root/"index.theme" or (path.parent in
        (root/"places/scalable",root/"apps/scalable") and path.suffix==".svg")


def plan_file(path, blob):
    if not safe_name(path):
        raise Issue("Неожиданный файл " + str(path))
    old = read(path)
    if old is not None and path not in SHARED:
        raise Issue("Такой файл уже существует. Оставил без изменений " + str(path))
    mode = stat.S_IMODE(path.stat().st_mode) if old is not None else 0o600
    return {"path":str(path),"mode":mode,
            "original":None if old is None else base64.b64encode(old).decode(),
            "hash":checksum(blob)}


def old_data(item):
    return base64.b64decode(item["original"],validate=True) if item["original"] is not None else None


def profile_source(name):
    if not name or name in ("FALLBACK/", "Built-in", "Built-in.profile"):
        return ""
    if not name.endswith(".profile"):
        name += ".profile"
    dirs = [DATA] + [Path(d) for d in (os.getenv("XDG_DATA_DIRS") or
                                "/usr/local/share:/usr/share").split(":") if d]
    dirs.append(Path("/usr/share"))
    for d in dirs:
        path = d/"konsole"/name
        if path.is_file():
            return path.read_text()
    raise Issue("Не нашёл исходный профиль Konsole «"+name+"». Настройки не изменены.")


def assets(icons, original_profile):
    with zipfile.ZipFile(SOURCE) as archive:
        files = {DATA/name:blob for name, blob in icon_files(icons, archive).items()}
    files[DATA/"konsole"/(THEME+".colorscheme")] = konsole_colors().encode()
    if original_profile and Path(original_profile).name != original_profile and original_profile!="FALLBACK/":
        raise Issue("Нестандартное имя профиля Konsole.")
    files[DATA/"konsole"/PROFILE] = profile(profile_source(original_profile)).encode()
    if os.getenv("INDIGO_PROFILE")=="portable":
        return files
    if not KVPLUGIN.is_file() or not all(MOJAVE.with_suffix(s).is_file()
                                          for s in (".kvconfig",".svg")):
        raise Issue("Нужны Kvantum для Qt 6 и KvMojave.")
    cfg, svg = widget_style(MOJAVE.with_suffix(".kvconfig").read_text(),
                            MOJAVE.with_suffix(".svg").read_text())
    folder = CONFIG/"Kvantum"/THEME
    files[folder/(THEME+".kvconfig")] = cfg.encode()
    files[folder/(THEME+".svg")] = svg.encode()
    mapping = (read(KV) or b"").decode()
    files[KV] = kv_mapping(mapping).encode()
    source = read(APP)
    files[APP] = desktop(source.decode() if source is not None else SYSTEM_DESKTOP.read_text()).encode()
    return files


def check_state(s):
    if s.get("version")!=1 or any(not safe_name(Path(i["path"])) for i in s["files"]):
        raise Issue("Копия настроек имеет другой формат или относится к другому профилю.")
    return s


def restore(s):
    # Compare before writing, including on an interrupted or repeated undo.
    check_state(s)
    if s["panel"]:pid, initial = s["panel"]["id"],s["panel"]["mode"]
    changed = []
    for item in s["files"]:
        path = Path(item["path"])
        data = read(path)
        if data != old_data(item) and checksum(data) != item["hash"] and data is not None:
            changed.append(path)
    if changed:
        # Keep the newer local changes even if the user wants to undo the theme.
        for path in changed:
            saved = STATE/"changed"/(path.name+"-"+checksum(read(path))[:12])
            if not saved.exists():
                atomic(saved, read(path))
            if saved.read_bytes()!=read(path):
                raise Issue("Не удалось сохранить отдельную копию " + str(path))
            print("Локальная правка сохранена в",saved)
    errors = []
    try:
        if s["panel"] and panel(pid)["mode"] == "dodgewindows":
            visibility(pid, initial)
    except Exception as exc:
        errors.append(str(exc))
    for key in ("terminal","icons"):
        try:
            if current(key)==DEFAULTS[key][4]:
                change_key(key,s[key])
        except Exception as exc:
            errors.append(str(exc))
    if errors:
        raise Issue("Не всё удалось вернуть. Резервная копия сохранена. " + " ".join(errors))
    for item in reversed(s["files"]):
        path = Path(item["path"])
        old = old_data(item)
        data = read(path)
        if data == old:
            continue
        if path in changed and path == KV:
            # Keep unrelated Kvantum mappings added after installation.
            from surfaces import patch
            edits = {THEME:None}
            for k,v in values((old or b"").decode(),"Applications").items():
                if "dolphin" in [n.strip() for n in v.split(",")]:
                    edits[k]=v
            atomic(KV,patch(data.decode(),"Applications",edits).encode(),item["mode"])
            continue
        if path in changed and path == APP:
            from surfaces import patch
            text = data.decode()
            options = values(text,"Desktop Entry")
            args = options.get("Exec","")
            if args.startswith(("dolphin -style kvantum","/usr/bin/dolphin -style kvantum")):
                args = args.replace(" -style kvantum","",1)
                initial_text = old.decode() if old is not None else SYSTEM_DESKTOP.read_text()
                original = values(initial_text,"Desktop Entry")
                atomic(APP,patch(text,"Desktop Entry",{"Exec":args,
                       "DBusActivatable":original.get("DBusActivatable")}).encode(),item["mode"])
            continue
        if old is None:
            path.unlink(missing_ok=True)
        else:
            atomic(path,old,item["mode"])
    for folder in sorted(map(Path,s["new_dirs"]), key=lambda p:-len(p.parts)):
        if any(folder in Path(i["path"]).parents and folder not in (DATA,CONFIG)
               for i in s["files"]) and (folder.is_relative_to(DATA) or folder.is_relative_to(CONFIG)):
            with contextlib.suppress(OSError):
                folder.rmdir()
    refresh()
    SAVE.unlink(missing_ok=True)
    print("Оформление до установки возвращено. Переоткрой Dolphin и Konsole.")


def verify(s):
    for key, details in DEFAULTS.items():
        if current(key)!=details[4]:
            raise Issue("Изменилась настройка " + details[2])
    for item in s["files"]:
        path=Path(item["path"])
        if checksum(read(path))!=item["hash"]:
            raise Issue("Изменился файл " + path.name)
    if not s["panel"]:return None
    mode = panel(s["panel"]["id"])["mode"]
    print("Dolphin · Kvantum через меню KDE, значки Indigo Glass")
    print("Konsole · профиль IndigoFjord, непрозрачность фона 79%")
    print("Нижняя панель ·",mode)
    return mode


def install():
    old_icons, old_console = capture("icons"), capture("terminal")
    if old_icons["value"]==THEME or old_console["value"]==PROFILE:
        raise Issue("Профиль IndigoFjord уже выбран, а копия его настроек не найдена.")
    files = assets(old_icons["value"], old_console["value"])
    candidate=panel() if os.getenv("INDIGO_PROFILE")=="glass" else None
    directories=set()
    for path in files:
        for folder in path.parents:
            if folder in (CONFIG,DATA):
                break
            if folder.is_symlink() and folder not in (CONFIG, DATA):
                raise Issue("Не изменяю каталог по ссылке " + str(folder))
            if not folder.exists():
                directories.add(str(folder))
    info = {"version":1,"panel":candidate,"terminal":old_console,"icons":old_icons,
            "files":[plan_file(path, blob) for path,blob in files.items()],
            "new_dirs":sorted(directories)}
    save(info)
    try:
        for item in info["files"]:
            path=Path(item["path"])
            if read(path)!=old_data(item):
                raise Issue("Настройки изменились в процессе установки.")
            atomic(path,files[path],item["mode"])
        refresh()
        change_key("icons")
        change_key("terminal")
        if candidate:visibility(candidate["id"],"dodgewindows")
        if verify(info)!=("dodgewindows" if candidate else None):
            raise Issue("Режим панели не применился.")
    except (Exception, KeyboardInterrupt) as exc:
        print("Установка прервалась. Пытаюсь вернуть прежнее оформление.",file=sys.stderr)
        try:
            restore(info)
        except Exception as error:
            raise Issue(str(exc)+"\n"+str(error)+"\nДля повтора отката\n"+COMMAND+" undo") from error
        raise Issue(str(exc) or "Прервано пользователем.") from exc
    print("Готово. Сохрани работу и закрой прежние окна Dolphin и Konsole.")
    print("Открой их заново из меню KDE. Вызови панель у нижнего края.")
    print("Постоянно показывать панель\n"+COMMAND+" pin")
    print("Вернуть прежнее оформление\n"+COMMAND+" undo")


def main():
    parser = argparse.ArgumentParser(description="Indigo Glass · Dolphin, Konsole, панель KDE")
    parser.add_argument("action",nargs="?",choices=("apply","status","pin","dodge","undo"),default="apply")
    action=parser.parse_args().action
    if os.geteuid()==0:
        raise Issue("Запускай Python из обычной Konsole без sudo.")
    os.umask(0o077)
    check_tools()
    STATE.mkdir(mode=0o700,parents=True,exist_ok=True)
    with (STATE/"lock").open("a") as lock:
        fcntl.flock(lock,fcntl.LOCK_EX|fcntl.LOCK_NB)
        if not SAVE.exists():
            if action=="apply":
                return install()
            print("Эта версия оформления ещё не установлена или уже отменена.")
            return
        saved = check_state(json.loads(SAVE.read_text()))
        if action=="undo":
            return restore(saved)
        if action in ("pin","dodge"):
            visibility(saved["panel"]["id"],"none" if action=="pin" else "dodgewindows")
            print("Панель всегда видна." if action=="pin" else "Панель уступает место окнам.")
            return
        if action=="apply":
            print("Уже установлено. Проверяю настройки.")
        verify(saved)
        print("Вернуть прежний вид\n"+COMMAND+" undo")


if __name__=="__main__":
    try:
        main()
    except Exception as error:
        sys.exit("Indigo Glass — " + str(error))
