import QtQuick
import QtQuick.Window
import org.kde.plasma.core as Core
import org.kde.plasma.private.volume as Audio
import org.kde.plasma.private.mpris as Mpris
import org.kde.plasma.workspace.dbus as Bus
import org.kde.bluezqt as BT

Item {
    id: island
    readonly property var display: island.Window.window?.screen ?? null
    readonly property var output: Audio.PreferredDevice.sink
    readonly property int volume: output ? Math.round(100*output.volume/Audio.PulseAudio.NormalVolume) : -1
    readonly property string track: players.currentPlayer?.track || ""
    readonly property string artist: players.currentPlayer?.artist || ""
    readonly property bool playing: players.currentPlayer?.playbackStatus === Mpris.PlaybackStatus.Playing
    readonly property bool ready: !!display && !!output && volume >= 0
    property bool armed: false
    property bool open: false
    property string title
    property string subtitle
    property string glyph
    property int amount: -1
    property string seen: ""
    property var bluetoothNames: []
    Mpris.Mpris2Model { id: players }
    function present(icon,text,detail,level=-1) {
        if(!armed || !display || !text) return
        glyph=icon; title=text; subtitle=detail; amount=level
        disappear.stop()
        bubble.x=Math.round(display.virtualX+(display.width-bubble.width)/2)
        bubble.y=display.virtualY+14
        bubble.visible=true
        open=true; closeAfter.interval=level<0 ? 2900 : 1550; closeAfter.restart()
    }
    function btList(){
        let a=[]
        for (const dev of BT.Manager.connectedDevices) if(dev) a.push(dev.name || "Bluetooth")
        return a
    }
    Timer { running: true; interval: 1900; onTriggered: {
        island.armed=true; island.seen=island.track+"\n"+island.artist
        island.bluetoothNames=island.btList()
    } }
    Timer { id: closeAfter; onTriggered: { island.open=false; disappear.restart() } }
    Timer { id: disappear; interval: 195; onTriggered: bubble.visible=false }
    onVolumeChanged: if(armed && volume>=0 && !switching.running) throttle.restart()
    Timer { id: throttle; interval: 20; onTriggered: {
        if(island.volume>=0) island.present(island.output?.muted || !island.volume ? "audio-volume-muted" : "audio-volume-high",
            island.output?.muted ? "Звук выключен" : "Громкость", "", island.volume)
    } }
    onOutputChanged: if(armed && output) { throttle.stop(); switching.restart() }
    Timer { id: switching; interval:320; onTriggered: {
        if(island.output) island.present("audio-headphones",island.output.description || "Выход звука","Аудиоустройство подключено")
    } }
    onTrackChanged: if(armed) trackDelay.restart()
    onArtistChanged: if(armed) trackDelay.restart()
    onPlayingChanged: if(armed && playing) trackDelay.restart()
    Timer { id:trackDelay; interval:500; onTriggered:{
        const key=island.track+"\n"+island.artist
        if(island.playing && island.track && island.seen!==key) {
            island.seen=key
            island.present("media-playback-start",island.track,island.artist || players.currentPlayer?.identity || "Сейчас играет")
        }
    } }
    Connections {
        target: BT.Manager
        function onConnectedDevicesChanged(){
            const names=island.btList()
            const fresh=names.find(n=>island.bluetoothNames.indexOf(n)===-1)
            if(fresh && island.armed) island.present("preferences-system-bluetooth",fresh,"Подключено по Bluetooth")
            island.bluetoothNames=names
        }
    }
    Bus.SignalWatcher {
        busType: Bus.BusType.System
        service: "org.freedesktop.UDisks2"
        path: "/org/freedesktop/UDisks2"
        iface: "org.freedesktop.DBus.ObjectManager"
        function dbusInterfacesAdded(path, interfaces) {
            if(interfaces && interfaces["org.freedesktop.UDisks2.Drive"]) {
                island.present("drive-removable-media", "Накопитель подключён", "Устройства и диски")
            }
        }
    }
    Core.Dialog {
        id: bubble
        type: Core.Dialog.Tooltip
        location: Core.Types.Floating
        flags: Qt.ToolTip | Qt.WindowDoesNotAcceptFocus | Qt.WindowTransparentForInput | Qt.WindowStaysOnTopHint
        backgroundHints: Core.Dialog.NoBackground
        visible: false
        mainItem: Item {
            width: 396; height: 68
            Rectangle {
                anchors.centerIn: parent
                width: island.amount<0 ? 382 : 324; height: 58
                radius: 29
                opacity: island.open ? 1 : 0
                scale: island.open ? 1 : 0.81
                gradient: Gradient {
                    GradientStop { position:0; color:"#fb1b3049" }
                    GradientStop { position:.45; color:"#f60c182a" }
                    GradientStop { position:1; color:"#fb0a1322" }
                }
                border.color: "#587fb4d5"
                Behavior on width {NumberAnimation{duration:195;easing.type:Easing.OutCubic}}
                Behavior on opacity { NumberAnimation { duration:155 } }
                Behavior on scale { NumberAnimation { duration:205; easing.type:Easing.OutCubic } }
                Rectangle {x: 11; y: 10; width:38; height:38; radius:19; color:"#243c58"
                    NovaSymbol { anchors.centerIn:parent; width:21;height:21;source:island.glyph;color:"#94deff" }
                }
                Text {
                    x:61; y:9; height:22; width:parent.width-(island.amount>=0 ? 140 : 85)
                    elide: Text.ElideRight; textFormat:Text.PlainText
                    verticalAlignment:Text.AlignVCenter
                    text:island.title; font.pixelSize:14;font.weight:Font.DemiBold;color:"#f4faff"
                }
                Text {
                    x:61;y:30;width:parent.width-85; height:18
                    text:island.subtitle;visible:island.amount<0
                    elide:Text.ElideRight;textFormat:Text.PlainText;color:"#adc5e0";font.pixelSize:12
                }
                Text {
                    visible:island.amount>=0
                    anchors.right:parent.right;anchors.rightMargin:22;y:10;height:22
                    text:island.amount+"%";color:"#a2e8ff";font.pixelSize:14;font.weight:Font.Medium
                }
                Rectangle {
                    visible:island.amount>=0;x:61;y:37;height:5;radius:2.5
                    width:parent.width-84; color:"#314357"
                    Rectangle {
                        width:parent.width*Math.min(1,Math.max(0,island.amount/100));height:5;radius:2.5
                        color:island.amount>100 ? "#ffc28f":"#85dbff"
                        Behavior on width {NumberAnimation{ duration:85 }}
                    }
                }
            }
        }
    }
}
