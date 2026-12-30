import QtQuick

// Prueba cada logo disponible; si ninguno carga, dibuja la inicial.
Item {
    id: root
    property var icons: []
    property string name: ""
    property int size: 64
    property int index: 0
    property string signature: (icons || []).join("|")
    onSignatureChanged: index = 0
    implicitWidth: size
    implicitHeight: size

    Rectangle {
        anchors.fill: parent
        anchors.margins: root.size * 0.05
        visible: image.status !== Image.Ready
        radius: Theme.mac ? root.size * 0.22 : 6
        readonly property int hue: { var h = 0; for (var i = 0; i < root.name.length; i++) h = (h * 31 + root.name.charCodeAt(i)) % 360; return h }
        color: Qt.hsla(hue / 360, 0.42, Theme.dark ? 0.36 : 0.5, 1)
        T {
            anchors.centerIn: parent
            text: root.name.charAt(0).toUpperCase()
            color: "white"
            font.pixelSize: root.size * 0.46
            font.weight: Font.DemiBold
        }
    }
    Image {
        id: image
        anchors.fill: parent
        asynchronous: true
        source: root.icons && root.index < root.icons.length ? root.icons[root.index] : ""
        sourceSize: Qt.size(root.size * 2 * Theme.zoom, root.size * 2 * Theme.zoom)
        fillMode: Image.PreserveAspectFit
        mipmap: true
        onStatusChanged: if (status === Image.Error && root.index < root.icons.length) Qt.callLater(function() { root.index++ })
    }
}
