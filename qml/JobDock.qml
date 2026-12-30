import QtQuick
import QtQuick.Controls.Basic

// Miniterminal: muestra el trabajo actual y sus dos últimas líneas.
Rectangle {
    id: root
    readonly property var list: ceibo.jobs.jobs
    readonly property var job: { for (var i = 0; i < list.length; i++) if (list[i].state === "running") return list[i]; return list.length ? list[0] : null }
    readonly property int waiting: { var n = 0; for (var i = 0; i < list.length; i++) if (list[i].state === "queued") n++; return n }
    signal terminal(var job)
    visible: job !== null
    height: visible ? 92 : 0
    color: Theme.popup
    Rectangle { width: parent.width; height: 1; color: Theme.line }
    AppIcon { id: icon; anchors.left: parent.left; anchors.leftMargin: 18; size: 44; anchors.verticalCenter: parent.verticalCenter; icons: root.job ? root.job.icons : []; name: root.job ? root.job.name : "" }
    Column {
        anchors.left: parent.left; anchors.leftMargin: 76; width: 270; spacing: 6
        anchors.verticalCenter: parent.verticalCenter
        T { text: root.job ? root.job.title : ""; font.weight: Font.DemiBold; width: parent.width }
        T {
            font.pixelSize: 12; width: parent.width
            color: root.job && root.job.state === "error" ? Theme.red : root.job && root.job.state === "done" ? Theme.green : Theme.soft
            text: !root.job ? "" : root.job.state === "done" ? Theme.t("Listo") : root.job.state === "error" ? Theme.t("No se completó") : root.job.state === "canceled" ? Theme.t("Cancelado")
                  : root.job.wantsInput ? Theme.t("Espera tu respuesta") : (root.job.step || Theme.t("En cola…")) + (root.waiting ? "  ·  " + Theme.t("%1 en espera", root.waiting) : "")
        }
        Bar { visible: root.job !== null && root.job.active; width: parent.width; value: root.job ? root.job.progress : -1 }
    }
    Rectangle {
        anchors.left: parent.left; anchors.leftMargin: 366
        LayoutMirroring.childrenInherit: false
        width: root.width - 366 - buttons.width - 36
        height: 58; radius: 7
        color: Theme.screen
        anchors.verticalCenter: parent.verticalCenter
        clip: true
        T { LayoutMirroring.enabled: false; x: 12; anchors.verticalCenter: parent.verticalCenter; width: parent.width - 24; text: root.job ? root.job.tail : ""; color: root.job && root.job.state === "error" ? "#ff9d99" : "#d8dbe2"; font.family: Theme.mono; font.pixelSize: 12; lineHeight: 1.25; wrapMode: Text.NoWrap }
        TapHandler { onTapped: root.terminal(root.job) }
        HoverHandler { cursorShape: Qt.PointingHandCursor }
    }
    Row {
        id: buttons
        spacing: 8
        anchors.right: parent.right; anchors.rightMargin: 18; anchors.verticalCenter: parent.verticalCenter
        Btn { glyph: "terminal"; text: Theme.t("Terminal"); primary: root.job !== null && root.job.wantsInput; onClicked: root.terminal(root.job) }
        Btn { visible: root.job !== null && root.job.active; danger: true; text: Theme.t("Cancelar"); onClicked: root.job.cancel() }
        Btn { visible: root.job !== null && !root.job.active; glyph: "close"; Accessible.name: Theme.t("Cerrar"); onClicked: ceibo.jobs.clear() }
    }
}
