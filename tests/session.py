"""Black-box smoke tests. All executables and config files are temporary fixtures."""
import os
from pathlib import Path
import tempfile
import shutil
import json
import sys
import subprocess
import zipfile
import xml.etree.ElementTree as ET

CLI = Path(sys.argv[1]).resolve() if len(sys.argv)>1 else (
    Path(__file__).resolve().parents[1]/'dist/IndigoGlass.zip')

HELPER = r'''
import configparser,json,sys,os
from pathlib import Path
prog=Path(sys.argv[0]).name
args=sys.argv[1:]
def arg(key,default=''):
    return args[args.index(key)+1] if key in args else default
home=Path(os.environ['HOME'])
if prog in ('plasmashell','kwin_wayland'):
    print(prog+' '+os.environ['VER'])
elif prog=='qtpaths6':
    print('QT_INSTALL_PLUGINS:'+str(home/'qt6/plugins'))
    print('QT_VERSION:6.8.1')
elif prog=='busctl':
    if 'evaluateScript' in args and os.getenv('GLASS'):
        import subprocess
        sys.exit(subprocess.run([os.environ['NODE'],os.environ['FIXTURE']],input=args[-1],text=True).returncode)
    if 'NameHasOwner' in args:reply=[True]
    elif 'allSensors' in args:reply=[{'cpu/all/maximumTemperature':'cpu','gpu/gpu1/temperature':'AMD'}]
    elif 'sensorData' in args:reply=[[['cpu/all/maximumTemperature',42],['gpu/gpu1/temperature',47]]]
    elif 'reconfigureEffect' in args:reply=[]
    elif 'RegisteredStatusNotifierItems' in args:reply=[]
    elif 'supportInformation' in args:reply=['Test KWin']
    elif 'get-property' in args and os.getenv('GLASS'):reply=['glass']
    elif 'evaluateScript' in args:reply=['INDIGO={"walls":[],"panels":[]}']
    elif 'get-property' in args:reply=['blur']
    elif 'reconfigure' in args:reply=[]
    else:sys.exit(2)
    print(json.dumps({'data':reply}))
elif prog in ('kreadconfig6','kwriteconfig6','plasma-apply-desktoptheme','plasma-apply-cursortheme'):
    cfg=configparser.RawConfigParser(interpolation=None)
    cfg.optionxform=str
    target=arg('--file')
    section=']['.join(args[i+1] for i,x in enumerate(args) if x=='--group')
    key=arg('--key')
    if prog=='plasma-apply-desktoptheme':
        target,section,key='plasmarc','Theme','name'
        if os.getenv('FAIL') and args[-1]=='indigo-nova':sys.exit(12)
    if prog=='plasma-apply-cursortheme':
        target,section,key='kcminputrc','Mouse','cursorTheme'
    path=home/'.config'/target
    cfg.read(path,encoding='utf-8')
    if prog=='kreadconfig6':
        print(cfg.get(section,key,fallback=arg('--default')))
    else:
        if not cfg.has_section(section):cfg.add_section(section)
        if '--delete' in args:cfg.remove_option(section,key)
        else:cfg.set(section,key,args[-1])
        with path.open('w') as f:cfg.write(f,space_around_delimiters=False)
else:sys.exit(1)
'''


def test(profile,ver,failure=False):
    with tempfile.TemporaryDirectory() as work:
        home=Path(work)
        cmds=home/'bin'
        cfg=home/'.config'
        data=home/'.local/share'
        fixture=home/'share'
        for d in (cmds,cfg,data,fixture):
            d.mkdir(parents=True)
        for program in ('plasmashell','kwin_wayland','kreadconfig6','kwriteconfig6',
                        'qtpaths6','plasma-apply-desktoptheme','plasma-apply-cursortheme',
                        'busctl','systemsettings'):
            f=cmds/program
            f.write_text('#!'+sys.executable+' -I\n'+HELPER)
            f.chmod(0o700)
        if profile!='portable':
            plug=home/'qt6/plugins/styles/libkvantum.so'
            plug.parent.mkdir(parents=True)
            plug.touch()
            dest=fixture/'Kvantum/KvMojave/KvMojave'
            dest.parent.mkdir(parents=True)
            groups=('%General Window GeneralColors Hacks WindowTranslucent DialogTranslucent '
                    'Toolbar MenuBar Dock PanelButtonCommand PanelButtonTool ToolbarButton '
                    'ToolbarLineEdit LineEdit Tab ItemView StatusBar Focus Menu MenuItem').split()
            dest.with_suffix('.kvconfig').write_text(''.join(f'[{g}]\nenabled=true\n\n' for g in groups))
            dest.with_suffix('.svg').write_text('<svg><rect id="window-normal"/></svg>')
            dolphin=fixture/'applications/org.kde.dolphin.desktop'
            dolphin.parent.mkdir()
            dolphin.write_text('[Desktop Entry]\nExec=dolphin %U\n')
        (cfg/'kdeglobals').write_text('[Icons]\nTheme=breeze-dark\n\n[Local]\nTest=PRIVATE_VALUE\n')
        env=dict(HOME=str(home),PATH=str(cmds),XDG_DATA_DIRS=str(fixture),
                 DBUS_SESSION_BUS_ADDRESS='disabled:test',XDG_SESSION_TYPE='wayland',
                 VER=ver,LANG='C.UTF-8')
        if profile=='glass':
            aurorae=home/'qt6/plugins/org.kde.kdecoration3/org.kde.kwin.aurorae.v2.so'
            aurorae.parent.mkdir(parents=True)
            aurorae.touch()
            env.update(GLASS='1',NODE=shutil.which("node"),FIXTURE=str(Path(__file__).with_name('plasma.cjs').resolve()))
        if failure:env['FAIL']='yes'
        def run(*args,ok=True):
            result=subprocess.run([sys.executable,'-I',str(CLI),*args],env=env,
                                  text=True,capture_output=True,timeout=100)
            assert (result.returncode==0)==ok,(args,result.stdout,result.stderr)
            return result.stdout
        command=('install','--profile',profile)+ (('--widgets',) if profile=='glass' else ())
        run(*command,ok=not failure)
        journal=home/'.local/state/cachy-indigo/portable-v2.json'
        if not failure:
            assert json.loads(journal.read_text())['complete']
            assert 'indigo-nova' in (cfg/'plasmarc').read_text()
            assert 'IndigoCalmIcons' in (cfg/'kdeglobals').read_text()
            assert ('Order=' if ver.startswith('6.8') else 'rules=') in (cfg/'kwinrulesrc').read_text()
            assets=list(data.rglob('*.svg'))+list(cfg.rglob('*.svg'))
            assert len(assets)>120
            for svg in assets:ET.parse(svg)
            assert (cfg/'Kvantum/IndigoPrism/IndigoPrism.kvconfig').exists()==(profile!='portable')
            if profile=='glass':
                ui=data/'plasma/plasmoids/local.indigo.thermals/contents/ui/main.qml'
                assert 'gpu/gpu1/temperature' in ui.read_text()
                assert 'NovaControl.qml' in ui.read_text()
                assert 'RefractionStrength=14' in (cfg/'kwinrc').read_text()
            run(*command)
            run('export')
            with zipfile.ZipFile(next(home.glob('IndigoGlass-*.zip'))) as z:
                assert z.testzip() is None
                assert not any(b'PRIVATE_VALUE' in z.read(f) for f in z.namelist())
                assert json.loads(z.read('profile.json'))['profile']==profile
            run('undo')
            run('undo')
        if profile=='glass':
            final=json.loads((home/'session.json').read_text())
            assert final['height']==40 and final['lengthMode']=='fill' and final['hiding']=='none'
            assert len(final['items'])==3
        assert not journal.exists()
        assert 'Indigo' not in (cfg/'kdeglobals').read_text()
        assert 'Test=PRIVATE_VALUE' in (cfg/'kdeglobals').read_text()
        assert not (cfg/'kwinrulesrc').exists()
        assert not (data/'icons/IndigoCalmIcons').exists()
        assert not (data/'applications/org.kde.dolphin.desktop').exists()
        assert not (cfg/'Kvantum/IndigoPrism').exists()
        print('OK',profile,ver,'failure rollback' if failure else 'install, export, repeat, undo',flush=True)


if __name__=='__main__':
    if '--glass-only' in sys.argv:
        test('glass','6.8.4')
        sys.exit()
    test('portable','6.3.5')
    test('frost','6.8.4')
    test('portable','6.7.0',True)

    test('glass','6.8.4')
