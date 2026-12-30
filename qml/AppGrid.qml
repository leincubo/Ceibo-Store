import QtQuick

Grid {
    id: root
    property var apps: []
    property int rowsFor: 0             // si es mayor que cero, muestra solo filas completas hasta reunir unas tantas apps
    readonly property int minCell: (Theme.mac ? 310 : 190) * Theme.stretch(width)
    readonly property int fit: Math.max(1, Math.floor((width + spacing) / (minCell + spacing)))
    readonly property int shown: !rowsFor || apps.length <= columns ? apps.length : columns * Math.min(Math.ceil(rowsFor / columns), Math.floor(apps.length / columns))
    readonly property real cell: Math.min(minCell * 2, (width - spacing * (columns - 1)) / columns)
    columns: Math.max(1, Math.min(fit, apps.length))
    spacing: 14
    Repeater {
        model: root.rowsFor ? root.apps.slice(0, root.shown) : root.apps
        AppCard {
            required property var modelData
            app: modelData
            width: root.cell
            onOpened: win.showApp(app.key)
            onWanted: win.wantApp(app.key)
        }
    }
}
