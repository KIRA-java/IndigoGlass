import QtQuick
import QtQuick.Layouts
import org.kde.ksysguard.sensors as Sys

Item {
    id: graph
    property int cpu: -1
    property int gpu: -1
    implicitWidth: 350
    implicitHeight: 244
    property var signalsMap: __IDS__
    readonly property color cyan: "#86e6f9"
    readonly property color iris: "#c5baff"
    property var samples: []
    component Reading: Sys.Sensor {
        property string key
        sensorId: graph.signalsMap[key] || ""
        enabled: sensorId !== ""
        updateRateLimit: 1000
        readonly property real number: enabled && value != null && isFinite(Number(value)) ? Number(value) : -1
        readonly property string display: number < 0 ? "—" : formattedValue || String(Math.round(number))
    }
    Reading { id: c; key: "load" }
    Reading { id: g; key: "gpu" }
    Reading { id: mem; key: "ram" }
    Reading { id: video; key: "vram" }
    Reading { id: fan; key: "fan" }
    Reading { id: gpuFan; key: "gpuFan" }
    function pct(n) { return n<0 ? "—" : Math.round(n)+"%" }
    function degrees(n) { return n<0 ? "—" : n+"°" }
    Timer {
        interval: 1000; repeat: true; running: true
        onTriggered: {
            const stamp = Date.now()
            if(graph.samples.length && stamp - graph.samples[graph.samples.length-1][2] > 3000) graph.samples=[]
            graph.samples=graph.samples.slice(-59).concat([[c.number, g.number,stamp]])
            if(plot.visible) plot.requestPaint()
        }
    }
    component Label: Text {
        font.pixelSize: 13; color: "#bfcfe1"; textFormat: Text.PlainText
        elide: Text.ElideRight; verticalAlignment: Text.AlignVCenter
    }
    component Meter: Rectangle {
        required property string kind
        required property string current
        required property string temp
        required property color tint
        width: (graph.width-10)/2; height: 50; radius: 14
        color: Qt.rgba(tint.r,tint.g,tint.b,0.073)
        border.color: Qt.rgba(tint.r,tint.g,tint.b,0.13)
        Label { x: 13; height: parent.height; text: parent.kind; font.weight: Font.DemiBold; color: parent.tint }
        Label { x: 54; height: parent.height; text: parent.current; font.pixelSize: 19; color: "#f6faff" }
        Label { anchors.right: parent.right; anchors.rightMargin: 13; height: parent.height; text: parent.temp; color: parent.tint; font.pixelSize: 15 }
    }
    Row {
        y: 1; spacing: 10
        Meter { kind: "CPU"; current: graph.pct(c.number); temp: graph.degrees(graph.cpu); tint: graph.cyan }
        Meter { kind: "GPU"; current: graph.pct(g.number); temp: graph.degrees(graph.gpu); tint: graph.iris }
    }
    Label { y: 62; text: "Нагрузка"; font.weight: Font.Medium }
    Label { y: 62; anchors.right: parent.right; text: "60 с"; color: "#95a9c1" }
    Canvas {
        id: plot
        x: 1; y: 86; width: graph.width-2; height: 65
        onVisibleChanged: if(visible) requestPaint()
        onPaint: {
            const p=getContext("2d"); p.clearRect(0,0,width,height)
            p.lineWidth=1; p.strokeStyle="#303f566c"
            for(let i=0;i<3;i++){p.beginPath();p.moveTo(0,1.5+31*i);p.lineTo(width,1.5+31*i);p.stroke()}
            const a=graph.samples
            for(let j=0;j<2;j++){
                p.strokeStyle=j ? "#c5baff" : "#86e6f9"; p.fillStyle=p.strokeStyle
                p.lineWidth=1.8; p.lineCap="round";p.lineJoin="round";p.beginPath()
                let down=false, y=0
                for(let i=0;i<a.length;i++){
                    if(a[i][j]<0){ down=false; continue }
                    const x=2+(width-5)*(60-a.length+i)/59
                    y=height-3-(height-6)*Math.min(100,a[i][j])/100
                    if(!down) p.moveTo(x,y); else p.lineTo(x,y)
                    down=true
                }
                p.stroke()
                if(down){ p.beginPath();p.arc(width-3,y,2.4,0,Math.PI*2);p.fill() }
            }
        }
    }
    component Field: Item {
        required property string title
        required property string number
        width:(graph.width-10)/2; height: 26
        Label { width: 78; height: parent.height; text: parent.title; color: "#9bb1c9"; font.pixelSize: 12 }
        Label { x: 73; width: parent.width-76; height: parent.height; horizontalAlignment: Text.AlignRight; text: parent.number; color: "#edf5ff" }
    }
    Grid {
        y: 162; columns: 2; columnSpacing: 10
        Field { title: "ОЗУ"; number: mem.display }
        Field { title: "Видеопамять"; number: video.display }
        Field { title: "Вентилятор"; number: fan.display }
        Field { title: "Вент. GPU"; number: gpuFan.display }
    }
    Label { anchors.bottom: parent.bottom; height: 21; text: "__HINT__"; color: "#95aac3"; font.pixelSize: 12 }
}
