import QtQuick

// Interruptor que refleja un valor externo: no cambia hasta que la acción se confirma.
Item {
    id: root
    property bool checked: false
    property string label: ""
    signal toggled(bool on)
    implicitWidth: 44
    implicitHeight: 24
    opacity: enabled ? 1 : 0.4
    activeFocusOnTab: enabled
    Accessible.role: Accessible.CheckBox
    Accessible.name: label
    Accessible.checked: checked
    Keys.onSpacePressed: toggled(!checked)
    Rectangle {
        anchors.fill: parent
        radius: 12
        color: root.checked ? (Theme.mac && !Theme.cat ? "#30b455" : Theme.accent) : Theme.mac ? Theme.off : "transparent"
        border.width: root.activeFocus ? 2 : (Theme.mac || root.checked ? 0 : 1)
        border.color: root.activeFocus ? Theme.text : Theme.soft
        Rectangle {
            width: Theme.mac ? 20 : 14; height: width; radius: width / 2
            anchors.verticalCenter: parent.verticalCenter
            x: root.checked !== Theme.rtl ? parent.width - width - (Theme.mac ? 2 : 5) : (Theme.mac ? 2 : 5)
            color: Theme.mac ? "white" : root.checked ? Theme.accentInk : Theme.soft
            Behavior on x { NumberAnimation { duration: 120 } }
        }
    }
    TapHandler { onTapped: root.toggled(!root.checked) }
    HoverHandler { cursorShape: Qt.PointingHandCursor }
}
