import QtQuick
import QtQuick.Dialogs

Rectangle {
    id: root
    property string text: ""
    property var filters: []
    signal picked(string url)
    width: parent ? parent.width : 0
    height: 190
    radius: Theme.radius
    color: drop.containsDrag ? Theme.accentSoft : Theme.card
    border.width: drop.containsDrag ? 2 : 1
    border.color: drop.containsDrag ? Theme.accent : Theme.line
    Column {
        anchors.centerIn: parent
        spacing: 14
        Glyph { name: "file"; size: 40; color: Theme.accent; anchors.horizontalCenter: parent.horizontalCenter }
        T { text: root.text; anchors.horizontalCenter: parent.horizontalCenter }
        Btn { text: Theme.t("Elegir archivo"); primary: true; anchors.horizontalCenter: parent.horizontalCenter; onClicked: dialog.open() }
    }
    DropArea { id: drop; anchors.fill: parent; onDropped: (e) => { if (e.hasUrls) root.picked(e.urls[0].toString()) } }
    FileDialog { id: dialog; nameFilters: root.filters; onAccepted: root.picked(selectedFile.toString()) }
}
