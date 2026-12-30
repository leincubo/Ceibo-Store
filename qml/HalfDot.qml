import QtQuick

// Círculo partido: a un lado el fondo del tema (claro u oscuro), al otro su color.
Item {
    id: root
    property string half: "#000000"
    property string tone: "#ffffff"
    property string label: ""
    property string caption: ""         // texto visible debajo; si está vacío, solo lo leen los lectores de pantalla
    property bool on: false
    property int size: 34
    signal chosen()
    implicitWidth: caption ? 86 : size + 10
    implicitHeight: size + 10 + (caption ? 24 : 0)
    activeFocusOnTab: true
    Keys.onReturnPressed: chosen()
    Keys.onSpacePressed: chosen()
    Accessible.role: Accessible.RadioButton
    Accessible.name: label
    Accessible.checked: on
    HoverHandler { id: hover; cursorShape: Qt.PointingHandCursor }
    TapHandler { onTapped: root.chosen() }
    Rectangle {
        id: ring
        width: root.size + 10; height: width; radius: width / 2
        anchors.horizontalCenter: parent.horizontalCenter
        color: "transparent"
        border.width: root.on || root.activeFocus ? 2 : 0
        border.color: root.activeFocus && !root.on ? Theme.text : Theme.accent
        scale: hover.hovered && !root.on ? 1.08 : 1
        Behavior on scale { NumberAnimation { duration: 90 } }
        Image {
            anchors.centerIn: parent
            width: root.size; height: width
            sourceSize: Qt.size(width * 2, height * 2)
            source: ("data:image/svg+xml;utf8,<svg xmlns='http://www.w3.org/2000/svg' viewBox='0 0 24 24'><path d='M12 1 A11 11 0 0 0 12 23 Z' fill='" + root.half
                     + "'/><path d='M12 1 A11 11 0 0 1 12 23 Z' fill='" + root.tone + "'/><circle cx='12' cy='12' r='11' fill='none' stroke='#808080' stroke-opacity='0.55'/></svg>").replace(/#/g, "%23")
        }
    }
    T { visible: text; text: root.caption; font.pixelSize: 12; font.weight: root.on ? Font.DemiBold : Font.Normal; anchors.horizontalCenter: parent.horizontalCenter; anchors.top: ring.bottom; anchors.topMargin: 5 }
}
