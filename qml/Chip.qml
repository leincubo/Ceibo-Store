import QtQuick

Rectangle {
    property alias text: label.text
    property color ink: Theme.soft
    implicitWidth: label.implicitWidth + 14
    implicitHeight: 19
    radius: Theme.mac ? 9 : 3
    color: Theme.chip
    T { id: label; anchors.centerIn: parent; font.pixelSize: 11; color: parent.ink }
}
