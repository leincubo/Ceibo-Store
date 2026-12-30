import QtQuick

// Mac: fila con botón OBTENER. Windows: tarjeta con logo grande arriba.
Rectangle {
    id: root
    property var app: ({})
    signal opened()
    signal wanted()
    readonly property var job: { var l = ceibo.jobs.jobs; for (var i = 0; i < l.length; i++) if (l[i].key === app.key && l[i].active) return l[i]; return null }
    implicitHeight: Theme.mac ? 84 : 212
    radius: Theme.radius
    color: hover.hovered ? Theme.cardHover : Theme.card
    border.width: activeFocus ? 2 : (Theme.mac ? 0 : 1)
    border.color: activeFocus ? Theme.accent : Theme.line
    activeFocusOnTab: true
    Accessible.role: Accessible.Button
    Accessible.name: app.name || ""
    Keys.onReturnPressed: opened()
    HoverHandler { id: hover; cursorShape: Qt.PointingHandCursor }
    TapHandler { onTapped: root.opened() }

    AppIcon {
        id: icon
        size: Theme.mac ? 56 : 72
        icons: root.app.icons || []
        name: root.app.name || ""
        anchors.left: parent.left; anchors.leftMargin: Theme.mac ? 14 : (root.width - width) / 2
        y: Theme.mac ? 14 : 18
    }
    Column {
        readonly property int start: Theme.mac ? 82 : 14
        anchors.left: parent.left; anchors.leftMargin: start
        y: Theme.mac ? (root.height - height) / 2 : 102
        width: root.width - start - 14 - (Theme.mac ? action.width + 10 : 0)
        spacing: 3
        T { text: root.app.name || ""; width: parent.width; font.weight: Font.DemiBold; font.pixelSize: 14 }
        T { visible: text !== ""; text: root.app.note || ""; soft: true; width: parent.width; font.pixelSize: 11; elide: Text.ElideMiddle }
        T {
            text: root.app.summary || ""; soft: true; width: parent.width; font.pixelSize: 12
            wrapMode: Text.WordWrap; maximumLineCount: root.app.note ? 1 : 2; elide: Text.ElideRight
        }
    }
    T {
        visible: !Theme.mac
        text: (root.app.sources || []).join(" · "); soft: true; font.pixelSize: 11
        anchors.left: parent.left; anchors.leftMargin: 14; width: root.width - action.width - 34
        anchors.verticalCenter: action.verticalCenter
    }
    Btn {
        id: action
        anchors.right: parent.right
        anchors.rightMargin: Theme.mac ? 14 : 10
        y: Theme.mac ? (root.height - height) / 2 : root.height - height - 10
        implicitHeight: 28
        enabled: !root.job
        text: root.job ? "…" : root.app.installed ? (Theme.mac ? Theme.t("VER") : Theme.t("Ver")) : (Theme.mac ? Theme.t("OBTENER") : Theme.t("Instalar"))
        onClicked: root.app.installed ? root.opened() : root.wanted()
    }
}
