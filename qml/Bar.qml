import QtQuick

Rectangle {
    id: root
    property real value: -1
    implicitHeight: 4
    radius: 2
    color: Theme.line
    clip: true
    transform: Scale { origin.x: root.width / 2; xScale: Theme.rtl ? -1 : 1 }
    Rectangle {
        id: fill
        height: parent.height
        radius: 2
        color: Theme.accent
        width: root.value < 0 ? parent.width * 0.3 : parent.width * Math.min(root.value, 1)
        Behavior on width { enabled: root.value >= 0; NumberAnimation { duration: 200 } }
        SequentialAnimation on x {
            running: root.value < 0 && root.visible
            loops: Animation.Infinite
            onRunningChanged: if (!running) fill.x = 0
            NumberAnimation { from: -root.width * 0.3; to: root.width; duration: 1300; easing.type: Easing.InOutQuad }
        }
    }
}
