import QtQuick
import QtQuick.Controls.Basic

GridView {
    id: grid
    property var arg: ({})
    property var apps: []
    function reload() { apps = ceibo.category(arg.id) }
    Component.onCompleted: reload()
    Connections { target: ceibo; function onHomeChanged() { grid.reload() } }
    readonly property int columns: Math.max(1, Math.floor((width - Theme.pad * 2 + 14) / ((Theme.mac ? 310 : 190) + 14)))
    leftMargin: Theme.pad
    rightMargin: Theme.pad - 14
    bottomMargin: Theme.pad
    clip: true
    cellWidth: Math.floor((width - Theme.pad * 2 + 14) / columns)
    cellHeight: (Theme.mac ? 84 : 212) + 14
    model: apps
    ScrollBar.vertical: ScrollBar { }
    header: Item {
        width: grid.width - Theme.pad * 2; height: 84
        T { y: 24; width: parent.width; text: { var c = ceibo.categories; for (var i = 0; i < c.length; i++) if (c[i].id === grid.arg.id) return c[i].name; return "" } font.pixelSize: Theme.title; font.weight: Font.Bold }
    }
    delegate: AppCard {
        required property var modelData
        app: modelData
        width: grid.cellWidth - 14
        onOpened: win.showApp(app.key)
        onWanted: win.wantApp(app.key)
    }
}
