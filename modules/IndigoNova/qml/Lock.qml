import QtQuick

// Wallpaper only. KDE owns input, authentication, user switching and screen locking.
Item {
    id: sky
    property var configuration
    property string pluginName
    property date now: new Date()
    property url art: Qt.resolvedUrl("Indigo.png")
    clip:true
    Timer {interval:1000;repeat:true;running:sky.visible
        onTriggered:{const n=new Date();if(n.getMinutes()!==sky.now.getMinutes() || n.getHours()!==sky.now.getHours()) sky.now=n}
    }
    Rectangle {anchors.fill:parent;color:"#070d20"}
    Item {
        id:scene
        anchors.centerIn:parent
        width:Math.max(sky.width,sky.height*1672/941)
        height:width*941/1672
        scale:1
        NumberAnimation on scale {from:1.04;to:1;duration:1100;easing.type:Easing.OutCubic}
        Image {anchors.fill:parent;source:sky.art;fillMode:Image.Stretch; smooth:true}
        Item {
            id:dial
            width:Math.min(sky.width*.68,scene.width*.54)
            height:Math.min(sky.height*.36,scene.height*.36)
            x:(scene.width-width)*.5
            y:(scene.height-sky.height)*.5+sky.height*.078
            Text {
                anchors.horizontalCenter:parent.horizontalCenter
                text:sky.now.toLocaleDateString(Qt.locale(),"dddd, d MMMM")
                font.pixelSize:Math.max(14,Math.round(dial.height*.086))
                font.weight:Font.Medium; color:"#c9e6f4ff";textFormat:Text.PlainText
            }
            Text {
                anchors.horizontalCenter:parent.horizontalCenter
                y:parent.height*.02;width:dial.width;height:dial.height
                horizontalAlignment:Text.AlignHCenter;verticalAlignment:Text.AlignVCenter
                fontSizeMode:Text.Fit;minimumPixelSize:26
                text:Qt.formatTime(sky.now,"HH:mm")
                font.family:"Noto Sans";font.weight:Font.Light
                font.pixelSize:Math.round(dial.height*.92)
                font.letterSpacing:-Math.min(13,dial.height*.042)
                font.features: ({"tnum":1})
                color:"#ade0f1ff";style:Text.Raised;styleColor:"#6690b5ff"
            }
        }
        // The foreground follows the crest of the same wallpaper in source coordinates.
        Canvas {
            id:crest
            anchors.fill:parent
            onPaint:{
                if(!isImageLoaded(sky.art.toString())) return
                const ctx=getContext("2d");ctx.reset();ctx.save()
                ctx.scale(width/1672,height/941)
                ctx.beginPath();ctx.moveTo(0,766)
                ctx.bezierCurveTo(206,650,397,686,650,615)
                ctx.bezierCurveTo(787,578,890,521,981,437)
                ctx.bezierCurveTo(1104,325,1169,180,1365,88)
                ctx.bezierCurveTo(1489,29,1572,23,1672,22)
                ctx.lineTo(1672,941);ctx.lineTo(0,941);ctx.closePath();ctx.clip()
                ctx.drawImage(sky.art.toString(),0,0,1672,941);ctx.restore()
            }
            Component.onCompleted:loadImage(sky.art.toString())
            onImageLoaded:requestPaint()
        }
    }
}
