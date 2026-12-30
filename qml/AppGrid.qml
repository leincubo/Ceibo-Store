import QtQuick

Grid {
    id: root
    property var apps: []
    readonly property int minCell: Theme.mac ? 310 : 190
    columns: Math.max(1, Math.floor((width + spacing) / (minCell + spacing)))
    spacing: 14
    Repeater {
        model: root.apps
        AppCard {
            required property var modelData
            app: modelData
            width: (root.width - root.spacing * (root.columns - 1)) / root.columns
            onOpened: win.showApp(app.key)
            onWanted: win.wantApp(app.key)
        }
    }
}
