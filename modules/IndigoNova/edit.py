"""Small independent edit journals. Recover interrupted writes and protect later edits."""
import base64, json, stat, contextlib
from nbase import STATE,Issue,path_for,sha,atomic,dump

def encode(b):
    return base64.b64encode(b).decode("ascii") if b is not None else None

def decode(v):
    return base64.b64decode(v,validate=True) if v is not None else None

def digest(b):
    return sha(b) if b is not None else None

class Edit:
    def __init__(self):
        self.journal=STATE/(self.name+".json")
        self.pending=STATE/(self.name+".pending")
    def path(self,rel):
        if rel not in self.allowed: raise Issue("Неизвестный ресурс "+rel)
        return path_for(self.root,rel)
    def read(self,rel):
        p=self.path(rel)
        if p.is_symlink() or (p.exists() and (not p.is_file() or p.stat().st_size>10000000)):
            raise Issue("Проверь тип файла "+str(p))
        return p.read_bytes() if p.exists() else None
    def load(self,file):
        if file.is_symlink(): raise Issue("Ссылка вместо резервной копии.")
        if not file.exists():return None
        s=json.loads(file.read_bytes())
        if s.get("root")!=str(self.root) or s.get("v")!=1:
            raise Issue("Снимок относится к другой установке.")
        return s
    def snapshot(self):
        if self.pending.exists():
            raise Issue("Прошлый запуск прерван. Повтори установку или откат.")
        s=self.load(self.journal)
        if s:
            for rel,h in s["applied"].items():
                if digest(self.read(rel))!=h:raise Issue("Сохранил правки пользователя в "+str(self.path(rel))+". Верни версию Nova перед повтором.")
        return s
    def put(self,rel,b,mode):
        p=self.path(rel)
        if b is not None:
            p.parent.mkdir(parents=True,exist_ok=True)
            atomic(p,b,mode & 0o777)
        else:
            p.unlink(missing_ok=True)
            if rel.startswith("contents/config/"):
                with contextlib.suppress(OSError): p.parent.rmdir()
    def recover(self):
        t=self.load(self.pending)
        if not t:return
        if digest(self.journal.read_bytes() if self.journal.exists() else None)==t["final"]:
            self.pending.unlink()
            return
        for rel,record in reversed(list(t["rollback"].items())):
            prev,h,mode=record
            b=self.read(rel)
            if b==decode(prev):continue
            if digest(b)!=h:raise Issue("Проверь локальную правку перед восстановлением "+rel)
            self.put(rel,decode(prev),mode)
        self.pending.unlink()
    def commit(self,old,orig,target,meta,finish=False):
        if self.snapshot()!=old:raise Issue("Во время установки изменился снимок.")
        if not set(target)<=set(orig):raise Issue("Нет снимка для записи.")
        current={r:self.read(r) for r in orig}
        modes={}
        for rel,b in current.items():
            if digest(b)!=(old["applied"][rel] if old else digest(orig[rel])):
                raise Issue("Файл изменился в процессе установки "+rel)
            modes[rel]=stat.S_IMODE(self.path(rel).stat().st_mode) if b is not None else 0o644
        head={"root":str(self.root),"v":1}
        new={**orig,**target}
        if finish and orig!=new:raise Issue("Неполный набор для отката.")
        doc=None if finish else dump({**head,"orig":{k:encode(b) for k,b in orig.items()},
             "applied":{k:digest(b) for k,b in new.items()},"meta":meta})
        changes={k:[encode(b),digest(new[k]),modes[k]] for k,b in current.items() if new[k]!=b}
        atomic(self.pending,dump({**head,"rollback":changes,"final":digest(doc)}))
        try:
            for rel in changes:
                if self.read(rel)!=current[rel]:raise Issue("Файл изменился извне "+rel)
                self.put(rel,new[rel],modes[rel])
                if self.read(rel)!=new[rel]:raise Issue("Не удалось проверить "+rel)
            if doc is None:self.journal.unlink()
            else:atomic(self.journal,doc)
            self.pending.unlink()
        except BaseException:
            self.recover()
            raise
    def original(self,s):
        return {k:decode(b) for k,b in s["orig"].items()}
    def undo(self):
        self.recover()
        old=self.snapshot()
        if old:
            self.commit(old,self.original(old),{},None,finish=True)
            print("↶ "+self.name+" · исходные файлы восстановлены")
        else:print(self.name+" · нет изменений для отката")
