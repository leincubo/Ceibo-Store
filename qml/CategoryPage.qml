import QtQuick
import QtQuick.Controls.Basic

// GridView y no AppGrid: hay categorías con cientos de apps y así solo se crean las tarjetas a la vista.
GridView {
    id: grid
    property var arg: ({})
    property var apps: []
    readonly property string name: { var c = ceibo.categories; for (var i = 0; i < c.length; i++) if (c[i].id === arg.id) return c[i].name; return "" }
    readonly property int inner: width - Theme.pad * 2
    readonly property int columns: Math.max(1, Math.floor((inner + 14) / ((Theme.mac ? 310 : 190) * Theme.stretch(inner) + 14)))
    function reload() { apps = ceibo.category(arg.id) }
    Component.onCompleted: reload()
    Connections { target: ceibo; function onHomeChanged() { grid.reload() } }
    leftMargin: Theme.pad
    rightMargin: Theme.pad - 14
    bottomMargin: Theme.pad
    boundsBehavior: Flickable.StopAtBounds
    clip: true
    cellWidth: Math.floor((inner + 14) / columns)
    cellHeight: (Theme.mac ? 84 : 212) + 14
    model: apps
    ScrollBar.vertical: ScrollBar { }
    header: Item {
        width: grid.inner; height: 78
        T { y: Theme.pad - 8; width: parent.width; text: grid.name; font.pixelSize: Theme.title; font.weight: Theme.mac ? Font.Bold : Font.DemiBold }
    }
    delegate: AppCard {
        required property var modelData
        app: modelData
        width: grid.cellWidth - 14
        onOpened: win.showApp(app.key)
        onWanted: win.wantApp(app.key)
    }
}
