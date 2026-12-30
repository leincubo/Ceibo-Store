import QtQuick
import QtQuick.Controls.Basic

TextField {
    id: root
    property string glyph: ""
    implicitHeight: 36
    leftPadding: glyph && !Theme.rtl ? 38 : 13
    rightPadding: glyph && Theme.rtl ? 38 : 13
    horizontalAlignment: TextInput.AlignLeft
    color: Theme.text
    placeholderTextColor: Theme.soft
    font.family: Theme.font
    font.pixelSize: 14
    selectByMouse: true
    selectionColor: Theme.accent
    selectedTextColor: Theme.accentInk
    background: Rectangle {
        radius: Theme.mac ? 9 : 4
        color: Theme.field
        border.width: root.activeFocus ? 2 : (Theme.mac ? 0 : 1)
        border.color: root.activeFocus ? Theme.accent : Theme.line
        Glyph { visible: root.glyph; name: root.glyph; size: 17; color: Theme.soft; anchors.left: parent.left; anchors.leftMargin: 12; anchors.verticalCenter: parent.verticalCenter }
    }
}
