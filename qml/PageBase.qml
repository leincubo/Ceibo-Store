import QtQuick
import QtQuick.Controls.Basic

Flickable {
    id: root
    property string title: ""
    property string subtitle: ""
    property alias actions: actionRow.data
    default property alias content: body.data
    // Las listas usan todo el ancho; los formularios y las fichas van centrados y crecen con la ventana.
    property bool centered: false
    property int minWidth: 860
    property int maxWidth: 1800
    readonly property int inner: centered ? Math.min(width - Theme.pad * 2, Math.max(minWidth, Math.min(maxWidth, width * 0.6))) : width - Theme.pad * 2
    readonly property int offset: Math.max(0, Math.floor((width - inner) / 2) - Theme.pad)
    contentWidth: width
    contentHeight: column.height + Theme.pad * 2
    boundsBehavior: Flickable.StopAtBounds
    clip: true
    ScrollBar.vertical: ScrollBar { }
    Column {
        id: column
        anchors.left: parent.left; anchors.leftMargin: Theme.pad + root.offset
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
