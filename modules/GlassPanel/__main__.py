#!/usr/bin/env python3
"""Indigo Glass · Width and clock for one KDE Plasma 6 bottom panel.
Run from Konsole as the logged-in user. No installation, network or KWin changes.
    python3 GlassPanel.py              # 75%, 12 pt
    python3 GlassPanel.py --width 85   # 85% of current logical screen width
    python3 GlassPanel.py undo         # restore the original appearance
"""
import argparse
import fcntl
import json
import os
from pathlib import Path
import shlex
import subprocess
import sys
import tempfile
import time
import xml.etree.ElementTree as ET

STATE = Path(os.getenv("XDG_STATE_HOME") or Path.home()/".local/state") / "cachy-indigo"
SAVE = STATE / "panel-clock-v1.json"
CLOCK = "org.kde.plasma.digitalclock"
DEFAULTS = {
    "autoFontAndSize": True, "fontFamily": "", "fontSize": 10, "fontWeight": 400,
    "fontStyleName": "", "boldText": False, "italicText": False,
    "showDate": True, "dateFormat": "shortDate", "customDateFormat": "ddd d",
    "dateDisplayFormat": 0,
}
MISSING = "__indigo_unset_076d9__"
CMD = "python3 " + shlex.quote(str(Path(__file__).resolve()))


class Problem(Exception):
    pass


def family():
    try:
        lines = subprocess.check_output(
            ["fc-list", ":lang=ru", "-f", "%{family}\n"], timeout=5,
            text=True, errors="replace", stderr=subprocess.DEVNULL)
        installed = {f.strip().casefold(): f.strip() for line in lines.splitlines()
                     for f in line.split(",") if f.strip()}
        for name in ("Inter", "Inter Variable", "SF Pro Text", "Manrope", "Rubik",
                     "Roboto", "Noto Sans", "Ubuntu", "DejaVu Sans"):
            if name.casefold() in installed:
                return installed[name.casefold()]
    except (OSError, subprocess.SubprocessError):
        pass
    return "Sans Serif"


def as_value(key, value):
    if key == "dateDisplayFormat":
        enum = {"adaptive": 0, "besidetime": 1, "belowtime": 2}
        return enum.get(str(value).lower(), int(value) if str(value).isdigit() else value)
    if isinstance(DEFAULTS[key], bool):
        return str(value).lower() in ("true", "1", "yes", "on")
    if isinstance(DEFAULTS[key], int):
        return int(value)
    return str(value)


def clock_settings():
    # Prefer the exact schema shipped with the installed Plasma clock.
    base = os.getenv("XDG_DATA_HOME") or str(Path.home()/".local/share")
    dirs = [base] + (os.getenv("XDG_DATA_DIRS") or "/usr/local/share:/usr/share").split(":")
    candidates = [Path(d)/"plasma/plasmoids"/CLOCK/"contents/config/main.xml" for d in dirs if d]
    path = next((p for p in candidates if p.is_file()), None)
    if not path:
        return DEFAULTS.copy()
    tree = ET.parse(path)
    group = next((g for g in tree.iter() if g.tag.split("}")[-1] == "group"
                  and g.get("name") == "Appearance"), None)
    opts = {}
    if group is not None:
        for entry in group:
            key = entry.get("name")
            if key not in DEFAULTS:
                continue
            value = next((x.text for x in entry if x.tag.split("}")[-1] == "default"), None)
            opts[key] = DEFAULTS[key]
            if value is not None:
                try:
                    opts[key] = as_value(key, value.strip())
                except ValueError:
                    pass
    need = {"autoFontAndSize", "fontSize", "fontFamily", "dateDisplayFormat",
            "showDate", "dateFormat", "customDateFormat"}
    if not need.issubset(opts):
        raise Problem("Другая схема цифровых часов. Не найдены параметры " +
                      ", ".join(sorted(need - opts.keys())))
    return opts


# Only the selected panel and its existing digital clock are writable.
JS = r"""
var ps = panels(), list = [], i;
for (i=0;i<ps.length;i++) {
    if (ps[i].location === "bottom" && ps[i].screen >= 0) list.push(ps[i]);
}
if (list.length !== 1) return fail("Нужна одна видимая нижняя панель. Найдено " + list.length);
var p = list[0], widgets = p.widgets(), clocks = [];
for (i=0;i<widgets.length;i++) {
    if (widgets[i].type === "org.kde.plasma.digitalclock") clocks.push(widgets[i]);
}
if (clocks.length !== 1) return fail("На нижней панели не удалось однозначно определить цифровые часы.");
var w = clocks[0];
if (p.locked) return fail("Редактирование панели заблокировано.");
var width = 0;
try {
    var rect = screenGeometry(p.screen);
    width = Math.round(typeof rect.width === "function" ? rect.width() : rect.width);
} catch (ignore) {}
w.currentConfigGroup = ["Appearance"];
if (job.write) {
    var target = job.write, g = target.geometry;
    if (p.id !== target.pid || w.id !== target.wid || p.screen !== target.screen)
        return fail("Панель или часы сменились. Настройки не применены.");
    if (width && target.width && width !== target.width)
        return fail("Размер экрана изменился. Повтори команду.");
    p.alignment = g.alignment;
    p.offset = g.offset;
    // Plasma stores custom bounds, while length itself tracks the widgets.
    if (g.minimumLength > p.maximumLength) p.maximumLength = g.maximumLength;
    p.minimumLength = g.minimumLength;
    p.maximumLength = g.maximumLength;
    p.lengthMode = g.lengthMode;
    for (i=0;i<job.keys.length;i++) {
        var key = job.keys[i];
        w.writeConfig(key, target.clock[key]);
    }
    if (typeof w.reloadConfig === "function") w.reloadConfig();
    return send({done:true});
}
var out = {pid:p.id, wid:w.id, screen:p.screen, width:width,
    geometry:{lengthMode:p.lengthMode, alignment:p.alignment, offset:p.offset,
              minimumLength:p.minimumLength, maximumLength:p.maximumLength},
    clock:{}};
for (i=0;i<job.keys.length;i++) {
    var k = job.keys[i];
    out.clock[k] = w.readConfig(k, job.absent);
}
send(out);
"""


def plasma(keys, target=None):
    if not set(keys).issubset(DEFAULTS):
        raise Problem("Неизвестный параметр в копии настроек.")
    job = {"keys": list(keys), "absent": MISSING, "write": target}
    text = ('(function(job){function send(x){print("PANEL="+JSON.stringify(x));}'
            'function fail(msg){send({error:msg});}try{\n' + JS +
            '\n}catch(e){fail(String(e));}})(' + json.dumps(job, ensure_ascii=True) + ');')
    result = subprocess.run(
        ["busctl", "--user", "--json=short", "call", "org.kde.plasmashell",
         "/PlasmaShell", "org.kde.PlasmaShell", "evaluateScript", "s", text],
        text=True, capture_output=True, timeout=12, errors="replace")
    if result.returncode:
        raise Problem("Нет ответа от Plasma. Запусти из Konsole в своём сеансе KDE. " +
                      result.stderr.strip()[:240])
    data = json.loads(result.stdout)["data"]
    if isinstance(data, list) and data:
        data = data[0]
    for line in str(data).splitlines():
        if line.strip().startswith("PANEL="):
            obj = json.loads(line.strip()[6:])
            if "error" in obj:
                raise Problem(obj["error"])
            return obj
    raise Problem("Plasma не вернула состояние панели.")


def read(defaults):
    state = plasma(defaults)
    g = state["geometry"]
    if (g.get("lengthMode") not in ("fit", "fill", "custom") or
            g.get("alignment") not in ("left", "center", "right") or
            not all(isinstance(g.get(k), int) for k in ("minimumLength", "maximumLength", "offset")) or
            not 0 <= g["minimumLength"] <= g["maximumLength"]):
        raise Problem("Plasma не вернула размеры панели. " + json.dumps(g))
    for k, default in defaults.items():
        v = state["clock"].get(k)
        state["clock"][k] = default if v in (None, MISSING) else as_value(k, v)
    return state


def backup(state):
    with tempfile.NamedTemporaryFile(mode="w", dir=STATE, delete=False) as f:
        json.dump(state, f, ensure_ascii=False, indent=2)
        f.flush()
        os.fsync(f.fileno())
    os.replace(f.name, SAVE)


def set_and_check(target, defaults):
    plasma(defaults, target)
    for delay in (.25, .6, 1):
        time.sleep(delay)
        now = read(defaults)
        differences = [k for k in ("pid", "wid", "screen") if now[k] != target[k]]
        for section in ("geometry", "clock"):
            for k, v in target[section].items():
                if now[section].get(k) != v:
                    differences.append(k + "=" + str(now[section].get(k)))
        if not differences:
            return
    raise Problem("Plasma не подтвердила параметры " + ", ".join(differences))


def run(args):
    undo = args.action == "undo"
    original = json.loads(SAVE.read_text(encoding="utf-8")) if SAVE.exists() else None
    if undo and original is None:
        raise Problem("Нет сохранённых настроек этой правки.")
    defaults = clock_settings()
    if original and set(defaults) != set(original["clock"]):
        raise Problem("Схема часов изменилась после сохранения копии.")
    before = read(defaults)
    if original and any(original[k] != before[k] for k in ("pid", "wid")):
        raise Problem("Сохранённая копия относится к другой панели или часам.")
    if undo:
        target = dict(before, geometry=original["geometry"], clock=original["clock"])
    else:
        width = before.get("width")
        if not isinstance(width, int) or width < 640:
            raise Problem("Plasma не сообщила ширину экрана.")
        size = 2 * round(width * args.width / 200)
        font = family()
        clock = dict(autoFontAndSize=False, fontFamily=font, fontSize=args.size, fontWeight=400,
                     fontStyleName="Regular", boldText=False, italicText=False, showDate=True,
                     dateFormat="custom", customDateFormat="d MMMM", dateDisplayFormat=1)
        target = dict(before, geometry=dict(lengthMode="custom", alignment="center",
                      offset=0, minimumLength=size, maximumLength=size),
                      clock={k: clock[k] for k in defaults})
        if not original:
            backup(before)
    try:
        set_and_check(target, defaults)
    except (Exception, KeyboardInterrupt) as ex:
        print("Настройка прервалась.", str(ex), file=sys.stderr)
        try:
            set_and_check(before, defaults)
        except Exception as rollback:
            raise Problem("Не удалось подтвердить восстановление. " + str(rollback) +
                          "\nКопия сохранена. Команда возврата\n" + CMD + " undo") from rollback
        raise Problem("Восстановлен вид панели до этого запуска.") from ex
    if undo:
        SAVE.unlink()
        print("Восстановлены прежние размеры панели и оформление часов.")
    else:
        print(f"Панель по центру, {size} из {width} пикселей ({args.width}%).")
        print(f"Время и дата в одну строку, {font} Regular, {args.size} пт.")
        print("Вернуть прежний вид\n" + CMD + " undo")


def main():
    parser = argparse.ArgumentParser(description="Ширина нижней панели и шрифт часов KDE Plasma 6")
    parser.add_argument("action", nargs="?", choices=("apply", "undo"), default="apply")
    parser.add_argument("--width", type=int, default=75, help="Длина в процентах от 40 до 100")
    parser.add_argument("--size", type=int, default=12, help="Размер шрифта от 9 до 16 пт")
    args = parser.parse_args()
    if not (40 <= args.width <= 100 and 9 <= args.size <= 16):
        parser.error("Допустимая ширина 40–100 процентов, шрифт 9–16 пт.")
    if os.geteuid() == 0:
        raise Problem("Запускай из обычной Konsole без sudo.")
    STATE.mkdir(mode=0o700, parents=True, exist_ok=True)
    with (STATE/"panel-clock.lock").open("a") as lock:
        fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
        run(args)


if __name__ == "__main__":
    try:
        main()
    except (Problem, OSError, subprocess.SubprocessError, ValueError, ET.ParseError,
            TypeError, KeyError) as err:
        sys.exit("Indigo Glass — " + str(err))
