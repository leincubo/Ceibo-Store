import QtQuick

Column {
    property string title: ""
    default property alias content: inner.data
    width: parent ? parent.width : 0
    spacing: 12
    T { text: parent.title; font.pixelSize: 19; font.weight: Font.DemiBold; visible: text; width: parent.width }
    Column { id: inner; width: parent.width; spacing: 10 }
}
