import QtQuick
import org.kde.kwin as KWin
import org.kde.plasma.core as Core
import org.kde.kirigami as K

KWin.TabBoxSwitcher {
    id: switcher
    Instantiator {
        active: switcher.visible
        delegate: Core.Dialog {
            location: Core.Types.Floating
            visible: true
            flags: Qt.ToolTip | Qt.X11BypassWindowManagerHint
            x: Math.round(switcher.screenGeometry.x+(switcher.screenGeometry.width-width)/2)
            y: Math.round(switcher.screenGeometry.y+(switcher.screenGeometry.height-height)/2)
            mainItem: FocusScope {
                id: wrap
                focus: true
                readonly property int tile: Math.max(136,Math.min(246,Math.floor(switcher.screenGeometry.width/5.6)))
                readonly property int n: Math.max(1,Math.min(view.count,6,Math.floor(switcher.screenGeometry.width*.87/tile)))
                width: tile*n
                height: Math.max(1,Math.min(Math.ceil(view.count/n),Math.floor(switcher.screenGeometry.height*.74/view.cellHeight)))*view.cellHeight
                clip:true
                GridView {
                    id: view
                    anchors.fill:parent
                    model:switcher.model
                    currentIndex:switcher.currentIndex
                    cellWidth:wrap.tile;cellHeight:Math.round(wrap.tile*.57)+60
                    focus:true;keyNavigationWraps:true
                    highlightMoveDuration:100
                    onCurrentIndexChanged: if(currentIndex>=0)positionViewAtIndex(currentIndex,GridView.Contain)
                    Keys.onPressed: event=>{
                        if(event.key===Qt.Key_Left) moveCurrentIndexLeft()
                        else if(event.key===Qt.Key_Right) moveCurrentIndexRight()
                        else if(event.key===Qt.Key_Up) moveCurrentIndexUp()
                        else if(event.key===Qt.Key_Down) moveCurrentIndexDown()
                        else return
                        switcher.currentIndex=currentIndex;event.accepted=true
                    }
                    delegate: MouseArea {
                        id: entry
                        width:view.cellWidth; height:view.cellHeight
                        property bool chosen: GridView.isCurrentItem
                        hoverEnabled:true
                        Accessible.name: model.caption
                        Accessible.role:Accessible.ListItem
                        onClicked:switcher.model.activate(index)
                        Rectangle {
                            anchors.fill:parent;anchors.margins:4;radius:17
                            color:entry.chosen ? "#453d9ee5" : entry.containsMouse ? "#253f627e":"#25101c30"
                            border.color:entry.chosen ? "#a3d8ff":"#334c6887"
                            Behavior on color {ColorAnimation{duration:92}}
                            Item {
                                anchors {left:parent.left;right:parent.right;top:parent.top;bottom:parent.bottom;margins:12;bottomMargin:48}
                                KWin.WindowThumbnail {anchors.fill:parent;wId:windowId}
                            }
                            K.Icon {x:12;y:parent.height-36;width:24;height:24;source:model.icon}
                            Text {
                                x:45;y:parent.height-36;width:parent.width-58;height:24
                                text:model.caption;textFormat:Text.PlainText
                                elide:Text.ElideRight;font.pixelSize:13
                                verticalAlignment:Text.AlignVCenter
                                color:entry.chosen?"#ffffff":"#ccdaed"
                            }
                        }
                    }
                }
            }
        }
    }
}
