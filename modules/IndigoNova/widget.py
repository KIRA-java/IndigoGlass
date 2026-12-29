"""Extend the existing local.indigo.thermals instance in place. Keep its sensor bindings."""
import contextlib, json, os, re, secrets, time
from pathlib import Path
from edit import Edit
from nbase import STATE,CONF,DATA,CMD,Issue,resource,local,write,bus,atomic,run,dump
from styles import kcfg

PLUGIN="local.indigo.thermals"
SHELL=("org.kde.plasmashell","/PlasmaShell","org.kde.PlasmaShell")
STAT=("org.kde.ksystemstats1","/org/kde/ksystemstats1","org.kde.ksystemstats1")
NAMES=("motion","monitor","control","island")
FLAGS=dict(zip(NAMES,"MGCI"))
MAIN="contents/ui/main.qml"
CFG="contents/config/main.xml"
PATHS={n:"contents/ui/Nova"+n.title()+".qml" for n in NAMES}
SYMBOL="contents/ui/NovaSymbol.qml"
OSD=[("plasmaparc","General",k) for k in ("VolumeOsd","DefaultOutputDeviceOsd")]
BACK=STATE/"indicators.json"
SERVICE="plasma-plasmashell.service"
JS=r"""
(function(){
    var p=panels(), found=0, signal="";
    for(var i=0;i<p.length;i++){
        var ws=p[i].widgets();
        for(var j=0;j<ws.length;j++){
            var w=ws[j];
            if(w.type!=="local.indigo.thermals") continue;
            found++;
            w.currentConfigGroup=["General"];
            signal=String(w.readConfig("novaReady",""));
        }
    }
    print("NOVA="+found+"|"+signal)
})();
"""
def panel():
    out=bus("call",*SHELL,"evaluateScript","s",JS)
    m=re.search(r"NOVA=(\d+)\|([a-zA-Z0-9]*)",str(out))
    if not m:raise Issue("Нет ответа от панели Plasma.")
    return int(m[1]),m[2]

def reserve_osd(on):
    if BACK.is_symlink():raise Issue("Необычный тип файла резервной копии.")
    if on:
        if BACK.exists():return
        vals=[local(k) for k in OSD]
        atomic(BACK,dump(dict(root=str(CONF),old=vals)))
        try:
            for k in OSD:write(k,"false")
        except BaseException:
            reserve_osd(False)
            raise
        print("✓ Обычные индикаторы громкости и смены выхода переданы капсуле")
    elif BACK.exists():
        doc=json.loads(BACK.read_bytes())
        if doc["root"]!=str(CONF) or len(doc["old"])!=len(OSD):raise Issue("Другая копия настроек звука.")
        for k,old in zip(OSD,doc["old"]):
            if local(k)=="false":write(k,old)
        BACK.unlink()
        print("↶ Восстановлены прежние индикаторы звука")

def sensors(ui):
    match=re.search(r'\bgpuId\s*:\s*"(gpu/gpu\d+)/',ui)
    card=match[1] if match else "gpu/gpu0"
    try:
        table=bus("call",*STAT,"allSensors")
        if not isinstance(table,dict):raise Issue("Нет списка датчиков.")
    except Exception:
        print("• ksystemstats пока не ответил. Выбраны стандартные датчики.")
        return dict(load="cpu/all/usage",gpu=card+"/usage",ram="memory/physical/used",vram=card+"/usedVram")
    def one(*patterns):
        for pat in patterns:
            for key in sorted(table):
                if re.fullmatch(pat,key,re.I):return key
        return ""
    def fan(gpu):
        choices=[]
        for k,v in table.items():
            text=(k+" "+str(v)).lower()
            if "fan" not in text or re.search("temp|pwm|volt|power",k,re.I):continue
            if re.search(r'/(speed|fan\d*|fan\d*_input|fanSpeed|rpm)$',k,re.I) is None and "rpm" not in text:continue
            isgpu=k.startswith("gpu/") or any(n in text for n in ["nvidia","amdgpu","geforce","gpu fan"])
            if gpu!=isgpu:continue
            if k.startswith("gpu/") and not k.startswith(card+"/"):continue
            choices.append((0 if "cpu" in text or card in k else 1,k))
        return min(choices)[1] if choices else ""
    return dict(load=one("cpu/all/usage"),gpu=one(card+"/usage",card+"/gpuUsage","gpu/all/usage"),
                ram=one("memory/physical/used","memory/physical/usedPercent"),
                vram=one(card+"/usedVram",card+"/vramUsed",card+"/memoryUsed",card+"/usedVramPercent"),fan=fan(False),gpuFan=fan(True))

HOVER="""
    toolTipItem: Loader {
        id: novaGraph
        source: "NovaMonitor.qml"
        width:350; height:244
        Layout.minimumWidth:350; Layout.minimumHeight:244
        Layout.maximumWidth:350; Layout.maximumHeight:244
        onLoaded: {
            item.cpu=Qt.binding(()=>root.cpu)
            item.gpu=Qt.binding(()=>root.gpu)
        }
    }
"""
TRIGGER="""
        MouseArea {
            anchors.fill: parent; z:40; acceptedButtons:Qt.LeftButton
            cursorShape:Qt.PointingHandCursor
            onClicked:root.expanded=!root.expanded
        }
"""
FULL="""
    preloadFullRepresentation: true
    fullRepresentation: Item {
        id: sheet
        readonly property real natural: hubLoader.item?.implicitHeight ?? 360
        Layout.minimumWidth: 350; Layout.preferredWidth: 384
        Layout.minimumHeight: 315; Layout.preferredHeight: Math.min(670, Math.max(natural,335))
        implicitWidth:384; implicitHeight:Layout.preferredHeight
        Flickable {
            anchors.fill:parent;clip:true
            contentHeight: sheet.natural
            contentWidth:width
            boundsBehavior: Flickable.StopAtBounds
            interactive:contentHeight>height
            Loader {
                id:hubLoader; width:sheet.width;source:"NovaControl.qml"
                onStatusChanged:root.hubOK=status===Loader.Ready
            }
        }
        Text {
            visible:hubLoader.status===Loader.Error
            anchors.centerIn:parent;width:parent.width-24;wrapMode:Text.Wrap;color:"#dcefff"
            text:"Не загрузились модули Plasma. Проверь компоненты plasma-pa, powerdevil и bluedevil."
        }
    }
"""
CHECK="""
        Timer {
            readonly property string report: "__CODE__"__TESTS__
            interval: 1150; running: true
            onReportChanged: restart()
            onTriggered: {
                if (Plasmoid.configuration.novaReady!==report) Plasmoid.configuration.novaReady=report
            }
        }
"""
def adjust_bluetooth(text):
    # Some desktop PCs ship the sound and power applets without the Bluetooth packages.
    from paths6 import locations
    if any((p/"org/kde/bluezqt/qmldir").is_file() for p in locations("qml")):
        return text
    fallback="""    QtObject {
        id:novaBT
        readonly property bool bluetoothOperational:false
        property bool bluetoothBlocked:false
        readonly property var adapters:[]
        readonly property var connectedDevices:[]
    }
"""
    text=text.replace("import org.kde.bluezqt as BT","").replace("BT.Manager","novaBT")
    return text.replace("Item {\n","Item {\n"+fallback,1)

def generate(main,enabled,code):
    ui=main.decode()
    for word in ("PlasmoidItem {","id: root\n","id: thermal\n","fullRepresentation: Item {",
                 "preferredRepresentation: fullRepresentation","property int gpu:","property int cpu:"):
        if ui.count(word)!=1:raise Issue("Виджет CPU/GPU отличается от Indigo Prism. Оригинал сохранён.")
    if "novaReady" in ui:raise Issue("Уже есть версия Nova. Нужен её снимок.")
    data={CFG:kcfg('<entry name="novaReady" type="String"><default></default></entry>')}
    tests=[]; hooks=[]; top=[]
    if {"control","island"}&set(enabled):data[SYMBOL]=resource("qml/Symbol.qml")
    for n in NAMES:
        if n not in enabled:continue
        text=resource("qml/"+n.title()+".qml").decode()
        if n in ("control","island"):text=adjust_bluetooth(text)
        if n=="monitor":
            ids=sensors(ui)
            text=text.replace("__IDS__",json.dumps(ids,ensure_ascii=True)).replace("__HINT__",
                "Нажми на температуры для управления" if "control" in enabled else "За последнюю минуту  ·  обновление раз в секунду")
            top.append(HOVER)
            test="novaGraph.status===Loader.Ready"
        elif n=="control":
            top.append("    property bool hubOK: false\n"+FULL)
            hooks.append(TRIGGER)
            ui=ui.replace("preferredRepresentation: fullRepresentation","preferredRepresentation: compactRepresentation")
            ui=ui.replace("fullRepresentation: Item {","compactRepresentation: Item {")
            test="root.hubOK"
        else:
            hooks.append('        Loader { id: nova'+n+'; visible:false; source:"Nova'+n.title()+'.qml" }')
            test="!!novaisland.item?.ready" if n=="island" else "(novamotion.item?.hooked ?? 0)>0"
        data[PATHS[n]]=text.encode()
        tests.append(' + ('+test+' ? "'+FLAGS[n]+'" : "")')
    hooks.append(CHECK.replace("__CODE__",code).replace("__TESTS__","".join(tests)))
    ui=ui.replace("id: root\n","id: root\n"+"\n".join(top)+"\n")
    ui=ui.replace("id: thermal\n","id: thermal\n"+"\n".join(hooks)+"\n")
    data[MAIN]=ui.encode()
    return data

def restart():
    try:
        if run("systemctl","--user","is-active",SERVICE)!="active":return False
        print("Обновляю оболочку Plasma…",flush=True)
        run("systemctl","--user","restart",SERVICE,timeout=45)
        return True
    except Exception as e:
        print("• Оболочка не перезапустилась автоматически · "+str(e))
        return False

def inspect(meta,wait=0):
    deadline=time.monotonic()+wait
    token=meta["code"]
    ready=set()
    while True:
        reply=""
        try:
            count,reply=panel()
            if count!=1:reply=""
        except Exception:pass
        if not reply.startswith(token):
            with contextlib.suppress(OSError):
                t=(CONF/"plasma-org.kde.plasma.desktop-appletsrc").read_text(errors="replace")
                m=re.search(r"(?m)^novaReady=("+token+r"[MGCI]*)\s*$",t)
                if m:reply=m[1]
        if reply.startswith(token):
            ready={n for n in meta["enabled"] if FLAGS[n] in reply[len(token):]}
        if len(ready)==len(meta["enabled"]) or time.monotonic()>=deadline:break
        time.sleep(.65)
    for n in meta["enabled"]:
        print(("✓ " if n in ready else "? ")+n+" · "+("получен сигнал запуска" if n in ready else "установлено, запуск пока не подтверждён"))
    return ready

class Panel(Edit):
    name="widget"
    root=DATA/"plasma/plasmoids"/PLUGIN
    allowed=[*PATHS.values(),SYMBOL,CFG,MAIN]
    def status(self):
        old=self.snapshot()
        if not old:print("Виджет Nova · нет установки")
        else:inspect(old["meta"])
        if BACK.exists():print("Индикатор громкости · Nova")
    def update(self,selected,undo=False):
        self.recover()
        old=self.snapshot()
        before=set(old["meta"]["enabled"]) if old else set()
        after=before-selected if undo else before|selected
        if undo and "island" in selected:reserve_osd(False)
        if after==before:
            if old and not undo:
                ready=inspect(old["meta"],1)
                if "island" in after:reserve_osd("island" in ready)
            else:print("Виджет · нет новых изменений")
            return
        if old:orig=self.original(old)
        else:
            orig={rel:self.read(rel) for rel in self.allowed}
            if not orig[MAIN]:raise Issue("Не найден виджет температур Indigo Prism.")
            if any(b is not None for rel,b in orig.items() if rel!=MAIN):raise Issue("Папка виджета уже содержит дополнительные файлы с теми же именами.")
            if panel()[0]!=1:raise Issue("На панели нужен один виджет температур Indigo Prism.")
        meta={"enabled":sorted(after),"code":secrets.token_hex(7)}
        data=generate(orig[MAIN],after,meta["code"]) if after else {}
        if BACK.exists():reserve_osd(False)
        self.commit(old,orig,data,meta,finish=not after)
        print(("↶ " if undo else "✓ ")+"Виджет · "+", ".join(sorted(selected & (before ^ after))))
        if not restart():
            print("Выйди из сеанса KDE и войди снова. Затем выполни ту же команду для проверки.")
            return
        if not after:return
        ready=inspect(meta,11)
        if "island" in ready:reserve_osd(True)
        if ready!=after:
            print("Для повторной проверки — "+CMD+" status")
