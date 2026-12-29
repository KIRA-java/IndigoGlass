"""Install new user themes with per-component rollback, leaving other keys alone."""
import contextlib
import hashlib
import json
import os
from pathlib import Path
import re
import shlex
import shutil
import subprocess as sp
import sys
import tempfile

DATA=Path(os.environ.get("XDG_DATA_HOME") or Path.home()/".local/share")
CONF=Path(os.environ.get("XDG_CONFIG_HOME") or Path.home()/".config")
STATE=Path(os.environ.get("XDG_STATE_HOME") or Path.home()/".local/state")/"cachy-indigo"/"nova-v1"
CMD="python3 "+shlex.quote(str(Path(sys.argv[0]).resolve()))
KV="Kvantum/kvantum.kvconfig"
MARK="__nova_missing_5812__"


class Issue(Exception):
    pass


def run(*a,timeout=18):
    p=sp.run(a,text=True,errors="replace",capture_output=True,timeout=timeout)
    if p.returncode:
        raise Issue(str(a[0])+" — "+(p.stderr or p.stdout or str(p.returncode)).strip()[-320:])
    return p.stdout.rstrip("\r\n")


def bus(method,*args):
    msg=run("busctl","--user","--json=short",method,*args)
    if not msg:
        return None
    data=json.loads(msg)["data"]
    if isinstance(data,list) and len(data)==1 and (method=='call' or isinstance(data[0],list)):
        return data[0]
    return data


def atomic(path,blob,mode=0o600):
    if path.is_symlink() or (path.exists() and not path.is_file()):
        raise Issue("Необычный тип файла "+str(path))
    with tempfile.NamedTemporaryFile(dir=path.parent,delete=False) as f:
        tmp=Path(f.name)
        try:
            os.fchmod(f.fileno(),mode)
            f.write(blob)
            f.flush()
            os.fsync(f.fileno())
            os.replace(tmp,path)
        finally:
            tmp.unlink(missing_ok=True)


def args(k):
    groups=[q for group in k[1].split("][") for q in ("--group",group)]
    return ["--file",k[0],*groups,"--key",k[2]]


def get(k,default=MARK):
    return run("kreadconfig6",*args(k),"--default",default)


def locate(k):
    file,section,key=k
    path=CONF/file
    if path.is_symlink() or (path.exists() and not path.is_file()):
        raise Issue("Оставил без изменений "+str(path))
    text=path.read_bytes().decode("utf-8") if path.exists() else ""
    active=False
    pos=0
    found=None
    for line in text.splitlines(keepends=True):
        t=line.strip()
        if t.startswith("["):
            active=t=="["+section+"]"
            if t.startswith("["+section+"][$"):
                raise Issue("Особый атрибут группы "+section)
        elif active and "=" in t:
            name=t.split("=",1)[0].strip()
            if name.startswith(key+"[$") or (name==key and found):
                raise Issue("Проверь повторяющийся или защищённый ключ "+key)
            if name==key:
                found=(pos,pos+len(line.rstrip("\r\n")),t.split("=",1)[1].strip())
        pos+=len(line)
    return path,text,found


def local(k):
    row=locate(k)[2]
    if not row:
        return None
    if k[0]==KV:
        return row[2]
    v=get(k)
    if v==MARK:
        raise Issue("Не удалось прочесть "+k[2])
    return v


def write(k,v):
    if local(k)==v:
        return
    if k[0]==KV:
        raise Issue("Используй редактор профилей Kvantum.")
    notify=["--notify"] if k[0] in ("kdeglobals","kscreenlockerrc","plasmaparc","kcminputrc") else []
    run("kwriteconfig6",*args(k),*notify,*(["--delete"] if v is None else ["--",v]))
    if local(k)!=v:
        raise Issue("KDE не сохранила "+k[0]+" · "+k[2])


def sha(b):
    return hashlib.sha256(b).hexdigest()


def path_for(root,rel):
    if not isinstance(rel,str) or not re.fullmatch(r"[a-zA-Z0-9_+./-]+",rel) or any(
            x in ("",".","..") for x in rel.split("/")):
        raise Issue("Неизвестный путь в теме.")
    p=root
    for part in rel.split("/"):
        if p.is_symlink():
            raise Issue("Каталог заменён ссылкой "+str(p))
        p=p/part
    return p


class Part:
    keys={}
    desc=""
    def __init__(self):
        self.save=STATE/(self.name+".json")

    def snapshot(self):
        if self.save.is_symlink():
            raise Issue("Путь к копии заменён ссылкой.")
        if not self.save.exists():
            return None
        s=json.loads(self.save.read_text())
        if (s.get("v")!=1 or s.get("root")!=str(self.root) or s.get("config")!=str(CONF)
                or s.get("keys")!=[list(k) for k in self.keys]
                or not isinstance(s.get("prev"),list) or len(s["prev"])!=len(self.keys)
                or any(x is not None and not isinstance(x,str) for x in s["prev"])
                or not isinstance(s.get("files"),dict)):
            raise Issue("Нужна исходная копия "+str(self.save))
        for rel,h in s["files"].items():
            path_for(self.root,rel)
            if not re.fullmatch("[0-9a-f]{64}",h):
                raise Issue("Повреждена запись о файле "+rel)
        return s

    def remember(self,s):
        atomic(self.save,json.dumps(s,ensure_ascii=False,indent=2).encode())

    def desired(self,s):
        return self.keys

    def prepare(self):
        return {}

    def activate(self,s):
        pass

    def deactivate(self,s):
        pass

    def label(self,s):
        return self.desc

    def verify_files(self,s):
        for rel,h in s["files"].items():
            p=path_for(self.root,rel)
            if p.is_symlink() or not p.is_file() or sha(p.read_bytes())!=h:
                raise Issue("Файл отсутствует или изменён "+str(p))

    def status(self):
        s=self.snapshot()
        if s is None:
            print(self.name+" · нет установки из этого архива")
            return
        if not s.get("done"):
            raise Issue("Предыдущий запуск прерван. Для отката выполни\n"+CMD+" "+self.name+" undo")
        self.verify_files(s)
        changed=[k[-1] for k,v in self.desired(s).items() if local(k)!=v]
        if changed:
            raise Issue("После установки изменены "+", ".join(changed)+". Оставил как есть.")
        print(self.name+" · "+self.label(s))

    def install(self):
        if self.snapshot() is not None:
            self.status()
            return
        if self.root.exists() or self.root.is_symlink():
            raise Issue("Папка уже существует, сохранил оригинал "+str(self.root))
        meta=self.prepare()
        files=self.assets(meta)
        if not files:
            raise Issue("Пустой набор файлов.")
        s={"v":1,"root":str(self.root),"config":str(CONF),"keys":[list(k) for k in self.keys],
           "prev":[local(k) for k in self.keys],"files":{rel:sha(blob) for rel,blob in files.items()},
           "meta":meta,"done":False}
        self.root.parent.mkdir(parents=True,exist_ok=True)
        tmp=Path(tempfile.mkdtemp(dir=self.root.parent,prefix=".nova-"))
        try:
            for rel,blob in files.items():
                p=path_for(tmp,rel)
                p.parent.mkdir(parents=True,exist_ok=True)
                p.write_bytes(blob)
            if self.root.exists() or self.root.is_symlink():
                raise Issue("Имя папки уже занято.")
            self.remember(s)
            tmp.rename(self.root)
        finally:
            if tmp.is_dir():
                shutil.rmtree(tmp)
        try:
            for (k,v),old in zip(self.desired(s).items(),s["prev"]):
                if local(k)!=old:
                    raise Issue("Настройки изменились при установке, повтори запуск.")
                write(k,v)
            self.activate(s)
            self.verify_files(s)
            s["done"]=True
            self.remember(s)
            print("✓ "+self.label(s))
        except BaseException:
            try:
                self.undo()
            except Exception as e:
                print("Откат не завершён. "+str(e)+"\nПовторить — "+CMD+" "+self.name+" undo",file=sys.stderr)
            raise

    def undo(self):
        s=self.snapshot()
        if s is None:
            print(self.name+" · нет изменений для отката")
            return
        # Only restore keys still set to our values.
        for (k,applied),old in zip(self.desired(s).items(),s["prev"]):
            current=local(k)
            if current==applied:
                write(k,old)
            elif current!=old:
                print("Оставил твоё изменение · "+k[2])
        self.deactivate(s)
        parents=set()
        for rel,h in s["files"].items():
            p=path_for(self.root,rel)
            if p.is_symlink() or (p.exists() and (not p.is_file() or sha(p.read_bytes())!=h)):
                print("Сохранил изменённый файл "+str(p))
            elif p.is_file():
                p.unlink()
            while p!=self.root:
                p=p.parent
                parents.add(p)
        for p in sorted(parents,key=lambda x:-len(x.parts)):
            with contextlib.suppress(OSError):
                p.rmdir()
        self.save.unlink()
        print("↶ "+self.name+" · откат завершён")

def resource(name):
    import zipfile
    if zipfile.is_zipfile(sys.argv[0]):
        with zipfile.ZipFile(sys.argv[0]) as z:
            return z.read(name)
    return (Path(__file__).parent/name).read_bytes()

def dump(obj):
    return json.dumps(obj,indent=2,ensure_ascii=False).encode()
