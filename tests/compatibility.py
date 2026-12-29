from pathlib import Path
import tempfile
import sys
import os
from unittest.mock import patch
import unittest

sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'src'))
import platforms
import paths6
import installer
import kfiles


class Compatibility(unittest.TestCase):
    def test_platforms(self):
        for name,group in [('arch','arch'),('cachyos','arch'),('manjaro','arch'),
                           ('endeavouros','arch'),('fedora','fedora'),('debian','debian'),
                           ('ubuntu','debian'),('kubuntu','debian'),('opensuse-tumbleweed','suse')]:
            self.assertEqual(platforms.family({'ID':name}),group)
        self.assertEqual(platforms.family({'ID':'sample','ID_LIKE':'suse linux'}),'suse')
        self.assertEqual(platforms.family({}),'other')

    def test_arch_doctor(self):
        for distro in ('arch', 'cachyos'):
            with self.subTest(distro=distro), patch('builtins.print') as output, \
                    patch.object(paths6, 'shared') as shared:
                shared.return_value.is_file.return_value = False
                m = platforms.Machine(distro, platforms.family({'ID': distro}),
                                      (6,8), (6,8), 'wayland', False, False, False, ())
                platforms.doctor(m)
                output.assert_any_call('Подсказка для пакетов ·', 'pacman -S --needed kvantum')
                output.assert_any_call('frost / glass · pacman -S --needed dolphin')
                output.assert_any_call('glass · pacman -S --needed aurorae')

    def test_ubuntu_advice(self):
        for version in ('22.04', '24.04'):
            info={'ID':'ubuntu','VERSION_ID':version}
            self.assertIn('Plasma 5',platforms.ubuntu_advice(info,(5,27),'KDE'))
            self.assertFalse(platforms.ubuntu_advice(info,(6,6),'KDE'))
        info={'ID':'ubuntu','VERSION_ID':'26.04'}
        self.assertIn('GNOME',platforms.ubuntu_advice(info,(6,6),'ubuntu:GNOME'))
        self.assertFalse(platforms.ubuntu_advice(info,(6,6),'KDE'))
        self.assertFalse(platforms.ubuntu_advice({'ID':'debian'},(0,0),'GNOME'))

    def test_qt6_paths(self):
        with tempfile.TemporaryDirectory() as work, patch.dict(os.environ,{},clear=True):
            prefix=Path(work)/'usr'
            for lib in ('lib','lib64','lib/x86_64-linux-gnu','lib/aarch64-linux-gnu'):
                for kind in ('plugins','qml','bin'):
                    root=prefix/lib/'qt6'/kind
                    root.mkdir(parents=True)
                    self.assertIn(root,paths6.locations(kind,prefix,{}))
            os.environ['QT_PLUGIN_PATH']=str(prefix/'lib/qt5/plugins')+':../../bad'
            roots=paths6.locations('plugins',prefix,{'QT_INSTALL_PLUGINS':'/opt/kde/plugins'})
            self.assertEqual(roots[0],Path('/opt/kde/plugins'))
            self.assertFalse(any('qt5' in str(x) or not x.is_absolute() for x in roots))

    def test_preflight_guards(self):
        m=platforms.Machine('Example','debian',(6,3),(6,3),'x11',False,False,False,())
        self.assertTrue(m.legacy)
        self.assertFalse(m.needs('portable'))
        self.assertTrue(m.needs('frost'))
        self.assertTrue(m.needs('glass'))
        self.assertTrue(m.needs('portable',True))
        self.assertTrue(platforms.Machine('X','debian',(5,27),(5,27),'x11',False,False,False,()).needs('portable'))

    def test_plans(self):
        for profile in ('portable','frost','glass'):
            opt=dict(installer.DEFAULT,profile=profile)
            flags=dict(cursor=False,settings=True,legacy=True)
            jobs=installer.plan(opt,flags)
            names=[k for k,args in jobs]
            self.assertEqual(names[-1],'Settings')
            self.assertEqual('GlassLens' in names,profile=='glass')
            self.assertEqual('GlassWindows' in names,profile!='portable')
            self.assertEqual('--keep-layout' in jobs[0][1],profile!='glass')
            self.assertNotIn('cursor',jobs[-2][1])
            self.assertNotIn('island',jobs[-2][1])
            jobs=installer.plan(dict(opt,widgets=True),flags)
            self.assertIn('island',jobs[-2][1])

    def test_reject_bad_recipe(self):
        for override in ({'profile':'other'},{'opacity':101},{'widgets':'1'},{'width':65},
                         {'command':'echo injected'},{'profile':'glass','width':True}):
            with self.assertRaises(kfiles.Stop):
                installer.validate(dict(installer.DEFAULT,**override))

    def test_cursor_search(self):
        with patch('shutil.which',return_value='/usr/bin/plasma-apply-cursortheme'), \
             patch('ctypes.CDLL') as lib, patch.object(kfiles,'DATA',Path.home()/'.local/share'):
            query=lib.return_value.XcursorLibraryPath
            query.return_value=b'~/.icons:/usr/share/icons:/usr/share/pixmaps'
            self.assertFalse(installer.cursor_available())
            query.return_value=b'~/.local/share/icons:/usr/share/icons'
            self.assertTrue(installer.cursor_available())
            lib.side_effect=OSError()
            self.assertTrue(installer.cursor_available())

    def test_old_profile_protected(self):
        with tempfile.TemporaryDirectory() as d,patch.object(kfiles,'STATE',Path(d)):
            self.assertFalse(installer.conflicts())
            marker=Path(d)/'nova-v1/style.json'
            marker.parent.mkdir()
            marker.write_text('old')
            self.assertTrue(installer.conflicts())
            self.assertEqual(marker.read_text(),'old')


if __name__=='__main__':
    unittest.main(verbosity=2)
