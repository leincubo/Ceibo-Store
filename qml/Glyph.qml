import QtQuick

Item {
    id: root
    property string name: ""
    property color color: Theme.text
    property int size: 20
    readonly property var paths: ({
        "home": "M3 11 L12 4 L21 11 M5.5 9.5 V20 H18.5 V9.5 M10 20 V14 H14 V20",
        "apps": "M4 4 H10 V10 H4 Z M14 4 H20 V10 H14 Z M4 14 H10 V20 H4 Z M14 14 H20 V20 H14 Z",
        "search": "M17 10.5 A6.5 6.5 0 1 1 4 10.5 A6.5 6.5 0 1 1 17 10.5 M15.3 15.3 L20.5 20.5",
        "update": "M20 5 V10 H15 M4 19 V14 H9 M5.5 9 A7.5 7.5 0 0 1 19 8.5 L20 10 M4 14 L5 15.5 A7.5 7.5 0 0 0 18.5 15",
        "box": "M12 3 L20.5 7.5 V16.5 L12 21 L3.5 16.5 V7.5 Z M3.5 7.5 L12 12 L20.5 7.5 M12 12 V21",
        "file": "M6 3 H14 L19 8 V21 H6 Z M14 3 V8 H19 M12 11 V17 M9.5 14.5 L12 17 L14.5 14.5",
        "terminal": "M3 5 H21 V19 H3 Z M7 9.5 L10 12 L7 14.5 M12.5 15 H17",
        "code": "M8.5 7 L3.5 12 L8.5 17 M15.5 7 L20.5 12 L15.5 17 M13.5 5 L10.5 19",
        "sources": "M4 6 A8 3 0 1 0 20 6 A8 3 0 1 0 4 6 M4 6 V18 A8 3 0 0 0 20 18 V6 M4 12 A8 3 0 0 0 20 12",
        "settings": "M4 7 H13 M17 7 H20 M17 7 A2 2 0 1 1 13 7 A2 2 0 1 1 17 7 M4 17 H7 M11 17 H20 M11 17 A2 2 0 1 1 7 17 A2 2 0 1 1 11 17",
        "back": "M15 5 L8 12 L15 19", "right": "M9 5 L16 12 L9 19", "down": "M5 9 L12 16 L19 9",
        "close": "M6 6 L18 18 M18 6 L6 18", "check": "M5 12.5 L10 17.5 L19.5 7", "trash": "M4 7 H20 M9 7 V4 H15 V7 M6 7 L7 20 H17 L18 7",
        "warn": "M12 4 L21.5 20 H2.5 Z M12 10 V14.5 M12 17 V17.4", "copy": "M9 9 H20 V20 H9 Z M15 9 V4 H4 V15 H9"
    })
    implicitWidth: size
    implicitHeight: size
    // Imagen y no Shape: Qt deja dibujados los Shape de filas destruidas fuera de la vista.
    Image {
        anchors.fill: parent
        mirror: Theme.rtl && ["back", "right"].indexOf(root.name) >= 0
        readonly property string path: root.paths[root.name] || ""
        sourceSize: Qt.size(root.size * 2 * Theme.zoom, root.size * 2 * Theme.zoom)
        source: path ? "data:image/svg+xml;utf8,<svg xmlns='http://www.w3.org/2000/svg' viewBox='0 0 24 24'><path d='" + path + "' fill='none' stroke='%23" + String(root.color).slice(-6) + "' stroke-width='1.7' stroke-linecap='round' stroke-linejoin='round'/></svg>" : ""
    }
}
