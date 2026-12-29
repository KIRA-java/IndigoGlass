#!/usr/bin/env python3
"""Indigo Glass v2 — entry point for the release archive."""
import argparse
import datetime
import json
import os
from pathlib import Path
import subprocess
import sys
import zipfile

import controls
import installer as app
import kfiles as k
import platforms
import settings


def export():
    d=app.journal()
    if not d or not d['complete']:
        raise k.Stop('Сначала установи профиль v2.')
    cfg=d['options'].copy()
    st=settings.check()
    if st:
        cfg['opacity']=st['level']
    dest=Path.home()/datetime.datetime.now().strftime('IndigoGlass-%Y%m%d-%H%M%S.zip')
    with dest.open('xb') as out:
        try:
            with zipfile.ZipFile(app.ARCHIVE) as src,zipfile.ZipFile(out,'w',compression=zipfile.ZIP_DEFLATED) as z:
                for name in src.namelist():
                    if name!='profile.json':
                        z.writestr(name,src.read(name))
                z.writestr('profile.json',k.encoded(app.validate(cfg)))
        except BaseException:
            dest.unlink(missing_ok=True)
            raise
    print('Профиль и установщик ·',dest)


def panel():
    d=app.journal()
    if not d or not d['complete'] or not d['features']['settings']:
        raise k.Stop('Панель доступна после установки v2 с приложением «Параметры системы».')
    op=controls.panel()
    if not op:
        return
    if op=='status':
        status()
    elif op=='export':
        export()
    elif op=='undo':
        settings.undo()
        print('Оформление настроек снято. Открой приложение заново.')
    elif op.startswith('set-'):
        settings.apply(int(op[4:]),legacy_format=platforms.detect().legacy)
        print('Открой «Параметры системы» заново.')


def status():
    d=app.journal()
    if not d:
        print('Найдены файлы прошлой версии Indigo.' if app.conflicts() else 'Indigo Glass v2 не установлен.')
        return
    print('Indigo Glass ·',d['options']['profile'],'·',
          'установлен' if d['complete'] else 'прервано, выполни undo')
    print('Стиль Plasma ·',settings.cli('kreadconfig6','--file','plasmarc','--group','Theme',
                                         '--key','name','--default','default'))
    if d['features']['settings']:
        controls.report(settings.check(),True)


def main(argv):
    if argv==['_probe']:
        import verify
        print(json.dumps(verify.live()))
        return
    parser=argparse.ArgumentParser(prog='Indigo Glass',
                description='Plasma 6 · doctor, install, status, panel, export, undo')
    parser.add_argument('action',choices=['doctor','install','status','panel','undo','export'],
                        nargs='?',default='doctor')
    parser.add_argument('--profile',choices=['portable','frost','glass'])
    parser.add_argument('--wallpaper',action='store_true',default=None,
                        help='использовать обои Indigo на рабочих столах с обычным изображением')
    parser.add_argument('--widgets',action='store_true',default=None,
                        help='температуры и Nova на панели Plasma 6.8 Wayland')
    parser.add_argument('--width',type=int,metavar='40..100',help='ширина панели в %% для glass')
    parser.add_argument('--opacity',type=int,metavar='78..96',help='непрозрачность Параметров системы в %%')
    parser.add_argument('--version',action='version',version='Indigo Glass 2.0.0-beta.1')
    args=vars(parser.parse_args(argv))
    action=args.pop('action')
    given={key:value for key,value in args.items() if value is not None}
    if given and action!='install':
        parser.error('Параметры профиля применяются с install.')
    os.umask(0o077)
    if action=='doctor':
        platforms.doctor(platforms.detect())
        if app.conflicts() and not app.JOURNAL.exists():
            print('Обнаружена прежняя установка Indigo. Она останется без изменений.')
        return
    settings.kde()
    if action=='install':
        cfg=app.defaults()
        cfg.update(given)
        app.update(platforms.detect(),cfg)
    elif action=='status':
        status()
    elif action=='panel':
        with app.lock():
            panel()
    elif action=='undo':
        app.undo()
    elif action=='export':
        with app.lock():
            export()


if __name__=='__main__':
    try:
        main(sys.argv[1:])
    except KeyboardInterrupt:
        print('Прервано. Проверь status.',file=sys.stderr)
        sys.exit(130)
    except (k.Stop,OSError,ValueError,TypeError,KeyError,subprocess.SubprocessError,zipfile.BadZipFile) as exc:
        print('Indigo Glass ·',str(exc),file=sys.stderr)
        sys.exit(1)
