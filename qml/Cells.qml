import QtQuick

// Filas repartidas en columnas: tantas como quepan, y nunca más que elementos, para no dejar huecos a la derecha.
Grid {
    id: root
    property int count: 1
    readonly property int minCell: 520 * Theme.stretch(width)
    readonly property real cell: Math.floor((width - spacing * (columns - 1)) / columns)
    width: parent ? parent.width : 0
    spacing: 10
    columns: Math.max(1, Math.min(count, Math.floor((width + spacing) / (minCell + spacing))))
}
