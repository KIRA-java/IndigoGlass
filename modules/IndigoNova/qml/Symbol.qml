import QtQuick
import QtQuick.Shapes

// Draw at the current device scale. The small set stays consistent with any system icon pack.
Item {
    id: icon
    property string source
    property color color: "#ccdef3"
    readonly property bool solid: source.indexOf("media-")===0
    readonly property string drawing: {
        switch(source) {
        case "configure":return "M4 6H14 M18 6H20 M4 12H6 M10 12H20 M4 18H14 M18 18H20 M14 6A2 2 0 1 0 18 6A2 2 0 1 0 14 6 M6 12A2 2 0 1 0 10 12A2 2 0 1 0 6 12 M14 18A2 2 0 1 0 18 18A2 2 0 1 0 14 18"
        case "preferences-system-bluetooth":return "M10 12A2 2 0 1 0 14 12A2 2 0 1 0 10 12 M8 8Q4 12 8 16 M16 8Q20 12 16 16 M5 5Q-1 12 5 19 M19 5Q25 12 19 19"
        case "weather-clear-night":return "M19.9 14.6A8.4 8.4 0 0 1 9.4 4.1A8.6 8.6 0 1 0 19.9 14.6Z M17 3.5V8.5 M14.5 6H19.5"
        case "video-display-brightness":return "M7.5 12 A4.5 4.5 0 1 0 16.5 12 A4.5 4.5 0 1 0 7.5 12 M12 2V4 M12 20V22 M2 12H4 M20 12H22 M5 5L6.35 6.35 M17.65 17.65L19 19 M5 19L6.35 17.65 M17.65 6.35L19 5"
        case "audio-volume-high":return "M3 9H7L12 5V19L7 15H3Z M15.5 9Q18.4 12 15.5 15 M18.5 6Q24 12 18.5 18"
        case "audio-volume-muted":return "M3 9H7L12 5V19L7 15H3Z M16 9.5L21 14.5 M21 9.5L16 14.5"
        case "audio-headphones":return "M3 15V12A9 9 0 0 1 21 12V15 M3 14Q3 12.5 5 12.5H7V20H6Q3 20 3 17Z M21 14Q21 12.5 19 12.5H17V20H18Q21 20 21 17Z"
        case "drive-removable-media":return "M3 14L6 5H18L21 14V19H3Z M3 14H21 M16 16.5H17"
        case "go-down":return "M5 9L12 16L19 9"
        case "go-up":return "M5 15L12 8L19 15"
        case "media-skip-backward":return "M19 5L9 12L19 19Z M5 5H6V19H5Z"
        case "media-skip-forward":return "M5 5L15 12L5 19Z M18 5H19V19H18Z"
        case "media-playback-pause":return "M7 5H9.4V19H7Z M14.6 5H17V19H14.6Z"
        case "media-playback-start":return "M7.2 4.6L19.6 12L7.2 19.4Z"
        default:return "M9 17V6L19 4V15 M9 17A3 2.5 0 1 1 3 17A3 2.5 0 1 1 9 17 M19 15A3 2.5 0 1 1 13 15A3 2.5 0 1 1 19 15"
        }
    }
    Shape {
        anchors.centerIn:parent;width:24;height:24;scale:Math.min(icon.width,icon.height)/24
        preferredRendererType: Shape.CurveRenderer
        ShapePath {
            strokeWidth:1.75; strokeColor:icon.color; fillColor:icon.solid ? icon.color : "transparent"
            capStyle:ShapePath.RoundCap;joinStyle:ShapePath.RoundJoin
            PathSvg {path:icon.drawing}
        }
    }
}
