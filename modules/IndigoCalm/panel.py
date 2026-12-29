"""Small changes via the live Plasma 6.8 scripting API. No applet is removed."""
import json
import re
import time
import subprocess as sp
from concurrent.futures import ThreadPoolExecutor
from base import STATE, CMD, Issue, run, bus, atomic

TRAY="org.kde.plasma.systemtray"
CLOCK="org.kde.plasma.digitalclock"
PEEK="org.kde.plasma.showdesktop"
FOLDER="org.kde.plasma.folder"
KEEP=["org.kde.plasma."+x for x in ("volume","keyboardlayout","networkmanagement")]
COMMON=["org.kde.plasma."+x for x in (
    "notifications","clipboard","mediacontroller","brightness","battery","devicenotifier",
    "bluetooth","manage-inputmethod","keyboardindicator","printmanager","displayconfiguration")]
ALLOWED={TRAY:{"shownItems":[],"hiddenItems":[],"showAllItems":False},
         CLOCK:{"customDateFormat":"","dateFormat":"","showDate":True},
         PEEK:{"icon":""},FOLDER:{"icon":"","useCustomIcon":False}}
SHELL=("org.kde.plasmashell","/PlasmaShell","org.kde.PlasmaShell")
SCRIPT=r"""
(function(q) {
 function done(r){print("CALMRESULT="+JSON.stringify(r));}
 function problem(s){return done({error:String(s)});}
 function read(w,k,d){
    var v=w.readConfig(k,d);
    if(v===undefined || v===null) return d;
    if(typeof d==="boolean") return v===true || v===1 || v==="true" || v==="1";
    if(typeof d==="string") return String(v);
    var a=[];
    if(typeof v==="string") v=v.split(",");
    for(var i=0;i<v.length;i++) if(String(v[i])) a.push(String(v[i]));
    return a;
 }
 try{
    var all=panels(),ps=[],i,j,k,p,w;
    for(i=0;i<all.length;i++){
       p=all[i];
       if(p.location==="bottom" && p.screen>=0 && (!q.id || p.id===q.id)) ps.push(p);
    }
    if(ps.length!==1 && !q.id){
        var hits=[];
        for(i=0;i<ps.length;i++){
            if(ps[i].widgets("local.indigo.thermals").length===1)hits.push(ps[i]);
        }
        ps=hits;
    }
    if(ps.length!==1) return problem("Не могу однозначно выбрать нижнюю панель.");
    p=ps[0];
    var ws=p.widgets(),obj={},res={id:p.id,locked:!!p.locked,tray:null,clock:null,extras:[],known:[],thermal:false};
    for(i=0;i<ws.length;i++){
        w=ws[i];
        if(w.type==="local.indigo.thermals")res.thermal=true;
        var item={id:w.id,kind:w.type,index:typeof w.index==="number"?w.index:-1,values:{}}, a=item.values;
        obj[String(w.id)]=w;
        if(w.type==="org.kde.plasma.systemtray"){
            if(res.tray) return problem("На одной панели найдено два системных трея.");
            w.currentConfigGroup=["General"];
            a.shownItems=read(w,"shownItems",[]);
            a.hiddenItems=read(w,"hiddenItems",[]);
            a.showAllItems=read(w,"showAllItems",false);
            res.known=read(w,"knownItems",[]).concat(read(w,"extraItems",[]));
            res.tray=item;
        }else if(w.type==="org.kde.plasma.digitalclock"){
            if(res.clock) return problem("На одной панели найдено двое часов.");
            w.currentConfigGroup=["General"];
            a.showDate=read(w,"showDate",true);
            a.dateFormat=read(w,"dateFormat","shortDate");
            a.customDateFormat=read(w,"customDateFormat","ddd d");
            res.clock=item;
        }else if(w.type==="org.kde.plasma.showdesktop" || w.type==="org.kde.plasma.folder"){
            w.currentConfigGroup=["General"];
            a.icon=read(w,"icon",w.type==="org.kde.plasma.folder"?"folder-symbolic":"user-desktop-symbolic");
            if(w.type==="org.kde.plasma.folder")a.useCustomIcon=read(w,"useCustomIcon",false);
            res.extras.push(item);
        }
    }
    if(q.changes){
        if(p.locked) return problem("Редактирование панели заблокировано.");
        for(i=0;i<q.changes.length;i++){
            var c=q.changes[i];
            w=obj[String(c.id)];
            if(!w || w.type!==c.kind) return problem("Набор виджетов успел измениться.");
        }
        for(i=0;i<q.changes.length;i++){
            var edit=q.changes[i];
            w=obj[String(edit.id)];
            w.currentConfigGroup=["General"];
            for(j=0;j<edit.pairs.length;j++)w.writeConfig(edit.pairs[j][0],edit.pairs[j][1]);
            w.reloadConfig();
        }
        return done({written:true});
    }
    return done(res);
 }catch(e){return problem(e);}
})(%s);
"""


def same(a,b):
    if isinstance(a,list) and isinstance(b,list):
        return sorted(a)==sorted(b)
    return type(a)==type(b) and a==b


def js(pid=None,changes=None):
    if pid is not None and type(pid) is not int:
        raise Issue("Неизвестный номер панели.")
    if changes:
        for c in changes:
            if type(c["id"]) is not int or c["kind"] not in ALLOWED:
                raise Issue("Неизвестный виджет.")
            for k,v in c["pairs"]:
                if type(v) is not type(ALLOWED[c["kind"]][k]) or (type(v) is list and
                        not all(type(x) is str for x in v)):
                    raise Issue("Неизвестный параметр апплета.")
    src=SCRIPT%json.dumps(dict(id=pid,changes=changes),ensure_ascii=True)
    rep=bus("call",*SHELL,"evaluateScript","s",src)
    for line in str(rep).splitlines():
        if line.strip().startswith("CALMRESULT="):
            r=json.loads(line.strip().partition("=")[2])
            if "error" in r:
                raise Issue(r["error"])
            return r
    raise Issue("Нет ответа от панели Plasma. Используй Konsole в своём сеансе.")


def sni():
    # Only IDs used by the status tray. Never fetch tooltips, titles or menus.
    try:
        names=bus("get-property","org.kde.StatusNotifierWatcher","/StatusNotifierWatcher",
                  "org.kde.StatusNotifierWatcher","RegisteredStatusNotifierItems")
    except (Issue,ValueError,OSError,sp.SubprocessError):
        return []
    def resolve(name):
        service,_,tail=name.partition("/")
        if not re.fullmatch(r"[:a-zA-Z0-9._-]+",service) or not re.fullmatch(r"[a-zA-Z0-9_/]*",tail):
            return ""
        try:
            raw=run("busctl","--user","--json=short","--timeout=2s","get-property",
                    service,"/"+(tail or "StatusNotifierItem"),"org.kde.StatusNotifierItem","Id",timeout=3)
            v=json.loads(raw)["data"]
            if isinstance(v,list): v=v[0] if v else ""
            if not isinstance(v,str) or not re.fullmatch(r"[\w. @:+-]{1,160}",v):
                return ""
            return "dropbox-client-PID" if v.startswith("dropbox-client-") else v
        except (Issue,ValueError,OSError,sp.SubprocessError,KeyError):
            return ""
    if not isinstance(names,list):
        return []
    with ThreadPoolExecutor(max_workers=5) as pool:
        return [v for v in pool.map(resolve,[n for n in names if type(n) is str][:64]) if v]


def plan(r,apps):
    if r["locked"]:
        raise Issue("Редактирование панели заблокировано.")
    tray,clock=r["tray"],r["clock"]
    if not tray or not clock:
        raise Issue("Нужны системный трей и цифровые часы KDE на одной панели.")
    updates=[]
    def add(item,wanted):
        old=item["values"]
        changes={k:[old[k],v] for k,v in wanted.items() if not same(old[k],v)}
        if changes:
            updates.append(dict(id=item["id"],kind=item["kind"],changes=changes))
    old=tray["values"]
    candidates=r["known"]+old["hiddenItems"]+old["shownItems"]+apps+COMMON
    hidden=list(dict.fromkeys(x for x in candidates if x not in KEEP and x))
    add(tray,{"hiddenItems":hidden,"shownItems":KEEP,"showAllItems":False})
    add(clock,{"customDateFormat":"d MMM","dateFormat":"custom","showDate":True})
    for item in r["extras"]:
        # Change only a post-clock stock desktop/folder glyph. Keep shortcuts,
        # custom images, paths, actions, widget IDs and all widget geometry.
        if clock["index"]<0 or item["index"]<=clock["index"]:
            continue
        icon=item["values"]["icon"]
        if item["kind"]==PEEK and icon in ("user-desktop","desktop","desktop-symbolic",""):
            add(item,{"icon":"user-desktop-symbolic"})
        if item["kind"]==FOLDER and (not item["values"]["useCustomIcon"] or
                                    icon in ("folder","folder-symbolic","user-desktop","user-desktop-symbolic")):
            add(item,{"useCustomIcon":True,"icon":"folder-symbolic"})
    return {"v":1,"id":r["id"],"updates":updates,"done":False}


def target(s,r,undo=False,checking=False):
    items={o["id"]:o for o in [r.get("tray"),r.get("clock")]+r["extras"] if o}
    result=[]
    for item in s["updates"]:
        cur=items.get(item["id"])
        if not cur or cur["kind"]!=item["kind"]:
            if undo:
                print("Пропустил виджет, который был убран с панели.")
                continue
            raise Issue("Состав виджетов изменился.")
        pairs=[]
        for k,(before,after) in item["changes"].items():
            current=cur["values"][k]
            dest,expect=(before,after) if undo else (after,before)
            if same(current,dest):
                continue
            if not same(current,expect) and not checking:
                if undo:
                    print("Оставил твоё изменение · "+k)
                    continue
                raise Issue("Кто-то изменил "+k+" во время установки.")
            pairs.append([k,dest])
        if pairs:
            result.append(dict(id=item["id"],kind=item["kind"],pairs=pairs))
    return result


def perform(s,undo):
    now=js(s["id"])
    edits=target(s,now,undo)
    if not edits:
        return
    js(s["id"],edits)
    for delay in (.25,.46,.75):
        time.sleep(delay)
        now=js(s["id"])
        check={x["id"]:x["values"] for x in [now["tray"],now["clock"]]+now["extras"] if x}
        wrong=[k for obj in edits for k,v in obj["pairs"] if not same(check.get(obj["id"],{}).get(k),v)]
        if not wrong:
            return
    raise Issue("Plasma не подтвердила параметры "+", ".join(wrong))


class Panel:
    name="panel"
    save=STATE/"panel.json"
    desc="Трей · звук, раскладка, сеть. Дата · день и сокращённый месяц."

    def state(self):
        if self.save.is_symlink():
            raise Issue("Снимок панели заменён ссылкой.")
        if not self.save.exists():
            return None
        s=json.loads(self.save.read_text())
        if s["v"]!=1 or type(s["id"]) is not int or not isinstance(s["updates"],list):
            raise Issue("Повреждён исходный снимок панели.")
        return s

    def remember(self,s):
        atomic(self.save,json.dumps(s,indent=2,ensure_ascii=False).encode())

    def status(self):
        s=self.state()
        if s is None:
            print("panel · установка отсутствует")
            return
        if not s.get("done"):
            raise Issue("Был прерван запуск. Восстанови панель командой "+CMD+" panel undo")
        now=js(s["id"])
        if target(s,now,checking=True):
            raise Issue("Настройки панели изменились после установки. Сохранил их.")
        print("panel · "+self.desc+(" CPU и GPU на месте." if now["thermal"] else ""))

    def install(self):
        if self.state() is not None:
            self.status()
            return
        r=js()
        s=plan(r,sni())
        self.remember(s)
        try:
            perform(s,False)
            s["done"]=True
            self.remember(s)
            self.status()
        except BaseException:
            try:
                self.undo()
            except Exception as err:
                print("Повторить восстановление панели — "+CMD+" panel undo · "+str(err))
            raise

    def undo(self):
        s=self.state()
        if s is None:
            print("panel · нечего отменять")
            return
        perform(s,True)
        self.save.unlink()
        print("↶ Панель восстановлена")
