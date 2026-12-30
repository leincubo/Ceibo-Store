import QtQuick
import QtQuick.Controls.Basic

Popup {
    id: root
    property string title: ""
    property string glyph: ""
    property alias buttons: row.data
    default property alias content: body.data
    parent: Overlay.overlay
    anchors.centerIn: parent
    modal: true
    focus: true
    padding: 24
    scale: Theme.zoom
    transformOrigin: Popup.TopLeft      // Qt centra contando ya el aumento
    width: Math.min(parent ? parent.width - 48 : 500, 500)
    Overlay.modal: Rectangle { color: "#80000000" }
    background: Rectangle { radius: Theme.mac ? 16 : 8; color: Theme.popup; border.width: 1; border.color: Theme.line }
    contentItem: Column {
        LayoutMirroring.enabled: Theme.rtl
        LayoutMirroring.childrenInherit: true
        spacing: 16
        Row {
            spacing: 10
            width: parent.width
            Glyph { visible: root.glyph; name: root.glyph; size: 24; color: Theme.amber; anchors.verticalCenter: parent.verticalCenter }
            T { text: root.title; font.pixelSize: 19; font.weight: Font.DemiBold; wrapMode: Text.WordWrap; width: parent.width - (root.glyph ? 34 : 0) }
        }
        Column { id: body; width: parent.width; spacing: 12 }
        Row { id: row; spacing: 8; anchors.right: parent.right }
    }
}
