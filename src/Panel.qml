import QtQuick
import QtQuick.Controls as QQ
import QtQuick.Window
Window {
    id: win
    visible: true
    title: "Indigo Glass"
    width: 650; height: 548
    minimumWidth: width; minimumHeight: height
    maximumWidth: width; maximumHeight: height
    color: "#0b1321"
    property int level: __VALUE__
    property bool installed: __READY__
    property bool asking: false
    function send(act) {
        console.log("INDIGO_ACTION="+act)
        Qt.quit()
    }
    component Label: Text {
        color:"#edf5ff";font.pixelSize:14;verticalAlignment:Text.AlignVCenter
        textFormat:Text.PlainText
    }
    component Button: QQ.AbstractButton {
        id: b
        property bool main:false
        property bool warning:false
        implicitWidth:120; implicitHeight:40;hoverEnabled:true
        background:Rectangle{
            radius:12
            color:b.main?(b.hovered?"#b5ebff":"#91dafe"):(b.hovered?"#293f59":"#162438")
            border.color:b.visualFocus?"#faffff":b.main?"#7ed0fa":"#29415b"
        }
        contentItem:Label{
            horizontalAlignment:Text.AlignHCenter;font.weight:Font.Medium
            color:b.main?"#091b32":b.warning?"#ffbbaa":"#d8eaff"
            text:b.text
        }
        scale:down ? 0.975 : 1
        opacity:enabled?1:.45
    }
    Rectangle {
        color:"#0b1321"
        anchors.fill:parent
        Label {x:30;y:19;text:"INDIGO   /   GLASS";font.letterSpacing:2.3;color:"#85dafa";font.pixelSize:12;font.weight:Font.DemiBold}
        Label {x:30;y:40;text:"Параметры системы";font.pixelSize:24;font.weight:Font.DemiBold}
        Label {anchors.right:parent.right;anchors.rightMargin:30;y:47;font.pixelSize:13;color:"#a2b9d1";text:win.installed?"Профиль применён":"Предпросмотр"}
        Rectangle{
            id:stage;x:30;y:91;width:590;height:225;color:"#091426"
            Image {source:"Indigo.png";anchors.fill:parent;fillMode:Image.PreserveAspectCrop;clip:true}
            Rectangle{anchors.fill:parent;color:"#25021325"}
            Rectangle {
                x:36;y:24;width:518;height:178;radius:17;color:"#4b031321"
            }
            Item {
                x:36;y:22;width:518;height:178
                layer.enabled:true
                opacity:win.level/100
                Rectangle{anchors.fill:parent;radius:16;color:"#0d1a2c";border.color:"#688ab1"}
                Rectangle{x:1;y:31;width:138;height:145;bottomLeftRadius:15;color:"#091423"}
                Rectangle{x:1;y:31;width:517;height:1;color:"#243849"}
                Rectangle{x:139;y:32;width:1;height:145;color:"#293a50"}
                Label{anchors.horizontalCenter:parent.horizontalCenter;y:5;height:19;text:"Параметры системы";font.pixelSize:12}
                Label{x:485;y:4;text:"×";font.pixelSize:18}
                Label{x:15;y:45;text:"Настройки";color:"#b2c7df";font.pixelSize:12}
                Rectangle{x:7;y:71;width:125;height:29;radius:8;color:"#265782"}
                Label{x:15;y:71;height:29;text:"Цвета и темы";font.pixelSize:13}
                Label{x:15;y:111;text:"Экран";font.pixelSize:13}
                Label{x:15;y:141;text:"Уведомления";font.pixelSize:13}
                Label{x:158;y:45;text:"Оформление";font.pixelSize:16;font.weight:Font.DemiBold}
                Label{x:159;y:85;text:"Цветовая схема";font.pixelSize:13}
                Rectangle{x:317;y:77;width:180;height:32;radius:9;color:"#1c2f46";border.color:"#405574"
                    Label{x:12;height:parent.height;text:"Indigo Glass";font.pixelSize:13}
                    Rectangle{x:149;y:9;width:14;height:14;radius:7;color:"#81cff9"}
                }
                Label{x:159;y:130;text:"Акцент";font.pixelSize:13}
                Row{x:317;y:128;spacing:11;Repeater{model:["#89dfff","#969cff","#ca9ffa","#63dccf","#eea587"]
                    Rectangle{width:20;height:20;radius:10;color:modelData;border.color:index===0?"white":"transparent";border.width:2}}}
            }
        }
        Label{x:30;y:337;text:"Непрозрачность окна";font.weight:Font.DemiBold;font.pixelSize:16}
        Label{x:514;y:330;width:106;text:win.level+"%";horizontalAlignment:Text.AlignRight;font.pixelSize:24;font.weight:Font.Medium;color:"#9cdfff"}
        QQ.Slider {
            id:slider;x:25;y:362;width:600;height:43;from:78;to:96;stepSize:1;value:win.level
            Accessible.name:"Непрозрачность окна"
            onMoved:win.level=Math.round(value)
            background:Rectangle{
                x:slider.leftPadding;y:(slider.height-height)/2;width:slider.availableWidth;height:7
                radius:4;color:"#263853"
                Rectangle{width:parent.width*slider.visualPosition;height:7;radius:4;color:"#87cafa"}
            }
            handle:Rectangle{x:slider.leftPadding+slider.visualPosition*(slider.availableWidth-width);y:(slider.height-height)/2;width:19;height:19;radius:10;color:"#edfaff";border.color:"#8bdbff"}
        }
        Label{x:30;y:403;color:"#a4bcd5";font.pixelSize:12;text:"Прозрачнее"}
        Label{x:225;y:403;width:200;color:"#88cdf7";font.pixelSize:12;text:"По умолчанию 86%";horizontalAlignment:Text.AlignHCenter
            MouseArea{anchors.fill:parent;cursorShape:Qt.PointingHandCursor;onClicked:win.level=86}}
        Label{anchors.right:parent.right;anchors.rightMargin:30;y:403;color:"#a4bcd5";font.pixelSize:12;text:"Плотнее"}
        Label{x:30;y:439;color:"#b5cadc";font.pixelSize:13;text:win.asking?"Вернуть прежний вид настроек? Остальные модули сохранятся.":"Пример на обоях Indigo. Прозрачность затронет фон, текст и значки."}
        Row{
            x:30;y:478;spacing:10;visible:!win.asking
            Button{width:113;text:"Проверка";onClicked:win.send("status")}
            Button{width:123;text:"Экспорт";enabled:win.installed;onClicked:win.send("export")}
            Button{width:111;text:"Откат";enabled:win.installed;onClicked:win.asking=true}
            Item{width:43;height:1}
            Button{width:160;text:"Применить";main:true;onClicked:win.send("set-"+win.level)}
        }
        Row{x:298;y:478;spacing:12;visible:win.asking
            Button{width:144;text:"Отмена";onClicked:win.asking=false}
            Button{width:166;text:"Вернуть";warning:true;onClicked:win.send("undo")}}
    }
}
