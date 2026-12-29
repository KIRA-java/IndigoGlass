import QtQuick
import QtQuick.Controls as QQ
import org.kde.plasma.private.volume as Audio
import org.kde.plasma.private.mpris as Mpris
import org.kde.plasma.private.brightnesscontrolplugin as Light
import org.kde.bluezqt as BT
import org.kde.plasma.workspace.dbus as Bus
import org.kde.kcmutils as KCM

Item {
    id: hub
    implicitWidth: 384
    implicitHeight: content.implicitHeight
    readonly property var sink: Audio.PreferredDevice.sink
    readonly property int volume: sink ? Math.round(sink.volume*100/Audio.PulseAudio.NormalVolume) : 0
    readonly property var player: music.currentPlayer
    readonly property bool playing: player?.playbackStatus === Mpris.PlaybackStatus.Playing
    readonly property bool blue: BT.Manager.bluetoothOperational
    readonly property bool btAdapter: BT.Manager.adapters.length>0
    readonly property bool warm: !!night.properties.enabled && !night.properties.inhibited && !!night.properties.running
    property bool outputsOpen: false
    function settings(page) {KCM.KCMLauncher.openSystemSettings(page)}
    function bluetooth() {
        if (!btAdapter) return
        if(blue) BT.Manager.bluetoothBlocked=true
        else {
            BT.Manager.bluetoothBlocked=false
            for(const a of BT.Manager.adapters) if(a && !a.powered) a.powered=true
        }
    }
    function volumeTo(v) {
        if(!sink) return
        sink.volume=Math.round(Math.max(0,Math.min(v,100))*Audio.PulseAudio.NormalVolume/100)
        if(v>0 && sink.muted) sink.muted=false
    }
    Light.ScreenBrightnessControl { id: monitors; isSilent:true }
    Bus.Properties {
        id:night
        busType:Bus.BusType.Session
        service:"org.kde.KWin.NightLight";path:"/org/kde/KWin/NightLight";iface:"org.kde.KWin.NightLight"
    }
    Audio.SinkModel { id: sinks }
    Audio.PulseObjectFilterModel {id: outputs;sourceModel:sinks;filterOutInactiveDevices:true;filterVirtualDevices:true}
    Mpris.Mpris2Model {id:music}
    component Copy: Text {
        font.pixelSize:13; color:"#edf6ff"; elide: Text.ElideRight; textFormat:Text.PlainText
        verticalAlignment:Text.AlignVCenter
    }
    component Card: Rectangle {
        width: hub.width; radius:18; color:"#192c4460"; border.color:"#245a7c9f"
    }
    component Action: QQ.AbstractButton {
        id: action
        property string symbol
        property bool picked:false
        property bool solid:false
        implicitWidth:36;implicitHeight:36; hoverEnabled:true
        Accessible.name:text
        background:Rectangle {radius:height/2;color: action.solid ? "#a3e6ff" : action.picked ? "#354ad4ff" : action.hovered ? "#28ffffff" : "#10ffffff"
            border.color:action.visualFocus?"#9de2ff":"transparent"}
        contentItem:Item {NovaSymbol {source:action.symbol;color: action.solid?"#0e2035":action.picked?"#94e4ff":"#e7f3ff"
            anchors.centerIn:parent; width:19;height:19}}
        opacity:enabled?1:.36
        scale:down ? .91 : 1
        Behavior on scale { NumberAnimation { duration:100 } }
        QQ.ToolTip.visible:hovered && text.length>0
        QQ.ToolTip.text:text
        QQ.ToolTip.delay:550
    }
    component Tile: QQ.AbstractButton {
        id:tile
        required property string detail
        required property string symbol
        property bool lit:false
        width:(hub.width-10)/2; height:64; hoverEnabled:true
        background: Rectangle { radius:18; color:tile.lit ? "#2843b5f2" : (tile.hovered?"#26acc8ff":"#138db1dc")
            border.color:tile.visualFocus?"#98deff":"#27597ea9" }
        contentItem:Item {
            NovaSymbol{x:12;y:20;width:23;height:23;source:tile.symbol;color:tile.lit?"#92e2ff":"#bbcadc"}
            Copy{x:47;y:12;height:20;width:parent.width-53;text:tile.text;font.weight:Font.Medium}
            Copy{x:47;y:32;height:18;width:parent.width-53;text:tile.detail;color:"#a9bfd5";font.pixelSize:12}
        }
        opacity:enabled?1:.54
    }
    component Adjust: Item {
        id:line
        property string symbol
        property string label
        property string monitor: ""
        property int amount
        property bool muted:false
        signal press()
        signal change(int percent)
        width:hub.width-24; height: monitor ? 56 : 48
        Copy { visible:!!line.monitor; x:52; y:1; height:18;width:parent.width-110
            text:line.monitor; font.pixelSize:11; color:"#b3cae4" }
        Action {y:(parent.height-height)/2; symbol:line.symbol;text:line.label; picked:!line.muted;onClicked:line.press()}
        QQ.Slider {
            id: slider
            x:46;y:line.monitor?15:4;width:parent.width-99;height:40
            from:0;to:100;stepSize:1;value:line.amount
            Accessible.name:line.label
            onMoved:line.change(Math.round(value))
            background:Rectangle{
                x:slider.leftPadding; y:(slider.height-height)/2
                width:slider.availableWidth; height:9; radius:4.5; color:"#424e667d"
                Rectangle {width:parent.width*slider.visualPosition; height:parent.height;radius:height/2;color:line.muted?"#8097a8":"#8adaff"}
            }
            handle:Rectangle{x:slider.leftPadding+slider.visualPosition*(slider.availableWidth-width);y:(slider.height-height)/2
                width:17;height:17;radius:9;color:"#f2faff";border.color:slider.visualFocus?"#50acff":"#b9d1de" }
        }
        Copy{anchors.right:parent.right;width:50; height:parent.height;horizontalAlignment:Text.AlignRight;text:line.amount+"%";color:"#bdd2eb"}
    }
    Column {
        id:content
        width:parent.width;spacing:10
        Item {width:parent.width; height:40
            Copy {x:4; height:40; width:parent.width-60; text:"Управление";font.pixelSize:20;font.weight:Font.DemiBold}
            Action {anchors.right:parent.right;symbol:"configure";text:"Параметры системы"; onClicked:hub.settings("kcm_landingpage")}
        }
        Row {
            spacing:10
            Tile {text:"Bluetooth";symbol:"preferences-system-bluetooth"; lit:hub.blue;enabled:hub.btAdapter
                detail:!hub.btAdapter?"Нет адаптера":hub.blue?"Включён":"Выключен"
                onClicked:hub.bluetooth()
            }
            Tile { text:"Ночной цвет";symbol:"weather-clear-night"; lit:hub.warm
                detail:!night.properties.enabled ? "Настроить" : night.properties.inhibited?"На паузе":hub.warm?String(night.properties.currentTemperature)+" K":"По расписанию"
                onClicked: {
                    if(!night.properties.enabled || (night.properties.inhibited && !Light.NightLightInhibitor.inhibited))
                        hub.settings("kcm_nightlight")
                    else Light.NightLightInhibitor.toggleInhibition()
                }
                onPressAndHold:hub.settings("kcm_nightlight")
            }
        }
        Card {
            height:adjustments.implicitHeight+12
            Column {
                id:adjustments;x:12;y:6
                Adjust {
                    symbol:hub.sink?.muted?"audio-volume-muted":"audio-volume-high";label:"Звук"
                    amount:hub.volume;enabled:!!hub.sink;muted:hub.sink?.muted ?? false
                    onPress: if(hub.sink) hub.sink.muted=!hub.sink.muted
                    onChange: percent=>hub.volumeTo(percent)
                }
                Repeater {
                    id:screens
                    model:monitors.displays
                    delegate:Adjust {
                        required property string displayName
                        required property var model
                        required property int brightness
                        required property int maxBrightness
                        symbol:"video-display-brightness";amount:maxBrightness?Math.round(brightness*100/maxBrightness):0
                        monitor: screens.count>1 ? (model.label || displayName) : ""
                        label:"Яркость · "+(model.label || displayName)
                        onPress: hub.settings("kcm_kscreen")
                        onChange: percent=>monitors.setBrightness(displayName, Math.round(maxBrightness*Math.max(1,percent)/100))
                    }
                }
                QQ.AbstractButton{
                    width:hub.width-24; height:39;visible:screens.count===0
                    text:"Яркость недоступна · Настройки экрана"
                    contentItem:Copy{text:parent.text; horizontalAlignment:Text.AlignHCenter;color:"#adcde2"}
                    onClicked:hub.settings("kcm_kscreen")
                }
                Rectangle {width:hub.width-24;height:1;color:"#245d8ab1"}
                QQ.AbstractButton {
                    id:outHeader
                    width:hub.width-24;height:44
                    text:hub.sink?.description || "Настройки звука"
                    onClicked: if(devices.count) hub.outputsOpen=!hub.outputsOpen; else hub.settings("kcm_pulseaudio")
                    onPressAndHold:hub.settings("kcm_pulseaudio")
                    contentItem:Item{
                        NovaSymbol {x:7;y:12;width:19;height:19;source:"audio-headphones";color:"#a3dbfb"}
                        Copy {x:39;width:parent.width-72;height:44;text:outHeader.text}
                        NovaSymbol {anchors.right:parent.right;y:13;width:17;height:17;source:hub.outputsOpen?"go-up":"go-down"}
                    }
                }
                Repeater {
                    id:devices;model:outputs
                    delegate:QQ.AbstractButton {
                        id:device
                        required property var model
                        readonly property var endpoint:model.PulseObject
                        visible:hub.outputsOpen; width:hub.width-24; height:37
                        text:endpoint?.description || ""
                        onClicked: if(endpoint) {endpoint.default=true;hub.outputsOpen=false}
                        background:Rectangle{radius:10;color:device.endpoint?.default?"#222ac9ff":device.hovered?"#19ffffff":"transparent"}
                        contentItem:Copy{leftPadding:12; text:(device.endpoint?.default?"✓   ":"")+device.text}
                    }
                }
            }
        }
        Card {
            height:94
            NovaSymbol{x:13;y:14;width:28;height:28;source:"audio-x-generic";color:"#b8b8ff"}
            Copy{x:52;y:8;height:21;width:parent.width-70;text:hub.player?.track || hub.player?.identity || "Ничего не играет";font.weight:Font.Medium}
            Copy{x:52;y:28;height:17;width:parent.width-70;text:hub.player?.artist || hub.player?.identity || "Открой плеер или видео";color:"#9db3c9";font.pixelSize:12}
            Row {
                anchors.horizontalCenter:parent.horizontalCenter;y:49;spacing:20
                Action {text:"Предыдущий";symbol:"media-skip-backward"; enabled:!!hub.player?.canGoPrevious;onClicked:hub.player.Previous()}
                Action {text:hub.playing?"Пауза":"Играть";symbol:hub.playing?"media-playback-pause":"media-playback-start";solid:true
                    enabled:hub.playing ? !!hub.player?.canPause : !!hub.player?.canPlay
                    onClicked: if(hub.playing) hub.player.Pause(); else hub.player.Play()
                }
                Action {text:"Следующий";symbol:"media-skip-forward";enabled:!!hub.player?.canGoNext;onClicked:hub.player.Next()}
            }
        }
    }
}
