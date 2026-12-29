import QtQuick
import QtQuick.Window

// Touch only the icon container. All input, audio badges and task logic stay with Plasma.
Item {
    id: motion
    property var hooks: []
    property bool warm: false
    readonly property int hooked: hooks.length
    Component {
        id: factory
        QtObject {
            id: hook
            property Item button
            property Item box
            readonly property bool over: button ? !!button.highlighted : false
            readonly property bool starting: button && button.model ? !!button.model.IsStartup : false
            readonly property bool launcher: button ? button.state === "launcher" : false
            property real magnification: over ? 1.13 : 1
            property real spring: 1
            Behavior on magnification { NumberAnimation { duration: 155; easing.type: Easing.OutCubic } }
            property Binding applyScale: Binding {
                target: hook.box; property: "scale"; value: hook.magnification*hook.spring
                when: !!hook.box && !!hook.button && !hook.button.inPopup
                restoreMode: Binding.RestoreBindingOrValue
            }
            property SequentialAnimation launch: SequentialAnimation {
                NumberAnimation { target: hook; property: "spring"; to: 0.84; duration: 72; easing.type: Easing.OutQuad }
                NumberAnimation { target: hook; property: "spring"; to: 1.09; duration: 160; easing.type: Easing.OutCubic }
                NumberAnimation { target: hook; property: "spring"; to: 1; duration: 210; easing.type: Easing.OutCubic }
            }
            onStartingChanged: if (starting && launch && motion.warm) launch.restart()
            onLauncherChanged: if (!launcher && button && launch && motion.warm && !launch.running) launch.restart()
        }
    }
    function bindTask(button) {
        if (!button || button.inPopup!==false || button.tasksRoot===undefined) return
        if (hooks.some(o=>o.box && o.button===button)) return
        const els=button.children
        for(let i=0;i<els.length;i++){
            const b=els[i]
            if(typeof b.adjustMargin==="function" && b.scale===1) {
                const h=factory.createObject(motion, {box:b,button:button})
                if(h){hooks=hooks.concat([h]);if(warm && !h.launcher) h.launch.start()}
                if(button.parent) track(button.parent)
                return
            }
        }
    }
    property var groups: []
    function track(list) {
        if(groups.indexOf(list)!==-1) return
        groups=groups.filter(g=>!!g).concat([list])
        list.childrenChanged.connect(schedule)
    }
    function schedule(){ refresh.restart() }
    function scan(){
        const win=motion.Window.window
        if(!win || !win.contentItem) return
        const keep=[]
        for(const h of hooks) {
            if(h && h.button && h.box) keep.push(h)
            else if(h) h.destroy()
        }
        hooks=keep
        let todo=[win.contentItem], limit=4200
        while(todo.length && --limit>0){
            let t=todo.pop()
            if(!t || t===motion) continue
            if (t.tasksRoot!==undefined && t.inPopup!==undefined) { bindTask(t);continue }
            const c=t.children
            if(c) for(let j=c.length-1;j>=0;j--) todo.push(c[j])
        }
    }
    Timer { id:refresh; interval:120; onTriggered:motion.scan() }
    Timer { interval: 1500; running: true; onTriggered: { motion.scan();motion.warm=true } }
    Timer { interval: 7500; running: !motion.hooked; repeat:true; onTriggered:motion.scan() }
    Component.onCompleted:schedule()
    Component.onDestruction: { for(const list of groups) if(list) list.childrenChanged.disconnect(schedule) }
}
