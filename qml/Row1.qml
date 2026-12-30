import QtQuick

// Fila de lista: logo, dos líneas y botones a la derecha.
Rectangle {
    id: root
    property var icons: []
    property string name: ""
    property string detail: ""
    property string tag: ""
    property bool showIcon: true
    property bool link: false
    signal opened()
    default property alias actions: buttons.data
    width: parent ? parent.cell || parent.width : 0       // dentro de Cells, el ancho de la columna
    implicitHeight: 64
    radius: Theme.radius
    color: hover.hovered && link ? Theme.cardHover : Theme.card
    border.width: Theme.mac ? 0 : 1
    border.color: Theme.line
    HoverHandler { id: hover; cursorShape: root.link ? Qt.PointingHandCursor : Qt.ArrowCursor }
    TapHandler { enabled: root.link; onTapped: root.opened() }
    AppIcon { visible: root.showIcon; size: 40; anchors.left: parent.left; anchors.leftMargin: 14; anchors.verticalCenter: parent.verticalCenter; icons: root.icons; name: root.name }
    Column {
        readonly property int start: root.showIcon ? 68 : 18
        anchors.left: parent.left; anchors.leftMargin: start
        width: root.width - start - buttons.width - 30
        anchors.verticalCenter: parent.verticalCenter
        spacing: 2
        Row {
            spacing: 8
            width: parent.width
            T { id: label; text: root.name; font.weight: Font.DemiBold; width: Math.min(implicitWidth, Math.max(60, parent.width - (chip.visible ? chip.width + 8 : 0))) }
            Chip { id: chip; text: root.tag; visible: root.tag !== "" && parent.width > width + 60 }
        }
        T { text: root.detail.replace(/\s+/g, " "); soft: true; font.pixelSize: 12; width: parent.width }
    }
    Row { id: buttons; spacing: 8; anchors.right: parent.right; anchors.rightMargin: 14; anchors.verticalCenter: parent.verticalCenter }
}
