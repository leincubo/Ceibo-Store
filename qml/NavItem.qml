import QtQuick

// Mac: icono y texto en línea. Windows: icono con texto debajo.
Rectangle {
    id: root
    property string glyph: ""
    property string label: ""
    property string shortLabel: label
    property bool current: false
    property int badge: 0
    property int indent: 0
    property string trailing: ""
    signal chosen()
    width: parent ? parent.width : 0
    height: Theme.mac ? 32 : 58
    radius: Theme.mac ? 8 : 5
    color: current ? (Theme.mac ? Theme.accentSoft : Theme.cardHover) : hover.hovered ? Qt.rgba(0.5, 0.5, 0.5, 0.13) : "transparent"
    border.width: activeFocus ? 2 : 0
    border.color: Theme.accent
    activeFocusOnTab: true
    Accessible.role: Accessible.Button
    Accessible.name: label
    Keys.onReturnPressed: chosen()
    HoverHandler { id: hover; cursorShape: Qt.PointingHandCursor }
    TapHandler { onTapped: root.chosen() }
    readonly property color ink: current ? Theme.link : Theme.text
    Rectangle { visible: !Theme.mac && root.current; width: 3; height: 22; radius: 2; color: Theme.accent; anchors.left: parent.left; anchors.verticalCenter: parent.verticalCenter }
    Glyph { visible: root.glyph; name: root.glyph; size: Theme.mac ? 18 : 21; color: root.ink; anchors.left: parent.left; anchors.leftMargin: Theme.mac ? 10 : (parent.width - width) / 2; y: Theme.mac ? 7 : 9 }
    T {
        text: Theme.mac ? root.label : root.shortLabel
        color: Theme.mac || root.current ? root.ink : Theme.soft
        font.pixelSize: Theme.mac ? 14 : 10
        fontSizeMode: Text.HorizontalFit
        minimumPixelSize: Theme.mac ? 11 : 7
        readonly property int start: Theme.mac ? 38 + root.indent : 1
        anchors.left: parent.left; anchors.leftMargin: start
        width: parent.width - start - (Theme.mac ? 30 : 1)
        horizontalAlignment: Theme.mac ? Text.AlignLeft : Text.AlignHCenter
        y: Theme.mac ? (parent.height - height) / 2 : 36
    }
    Glyph { visible: root.trailing && Theme.mac; name: root.trailing; size: 13; color: Theme.soft; anchors.right: parent.right; anchors.rightMargin: 10; anchors.verticalCenter: parent.verticalCenter }
    Rectangle {
        visible: root.badge > 0
        width: Math.max(18, n.implicitWidth + 8); height: 17; radius: 9
        color: Theme.accent
        anchors.right: parent.right; anchors.rightMargin: Theme.mac ? 8 : 6
        y: Theme.mac ? (parent.height - height) / 2 : 3
        T { id: n; anchors.centerIn: parent; text: root.badge > 999 ? "999+" : root.badge; color: Theme.accentInk; font.pixelSize: 10; font.weight: Font.Bold }
    }
}
