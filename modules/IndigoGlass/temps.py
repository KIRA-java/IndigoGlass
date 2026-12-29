"""One panel item. No background script, shell command, or new system service."""
import json
import re
import time
import math
from infra import Issue, DATA, Part, bus, CMD
ID="local.indigo.thermals"
STAT=("org.kde.ksystemstats1","/org/kde/ksystemstats1","org.kde.ksystemstats1")
SHELL=("org.kde.plasmashell","/PlasmaShell","org.kde.PlasmaShell")
UI=r"""import QtQuick
import QtQuick.Layouts
import org.kde.plasma.plasmoid
import org.kde.ksysguard.sensors as Sensors

PlasmoidItem {
    id: root
    preferredRepresentation: fullRepresentation
    readonly property string cpuId: __CPU__
    readonly property string gpuId: __GPU__
    function temp(v) {
        const n = Number(v)
        return isFinite(n) && n > 0 && n < 180 ? Math.round(n) : -1
    }
    function display(v) {
        return v > 0 ? v + "°" : "—"
    }
    Sensors.Sensor { id: processor; sensorId: root.cpuId; updateRateLimit: 1000 }
    Sensors.Sensor { id: card; sensorId: root.gpuId; updateRateLimit: 1000 }
    readonly property int cpu: temp(processor.value)
    readonly property int gpu: temp(card.value)
    toolTipMainText: "Температура · °C"
    toolTipSubText: __CAP__ + "   " + display(cpu) + "\nВидеокарта   " + display(gpu)
                     + (cpu < 0 || gpu < 0 ? "\nПрочерк — нет данных от датчика" : "")

    fullRepresentation: Item {
        id: thermal
        implicitWidth: row.implicitWidth + 18
        implicitHeight: Math.max(24, row.implicitHeight)
        Layout.minimumWidth: implicitWidth
        Layout.preferredWidth: implicitWidth
        Layout.maximumWidth: implicitWidth
        Layout.minimumHeight: 20
        readonly property int px: Math.round(Math.max(12, Math.min(15, height * 0.32)))
        TextMetrics {
            id: meter
            font.pixelSize: thermal.px
            font.weight: Font.Medium
            text: "88°"
        }
        component Reading: Row {
            required property string kind
            required property color tint
            required property int current
            spacing: 5
            Text {
                anchors.verticalCenter: parent.verticalCenter
                text: parent.kind
                font.pixelSize: Math.round(thermal.px * 0.76)
                font.weight: Font.DemiBold
                font.letterSpacing: 0.45
                color: parent.tint
                style: Text.Raised
                styleColor: "#7c061325"
            }
            Text {
                anchors.verticalCenter: parent.verticalCenter
                width: Math.ceil(meter.advanceWidth + thermal.px * 0.28)
                text: root.display(parent.current)
                horizontalAlignment: Text.AlignHCenter
                font.pixelSize: thermal.px
                font.weight: Font.Medium
                fontSizeMode: Text.HorizontalFit
                minimumPixelSize: 10
                color: parent.current < 0 ? "#9db0c7" : parent.current >= 85 ? "#ffae91"
                     : parent.current >= 75 ? "#ffdd9c" : "#f4f9ff"
                style: Text.Raised
                styleColor: "#a0061429"
                Behavior on color { ColorAnimation { duration: 230 } }
            }
        }
        Row {
            id: row
            anchors.centerIn: parent
            spacing: 9
            Reading { kind: "CPU"; tint: "#86e6f9"; current: root.cpu }
            Rectangle {
                height: thermal.px
                width: 1
                anchors.verticalCenter: parent.verticalCenter
                color: "#47d9ecff"
            }
            Reading { kind: "GPU"; tint: "#c5baff"; current: root.gpu }
        }
    }
}
"""

# Query the actual sensors. Only store the two chosen IDs.
def choose(info):
    ids=set(info)
    cpus=[("cpu/all/maximumTemperature","Самое горячее ядро"),
          ("cpu/all/averageTemperature","Среднее по ядрам")]
    cpu,cap=next(((s,t) for s,t in cpus if s in ids),("", ""))
    gpus=sorted(x for x in ids if re.fullmatch("gpu/gpu[0-9]+/temperature",x))
    # ksystemstats orders devices by index. Never prefer a particular vendor.
    gpu=min(gpus,key=lambda x:int(x.split("/")[1][3:])) if gpus else None
    if not cpu or not gpu:
        raise Issue("Не нашёл пару температур CPU и GPU в системном мониторе KDE.")
    return {"cpu":cpu,"gpu":gpu,"cap":cap}


def detect():
    for delay in (0,.8,1.3):
        time.sleep(delay)
        data=bus("call",*STAT,"allSensors")
        if not isinstance(data,dict):
            raise Issue("Не распознал ответ ksystemstats.")
        try:
            return choose(data)
        except Issue:
            if delay==1.3:
                raise


def readings(meta):
    data=bus("call",*STAT,"sensorData","as","2",meta["cpu"],meta["gpu"])
    values={}
    for key,v in data:
        if isinstance(v,dict):
            v=v.get("data")
        if isinstance(v,list) and len(v)==1:
            v=v[0]
        if isinstance(v,(float,int)) and math.isfinite(v) and 0<v<180:
            values[key]=str(round(v))+"°"
    return [values.get(meta[k],"—") for k in ("cpu","gpu")]


JS=r"""
(function(q){
 function answer(r){print("PRISM="+JSON.stringify(r));}
 function err(t){answer({error:String(t)});}
 try {
   var list=panels(), choices=[], hits=[], i,j,w,p,m,ws;
   for(i=0;i<list.length;i++){
     p=list[i];
     if(p.location==="bottom" && p.screen>=0 && (!q.pid || q.pid===p.id)) choices.push(p);
     ws=p.widgets();
     for(j=0;j<ws.length;j++) if(ws[j].type===q.plugin) hits.push(ws[j]);
   }
   if(q.op==="remove" || q.op==="left"){
     if(q.op==="remove" && q.wid)
       for(i=0;i<hits.length;i++) if(hits[i].id===q.wid) hits[i].remove();
     return answer({count:hits.length});
   }
   if(choices.length!==1) return err("Не удалось выбрать одну нижнюю панель.");
   p=choices[0];
   if(q.op==="inspect" && hits.length) return err("Такой виджет уже есть на панели.");
   if(p.locked && q.op!=="check") return err("Редактирование панели заблокировано.");
   if(q.op==="add"){
     if(hits.length) return err("Виджет уже есть.");
     w=p.addWidget(q.plugin);
     if(!w || !w.id) return err("Plasma не смогла добавить виджет.");
     return answer({id:w.id,pid:p.id});
   }
   var target=-1,clock=-1, found=null;
   ws=p.widgets();
   for(i=0;i<ws.length;i++){
     m=ws[i];
     if(m.type==="org.kde.plasma.systemtray" || m.type==="org.kde.plasma.private.systemtray") target=m.index;
     if(m.type==="org.kde.plasma.digitalclock") clock=m.index;
     if(m.type===q.plugin && m.id===q.wid) found=m;
   }
   if(target<0) target=clock;
   if(q.op==="inspect") return answer({pid:p.id,target:target});
   if(!found || found.index<0) return answer({id:0});
   var desired=target-(found.index<target?1:0);
   if(q.op==="position" && target>=0 && desired!==found.index) found.index=desired;
   answer({id:found.id,index:found.index,aligned:target>=0 && desired===found.index});
 } catch(e) {err(e);}
})(%s);
"""


def panel(op,pid=None,wid=None):
    if any(n is not None and type(n) is not int for n in (pid,wid)):
        raise Issue("Неожиданный номер виджета.")
    script=JS%json.dumps(dict(plugin=ID,op=op,pid=pid,wid=wid))
    out=bus("call",*SHELL,"evaluateScript","s",script)
    for line in str(out).splitlines():
        if line.strip().startswith("PRISM="):
            r=json.loads(line.strip()[6:])
            if "error" in r:
                raise Issue(r["error"])
            return r
    raise Issue("Нет ответа от Plasma. Запусти из Konsole в своём сеансе.")


class Temps(Part):
    name="temps"
    root=DATA/"plasma/plasmoids"/ID

    def prepare(self):
        p=panel("inspect")
        meta=detect()
        meta.update(pid=p["pid"],wid=None)
        return meta

    def assets(self,meta):
        doc={"KPackageStructure":"Plasma/Applet","X-Plasma-API-Minimum-Version":"6.0",
             "KPlugin":{"Id":ID,"Version":"1.0","Name":"Indigo · CPU и GPU",
             "Description":"Температуры процессора и видеокарты","Category":"System Information",
             "Icon":"temperature-normal","License":"MIT","Authors":[{"Name":"KIRA-java"}]}}
        ui=UI
        for key in ("cpu","gpu","cap"):
            ui=ui.replace("__"+key.upper()+"__",json.dumps(meta[key],ensure_ascii=False))
        return {"metadata.json":json.dumps(doc,ensure_ascii=False,indent=2).encode(),
                "contents/ui/main.qml":ui.encode()}

    def activate(self,s):
        meta=s["meta"]
        pid=meta["pid"]
        time.sleep(.28)
        added=panel("add",pid)
        meta["wid"]=wid=added["id"]
        self.remember(s)
        for delay in (.32,.48,.75,1.1):
            time.sleep(delay)
            if panel("check",pid,wid).get("id")==wid:
                break
        else:
            raise Issue("Plasma не подтвердила добавление на панель.")
        panel("position",pid,wid)
        for delay in (.38,.55,1.1):
            time.sleep(delay)
            if all(x!="—" for x in readings(meta)):
                break

    def label(self,s):
        m=s["meta"]
        where=panel("check",m["pid"],m["wid"])
        if not where.get("id"):
            raise Issue("Не вижу виджет на исходной панели. Для восстановления выполни\n"
                        +CMD+" temps undo\n"+CMD+" temps")
        c,g=readings(m)
        placement="перед системными значками" if where["aligned"] else "на нижней панели"
        return ("CPU "+c+" · GPU "+g+" · "+placement+
                (" · жду показаний KDE, для проверки "+CMD+" status" if "—" in (c,g) else ""))

    def deactivate(self,s):
        meta=s["meta"]
        if meta["wid"] is not None:
            panel("remove",meta["pid"],meta["wid"])
        for delay in (.25,.4,.55,.8):
            time.sleep(delay)
            if not panel("left")["count"]:
                return
        raise Issue("Виджет ещё на панели. Сохранил его файлы.")
