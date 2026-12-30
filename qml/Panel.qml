import QtQuick

Rectangle {
    default property alias content: inner.data
    property int gap: 12
    property int margin: 20
    width: parent ? parent.width : 0
    implicitHeight: inner.height + margin * 2
    radius: Theme.radius
    color: Theme.card
    border.width: Theme.mac ? 0 : 1
    border.color: Theme.line
    Column { id: inner; anchors.horizontalCenter: parent.horizontalCenter; y: parent.margin; width: parent.width - parent.margin * 2; spacing: parent.gap }
}
