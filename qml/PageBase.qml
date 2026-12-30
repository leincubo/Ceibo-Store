import QtQuick
import QtQuick.Controls.Basic

Flickable {
    id: root
    property string title: ""
    property string subtitle: ""
    property alias actions: actionRow.data
    default property alias content: body.data
    property int maxWidth: 1280
    readonly property int inner: Math.min(width - Theme.pad * 2, maxWidth)
    contentWidth: width
    contentHeight: column.height + Theme.pad * 2
    boundsBehavior: Flickable.StopAtBounds
    clip: true
    ScrollBar.vertical: ScrollBar { }
    Column {
        id: column
        anchors.left: parent.left; anchors.leftMargin: Theme.pad
        y: Theme.pad - 8
        width: root.inner
        spacing: 22
        Item {
            visible: root.title !== ""
            width: parent.width
            height: heading.height
            Column {
                id: heading
                anchors.left: parent.left
                width: parent.width - actionRow.width - 16
                spacing: 4
                T { text: root.title; font.pixelSize: Theme.title; font.weight: Theme.mac ? Font.Bold : Font.DemiBold; width: parent.width }
                T { anchors.left: parent.left; visible: text; text: root.subtitle; soft: true; width: Math.min(parent.width, 720); wrapMode: Text.WordWrap }
            }
            Row { id: actionRow; spacing: 8; anchors.right: parent.right; y: 4 }
        }
        Column { id: body; width: parent.width; spacing: 22 }
    }
}
