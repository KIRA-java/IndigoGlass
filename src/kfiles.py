"""Lossless edits to simple KConfig groups. The rest of the user's config is opaque."""
import os, re, fcntl, json, stat, tempfile, contextlib, hashlib
from pathlib import Path

def xdg(name, default):
    path=Path(os.environ.get("XDG_"+name+"_HOME") or Path.home()/default)
    if not path.is_absolute():raise ValueError("Нужны абсолютные пути XDG.")
    return path

CONF=xdg("CONFIG",".config")
DATA=xdg("DATA",".local/share")
STATE=xdg("STATE",".local/state")/"cachy-indigo"
ROOT=STATE/"final-v1"
SAVE=ROOT/"settings.json"
TX=ROOT/"pending.json"
APP=CONF/"systemsettingsrc"
KWIN=CONF/"kwinrulesrc"

class Stop(Exception):pass

def sha(data):
    return hashlib.sha256(data).hexdigest() if data is not None else None

def read(path):
    if path.is_symlink():raise Stop("Оставил ссылку без изменений · "+str(path))
    try: st=path.stat()
    except FileNotFoundError:return None
    if not stat.S_ISREG(st.st_mode) or st.st_size>8*1024*1024 or st.st_uid!=os.geteuid():
        raise Stop("Необычный тип, владелец или размер · "+str(path))
    return path.read_bytes()

def mode(path):
    return stat.S_IMODE(path.stat().st_mode)&0o777 if path.exists() else 0o600

def replace(path,b,expect,perm=None):
    if path.is_symlink():raise Stop("Путь заменён ссылкой · "+str(path))
    if perm is None:perm=mode(path)
    tmp=None
    try:
        if b is not None:
            with tempfile.NamedTemporaryFile(dir=path.parent,delete=False) as f:
                tmp=Path(f.name)
                f.write(b)
                os.fchmod(f.fileno(),perm)
                f.flush()
                os.fsync(f.fileno())
        if read(path)!=expect:raise Stop("Файл изменился параллельно, повтори операцию · "+str(path))
        if b is None:path.unlink(missing_ok=True)
        else:os.replace(tmp,path)
        with contextlib.suppress(OSError):
            fd=os.open(path.parent,os.O_RDONLY|os.O_DIRECTORY)
            try:os.fsync(fd)
            finally:os.close(fd)
    finally:
        if tmp:tmp.unlink(missing_ok=True)

def encoded(doc):
    return (json.dumps(doc,ensure_ascii=False,indent=2)+"\n").encode() if doc is not None else None

def files():
    return APP,KWIN,SAVE

@contextlib.contextmanager
def locked():
    if ROOT.is_symlink():raise Stop("Каталог снимков оказался ссылкой.")
    ROOT.mkdir(mode=0o700,parents=True,exist_ok=True)
    fd=os.open(ROOT,os.O_RDONLY|os.O_DIRECTORY|os.O_NOFOLLOW)
    try:
        try:fcntl.flock(fd,fcntl.LOCK_EX|fcntl.LOCK_NB)
        except BlockingIOError:raise Stop("Уже работает другая копия Indigo Final.")
        yield
    finally:os.close(fd)

def recover():
    data=read(TX)
    if data is None:return
    txn=json.loads(data)
    if txn["paths"]!=list(map(str,files())) or len(txn["changes"])!=3:raise Stop("Снимок относится к другому профилю.")
    for path,record in reversed(list(zip(files(),txn["changes"]))):
        old,h,permissions=record
        before=old.encode() if old is not None else None
        current=read(path)
        if current==before or sha(before)==h:continue
        if sha(current)!=h:raise Stop("С момента прерывания файл изменился · "+str(path)+". Снимок в "+str(TX))
        replace(path,before,current,permissions&0o777)
    replace(TX,None,data)

def commit(before,after,refresh):
    if before==after:
        refresh()
        return
    txn=encoded({"paths":list(map(str,files())),"changes":[
        [None if b is None else b.decode(),sha(a),mode(p)] for p,b,a in zip(files(),before,after)]})
    replace(TX,txn,None)
    try:
        for path,old,new in zip(files(),before,after):
            if old!=new:
                replace(path,new,old)
                if read(path)!=new:raise Stop("Не удалось проверить "+str(path))
        refresh()
        replace(TX,None,txn)
    except BaseException:
        recover()
        with contextlib.suppress(Exception):refresh()
        raise

def blocks(text,group):
    start=None
    finish=len(text)
    pos=0
    for line in text.splitlines(keepends=True):
        t=line.strip()
        if t.startswith("["):
            if t=="[$i]" or t.startswith("["+group+"][$"):raise Stop("Защищённая группа "+group)
            if start is not None and finish==len(text):finish=pos
            if t=="["+group+"]":
                if start is not None:raise Stop("Дублируется группа "+group)
                start=pos+len(line)
        pos+=len(line)
    return (start,finish) if start is not None else None

def groupnames(text):
    return re.findall(r'(?m)^[ \t]*\[([^\[\]\n]+)\][ \t]*\r?$',text)

class Config:
    def __init__(self,body):
        self.text=body.decode() if body is not None else ""
        self.eol="\r\n" if "\r\n" in self.text else "\n"
    def fields(self,g):
        rg=blocks(self.text,g)
        if not rg:return {}
        out={}
        for line in self.text[rg[0]:rg[1]].splitlines():
            if not line.strip() or line.lstrip().startswith(("#",";")):continue
            key,eq,value=line.partition("=")
            if eq:
                key=key.strip()
                if key in out:raise Stop("Повторяющийся ключ в группе "+g)
                out[key]=value.strip()
        return out
    def get(self,g,k):
        items=self.fields(g)
        if any(x.startswith(k+"[$") for x in items):raise Stop("Защищённый ключ "+g+" · "+k)
        return items.get(k)
    def set(self,g,k,v):
        if self.get(g,k)==v:return
        if v is not None and ("\n" in v or "\r" in v):raise Stop("Неподдерживаемое многострочное значение.")
        pos=blocks(self.text,g)
        nl=self.eol
        if pos is None:
            sep="" if not self.text or self.text.endswith(nl*2) else (nl if self.text.endswith(nl) else nl*2)
            self.text+=sep+"["+g+"]"+nl+k+"="+v+nl
            return
        a,b=pos
        body=self.text[a:b]
        match=re.search(r"(?m)^[ \t]*"+re.escape(k)+r"[ \t]*=[^\n]*(?:\n|$)",body)
        if match:
            old=match[0]
            line="" if v is None else old.partition("=")[0]+"="+v+(nl if old.endswith("\n") else "")
            body=body[:match.start()]+line+body[match.end():]
        elif v is not None:
            stripped=body.rstrip("\r\n")
            rem=body[len(stripped):]
            prefix="" if self.text[:a].endswith("\n") else nl
            body=prefix+stripped+(nl if stripped else "")+k+"="+v+((rem or nl) if stripped else nl+rem)
        self.text=self.text[:a]+body+self.text[b:]
    def trim(self,g):
        rg=blocks(self.text,g)
        if not rg:return
        start,end=rg
        if self.text[start:end].strip():return
        header=self.text.rfind("[",0,start)
        if header<0:return
        if end==len(self.text) and self.text[:header].endswith(self.eol*2):
            header-=len(self.eol)
        self.text=self.text[:header]+self.text[end:]
    def result(self,existed):
        if not existed and not self.text.strip():return None
        return self.text.encode()
