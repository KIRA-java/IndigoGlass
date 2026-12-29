"""Run one consistent install plan. Only the current transaction's steps can be undone."""
from contextlib import contextmanager
import fcntl
import hashlib
import json
import os
from pathlib import Path
import shutil
import subprocess as sp
import sys
import tempfile
import zipfile

import kfiles as k
from kfiles import Stop
import paths6
import settings as s
import platforms

ARCHIVE = Path(sys.argv[0]).resolve()
JOURNAL = k.STATE/'portable-v2.json'
DEFAULT = dict(profile='portable',widgets=False,wallpaper=False,opacity=86,width=95)
WIDGETS = ('motion','monitor','control','island')
OLD = ('original.json','panel-clock-v1.json','panel-lens-v1.json','apps-v1/installation.json',
       'windows-v1/settings.json','tips-v1.json','final-v1/settings.json','final-v1/pending.json',
       'final-v1/restore.json')


def resource(name):
    with zipfile.ZipFile(ARCHIVE) as ar:
        return ar.read(name)


def validate(cfg):
    if not isinstance(cfg,dict) or set(cfg)!=set(DEFAULT):
        raise Stop('Неизвестный формат профиля.')
    if cfg['profile'] not in ('portable','frost','glass'):
        raise Stop('Неизвестный профиль.')
    for key in ('widgets','wallpaper'):
        if type(cfg[key])!=bool:
            raise Stop('Некорректный переключатель '+key)
    if type(cfg['width'])!=int or not 40<=cfg['width']<=100:
        raise Stop('Длина панели от 40 до 100%.')
    if cfg['width']!=95 and cfg['profile']!='glass':
        raise Stop('Ширина применяется только в режиме glass.')
    s.rule(cfg['opacity'])
    return cfg


def defaults():
    with zipfile.ZipFile(ARCHIVE) as z:
        if 'profile.json' in z.namelist():
            return validate(json.loads(z.read('profile.json')))
    return DEFAULT.copy()


def plan(cfg, features):
    validate(cfg)
    if type(features)!=dict or set(features)!={'cursor','settings','legacy'} or any(
            type(x)!=bool for x in features.values()):
        raise Stop('Неверные флаги компонентов.')
    glass=cfg['profile']=='glass'
    themed=cfg['profile']!='portable'
    base=['apply']
    if not cfg['wallpaper']:
        base.append('--keep-wallpaper')
    if not glass:
        base.append('--keep-layout')
    jobs=[('CachyGlass',base)]
    if glass:
        jobs.extend([('CachyGlass',['lens']),
                     ('GlassPanel',['apply','--width',str(cfg['width']),'--size','12'])])
    jobs.append(('GlassApps',['apply']))
    if glass:
        jobs.append(('GlassLens',['apply']))
    if themed:
        jobs.append(('GlassWindows',['apply']))
    if glass:
        jobs.append(('IndigoGlass',['curve','apply']))
    if themed:
        jobs.append(('IndigoGlass',['buttons','apply']))
    jobs.extend([('IndigoGlass',['icons','apply']),('IndigoCalm',['icons','apply'])])
    if themed:
        jobs.append(('IndigoCalm',['dolphin','apply']))
    if glass:
        jobs.append(('IndigoCalm',['panel','apply']))
    nova=['style']
    if themed:
        nova.append('menus')
    if features['cursor']:
        nova.append('cursor')
    if glass:
        nova.extend(['switcher','lock'])
    if cfg['widgets']:
        jobs.append(('IndigoGlass',['temps','apply']))
        nova.extend(WIDGETS)
    jobs.append(('IndigoNova',nova+['apply']))
    if features['settings']:
        jobs.append(('Settings',['apply']))
    return jobs


def conflicts():
    for item in OLD:
        f=k.STATE/item
        if f.exists() or f.is_symlink():
            return True
    for name in ('prism-v1','calm-v1','nova-v1'):
        f=k.STATE/name
        if f.is_symlink() or any(f.glob('*.json')) or any(f.glob('*.pending')):
            return True
    return False


@contextmanager
def lock():
    if k.STATE.is_symlink():
        raise Stop('Каталог сохранённых настроек оказался ссылкой.')
    k.STATE.mkdir(parents=True,exist_ok=True,mode=0o700)
    fd=os.open(k.STATE,os.O_RDONLY|os.O_DIRECTORY|os.O_NOFOLLOW)
    try:
        try:
            fcntl.flock(fd,fcntl.LOCK_EX|fcntl.LOCK_NB)
        except BlockingIOError:
            raise Stop('Другая установка уже запущена.')
        yield
    finally:
        os.close(fd)


def journal():
    data=k.read(JOURNAL)
    if data is None:
        return None
    d=json.loads(data)
    if d['version']!=2 or d['config']!=str(k.CONF) or d['data']!=str(k.DATA):
        raise Stop('Файл установки относится к другой версии или профилю KDE.')
    length=len(plan(d['options'],d['features']))
    if type(d['count'])!=int or not 0<=d['count']<=length or type(d['complete'])!=bool or (
            d['complete'] and d['count']!=length):
        raise Stop('Запись о прошлой установке повреждена.')
    return d


def save(d):
    k.replace(JOURNAL,k.encoded(d),k.read(JOURNAL))


def cursor_available():
    if not shutil.which('plasma-apply-cursortheme'):
        return False
    # Plasma's cursor theme model uses libXcursor's search path. Ubuntu
    # can ship a default limited to ~/.icons and system directories.
    try:
        import ctypes
        query=ctypes.CDLL('libXcursor.so.1').XcursorLibraryPath
        query.restype=ctypes.c_char_p
        search=query()
    except (ImportError, OSError, AttributeError):
        return True  # Keep the existing behaviour on other implementations.
    if search:
        target=k.DATA/'icons'
        if not any(Path(os.path.expanduser(d))==target
                   for d in os.fsdecode(search).split(os.pathsep) if d):
            print('Курсор сохранён: папка',target,'не входит в путь поиска Xcursor.')
            return False
    return True


def preflight(machine,cfg):
    missing=machine.needs(cfg['profile'],cfg['widgets'])
    if missing:
        raise Stop('Нужны '+', '.join(missing)+'. Проверь doctor.')
    if not s.owner('org.kde.plasmashell'):
        raise Stop('Не удалось подключиться к Plasma Shell.')
    if cfg['profile']=='glass' or cfg['widgets']:
        js="""(function(){
            var ps=panels(), bottom=[];
            for(var i=0;i<ps.length;i++)
                if(ps[i].screen>=0 && ps[i].location==="bottom") bottom.push(ps[i]);
            if (bottom.length!==1 || bottom[0].locked) return;
            var w=bottom[0].widgets(), clock=0, tray=0;
            for(var i=0;i<w.length;i++){
                if (w[i].type==="org.kde.plasma.digitalclock") clock++;
                if (w[i].type==="org.kde.plasma.systemtray") tray++;
            }
            print("INDIGO_PANEL="+clock+"/"+tray)
        })();"""
        reply=s.bus('call','org.kde.plasmashell','/PlasmaShell','org.kde.PlasmaShell',
                    'evaluateScript','s',js)
        if 'INDIGO_PANEL=' not in str(reply) or (cfg['profile']=='glass' and
                                                  'INDIGO_PANEL=1/1' not in str(reply)):
            raise Stop('Нужна одна незаблокированная нижняя панель. Для glass нужны также часы и трей KDE.')
    if cfg['widgets']:
        table=s.bus('call','org.kde.ksystemstats1','/org/kde/ksystemstats1',
                    'org.kde.ksystemstats1','allSensors')
        import re
        if not isinstance(table,dict) or not any(x in table for x in
                ('cpu/all/maximumTemperature','cpu/all/averageTemperature')) or not any(
                re.fullmatch('gpu/gpu[0-9]+/temperature',key) for key in table):
            raise Stop('В KDE не нашлись температуры CPU и GPU. Повтори без --widgets.')
    flags=dict(legacy=machine.legacy, cursor=cursor_available(),
               settings=bool(shutil.which('systemsettings')))
    for name in {name for name,_ in plan(cfg,flags)}-{'Settings'}:
        kit(name)
    return flags


def kit(name):
    body=resource('kits/'+name+'.zip')
    if hashlib.sha256(body).hexdigest()!=json.loads(resource('checksums.json'))[name]:
        raise Stop('Нарушена целостность модуля '+name)
    return body


def run(job,d,undo=False):
    name,args=job
    cfg=d['options']
    if name=='Settings':
        if undo:
            s.undo()
        else:
            s.apply(cfg['opacity'],legacy_format=d['features']['legacy'])
        return
    if undo:
        if name=='CachyGlass' and args==['lens']:
            return  # The first step also restores the original active KWin effects.
        if name=='GlassPanel' and not (k.STATE/'panel-clock-v1.json').exists():
            return
        if name in ('IndigoNova','IndigoGlass','IndigoCalm'):
            args=args[:-1]+['undo']
        else:
            args=['undo']
    with tempfile.TemporaryDirectory(prefix='indigo-kit-') as tmp:
        path=Path(tmp)/'component.zip'
        path.write_bytes(kit(name))
        result=sp.run([sys.executable,'-I',str(path),*args],text=True,errors='replace',
                      env=dict(os.environ,INDIGO_PROFILE=cfg['profile']),
                      stdin=sp.DEVNULL,capture_output=True)
        for line in result.stdout.splitlines():
            if line.strip().startswith(('? ','! ','Выйди из сеанса','Оставил изменённый')):
                print(line.replace(str(path),name))
        if result.returncode:
            msg=(result.stderr or result.stdout or str(result.returncode)).strip()[-800:]
            raise Stop(name+' · '+msg.replace(str(path),name))


def rollback(d):
    jobs=plan(d['options'],d['features'])
    d['complete']=False
    save(d)
    while d['count']:
        job=jobs[d['count']-1]
        print('↶',job[0],flush=True)
        run(job,d,undo=True)
        d['count']-=1
        save(d)
    save(None)


def update(machine,cfg):
    validate(cfg)
    with lock():
        current=journal()
        if current:
            if current['complete'] and current['options']==cfg:
                print('Этот профиль уже применён. Для проверки запусти status.')
                return
            raise Stop('Есть предыдущая установка v2. Сначала выполни undo.')
        if conflicts():
            raise Stop('Обнаружена прежняя версия Indigo. Сохранил её. Для проверки v2 используй чистый профиль KDE.')
        features=preflight(machine,cfg)
        jobs=plan(cfg,features)
        d=dict(version=2,config=str(k.CONF),data=str(k.DATA),options=cfg,
               features=features,count=0,complete=False)
        save(d)
        try:
            for index,job in enumerate(jobs,1):
                print(f'{index:02}/{len(jobs)} · {job[0]}', ' '.join(job[1][:-1]) if
                      job[0].startswith('Indigo') else '', flush=True)
                d['count']=index
                save(d)  # includes the possibly interrupted step, whose undo is idempotent
                run(job,d)
            d['complete']=True
            save(d)
        except BaseException as exc:
            print('Установка прервана. Возвращаю изменения этой установки.',flush=True)
            try:
                rollback(d)
            except Exception as err:
                raise Stop(f'{exc}\nОткат не завершён ({err}). Повтори undo в сеансе KDE.') from exc
            raise
        print('Indigo Glass · '+cfg['profile']+' установлен. Переоткрой приложения.')


def undo():
    with lock():
        d=journal()
        if not d:
            print('Нет установки v2 для отката.')
            return
        rollback(d)
        print('Предыдущие настройки возвращены. Переоткрой приложения.')
