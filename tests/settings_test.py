from pathlib import Path
import tempfile, os, sys, re, json, unittest, itertools, shutil, contextlib, io
from unittest.mock import patch
tmp=tempfile.TemporaryDirectory()
root=Path(tmp.name)
for tag in ("CONFIG","STATE","DATA"):
    p=root/tag;p.mkdir()
    os.environ["XDG_"+tag+"_HOME"]=str(p)
sys.path.insert(0,str(Path(sys.argv[1]).resolve()) if len(sys.argv)>1 else str(Path(__file__).resolve().parents[1]/"src"))
import settings as s, kfiles as k
s.refresh=lambda:None
s.icon_support=lambda:True
app,wm,save=k.files()
def content():
    return [k.read(p) for p in (app,wm,save)]
class Cases(unittest.TestCase):
    def setUp(self):
        for p in (app,wm,save,k.TX):p.unlink(missing_ok=True)
    def test_roundtrip(self):
        cases=[
            (None,None),
            ("[xx]\nx=1","[foo]\nx=1"),
            ("[General]\nSome=1\n",None),
            ("[Colors:View]\nBackgroundNormal=12,23,34\n\n[General]\nAAA=3\n","[General]\nOrder=one,two\n\n[one]\nDescription=one\n\n[two]\nwmclass=steam\n"),
            ("[Icons]\nTheme=personal\n# hello\n", "[General]\nrules=2,1\ncount=2\n\n[1]\ntypes=4\n\n[2]\nwmclass=brave\n"),
            ("[Window]\r\nk=1\r\n", "[1]\nwmclass=foo\n"),
            ("[Colors:Header]\n[Colors:Button]\nB=4\n", "[General]\nOrder=abc\n\n[abc]\nopacityactive=91\nopacityactiverule=2\n"),
            ("[General]\n[Icons]\nTheme=breeze-dark\n\n[Colors:View]\n\n[Other]\nfield=1\n","[General]\nOrder=7\n\n[7]\nfield=1\n"),
        ]
        for a,b in cases:
            self.setUp()
            if a:app.write_bytes(a.encode())
            if b:wm.write_bytes(b.encode())
            before=content()
            orig,change=s.apply()
            self.assertTrue(change)
            after=content()
            self.assertFalse(s.apply()[1])
            self.assertEqual(content(),after)
            self.assertEqual(s.check()["level"],86)
            if a and 'Theme=personal' in a:self.assertIn("Theme=personal",app.read_text())
            self.assertEqual(s.apply(90)[0]["uid"],orig["uid"])
            self.assertEqual(s.check()["level"],90)
            self.assertTrue(s.undo())
            self.assertFalse(s.undo())
            self.assertEqual(content(),before)
    def test_regexp(self):
        for n in ('systemsettings','org.kde.systemsettings','org.kde.systemsettings6','kdesystemsettings'):
            self.assertTrue(re.fullmatch(s.PATTERN,n))
        for n in ('firefox','systemsettings-helper','plasmashell','kcmshell6','dolphin','systemsettings.desktop-test','orgxkdexsystemsettings','konsole','kinfocenter'):
            self.assertFalse(re.fullmatch(s.PATTERN,n))
        self.assertEqual(s.rule(86)['types'],'1')
    def test_merge(self):
        wm.write_text("[General]\nOrder=z,x\n\n[x]\nwmclass=steam\n\n[z]\nwmclass=steam2\n")
        st,_=s.apply()
        self.assertEqual(k.Config(k.read(wm)).get("General","Order"),'z,x,'+st['uid'])
        wm.write_text(wm.read_text().replace('Order=z,x,','Order=new,x,z,')+'\n[new]\nfoo=42\n')
        app.write_text(app.read_text().replace('9,20,35','11,13,16')+'\n[New]\nfoo=33\n')
        s.undo()
        self.assertIn('Order=new,x,z',wm.read_text())
        self.assertIn('[new]\nfoo=42',wm.read_text())
        self.assertIn('11,13,16',app.read_text())
        self.assertIn('[New]\nfoo=33',app.read_text())
        self.assertNotIn(st['uid'],wm.read_text())
    def test_migration(self):
        wm.write_text("[General]\nrules=1\ncount=1\n\n[1]\nwmclass=steam\n")
        st,_=s.apply()
        wm.write_text(wm.read_text().replace('rules=','Order=').replace('count=1\n',''))
        s.check()
        s.undo()
        self.assertIn('Order=1\n',wm.read_text())
    def test_failure(self):
        wm.write_text('[General]\nOrder=one\n\n[one]\nwmclass=steam\n')
        before=content()
        with patch.object(s,'refresh',side_effect=RuntimeError('test')):
            with self.assertRaises(RuntimeError):s.apply()
        self.assertEqual(content(),before)
        self.assertFalse(k.TX.exists())
    def test_conflict(self):
        st,_=s.apply()
        wm.write_text(wm.read_text().replace("opacityactive=86","opacityactive=72"))
        before=content()
        for op in (s.apply,s.undo,s.check):
            with self.assertRaises(s.Stop):op()
        self.assertEqual(content(),before)
    def test_legacy_empty_and_numbered(self):
        for data in (None, b"[General]\ncount=2\n\n[2]\nwmclass=b\n[1]\nwmclass=a\n"):
            self.setUp()
            if data:wm.write_bytes(data)
            st,_=s.apply(legacy_format=True)
            cfg=k.Config(k.read(wm))
            self.assertEqual(cfg.get("General","rules"),("1,2," if data else "")+st["uid"])
            self.assertIsNone(cfg.get("General","Order"))
            self.assertEqual(s.check()["level"],86)
            s.undo()
            self.assertEqual(k.read(wm),data)
    def test_bad(self):
        for n in [0,5,50,77,97,True,"86"]:
            with self.assertRaises(s.Stop):s.apply(n)
        self.assertFalse(wm.exists())
        for data in ("[General]\nrules=1\n\n[2]\nx=1\n","[General]\nOrder=a,a\n","[General][$i]\nOrder=a\n"):
            wm.write_text(data)
            with self.assertRaises(s.Stop):s.apply()
            self.assertEqual(wm.read_text(),data)
    def test_links(self):
        victim=root/'test';victim.write_text('safe')
        app.symlink_to(victim)
        with self.assertRaises(s.Stop):s.apply()
        self.assertEqual(victim.read_text(),'safe')
    def test_crash(self):
        app.write_text('[General]\nx=1\n')
        wm.write_text('[A]\nx=1\n')
        before=content()
        real=k.replace
        def fail(p,b,expect,*args):
            if p==wm and b!=before[1]:raise OSError("test interrupted")
            return real(p,b,expect,*args)
        with patch.object(k,'replace',side_effect=fail):
            with self.assertRaises(OSError):s.apply()
        self.assertEqual(content(),before)
        self.assertFalse(k.TX.exists())
unittest.main(argv=["settings_test"],verbosity=2)
