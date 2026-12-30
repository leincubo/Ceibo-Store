import QtQuick
import QtQuick.Controls.Basic

Button {
    id: root
    property bool primary: false
    property bool danger: false
    property bool flatLook: false
    property bool marked: false             // filtro activo
    property bool glyphLast: false          // icono después del texto
    property string glyph: ""
    readonly property color ink: !enabled ? Theme.soft : primary ? Theme.accentInk : danger ? Theme.red
                                 : Theme.mac || marked ? Theme.link : Theme.text
    implicitHeight: 32
    leftPadding: text ? 16 : 8
    rightPadding: leftPadding
    topPadding: 0
    bottomPadding: 0
    font.family: Theme.font
    font.pixelSize: 13
    font.weight: Theme.mac || primary ? Font.DemiBold : Font.Normal
    HoverHandler { cursorShape: Qt.PointingHandCursor }
    contentItem: Row {
        layoutDirection: root.glyphLast ? Qt.RightToLeft : Qt.LeftToRight
        spacing: 7
        Glyph { visible: root.glyph; name: root.glyph; size: 16; color: root.ink; anchors.verticalCenter: parent.verticalCenter }
        T { visible: root.text; text: root.text; color: root.ink; font: root.font; anchors.verticalCenter: parent.verticalCenter }
    }
    background: Rectangle {
        radius: Theme.control
        color: root.primary && root.enabled ? Theme.accent : root.flatLook ? (root.hovered ? Theme.accentSoft : "transparent")
               : root.marked ? Theme.accentSoft : Theme.button
        opacity: !root.enabled ? 0.6 : root.down ? 0.7 : root.hovered && !root.flatLook ? 0.88 : 1
        border.width: root.activeFocus && root.visualFocus ? 2 : (Theme.mac || root.primary || root.flatLook ? 0 : 1)
        border.color: root.activeFocus && root.visualFocus ? Theme.text : Theme.line
    }
}
