import QtQuick

// Actualizaciones de la propia Ceibo Store.
Panel {
    id: root
    readonly property var up: ceibo.updater
    readonly property bool own: up.kind === "own"
    Item {
        width: parent.width
        height: Math.max(words.height, buttons.height)
        Column {
            id: words
            anchors.left: parent.left; anchors.verticalCenter: parent.verticalCenter
            width: parent.width - buttons.width - 16
            spacing: 3
            T {
                width: parent.width; font.weight: Font.DemiBold; wrapMode: Text.WordWrap
                text: root.up.state === "ready" ? Theme.t("Versión %1 lista", root.up.version)
                      : root.up.state === "available" || root.up.state === "working" && root.up.version ? Theme.t("Versión %1 disponible", root.up.version)
                      : Theme.t("Versión %1", ceibo.version)
            }
            T {
                width: parent.width; soft: true; wrapMode: Text.WordWrap; visible: text
                text: root.up.kind === "system" ? Theme.t("Se actualiza con los paquetes de tu distro.")
                      : root.up.state === "checking" ? Theme.t("Buscando…")
                      : root.up.state === "latest" ? Theme.t("Tienes la última versión.")
                      : root.up.state === "ready" ? Theme.t("Se usará al reiniciar Ceibo Store.")
                      : root.up.state === "working" ? (root.up.progress < 0 ? Theme.t("Instalando…") : Theme.t("Descargando…") + "  " + Math.floor(root.up.progress * 100) + " %")
                      : root.up.state !== "available" ? ""
                      : root.own ? Theme.t("Tienes la %1. Descarga de %2 MB.", ceibo.version, root.up.size)
                      : Theme.t("Esta copia no está instalada: descarga la versión nueva a mano.")
            }
        }
        Row {
            id: buttons
            anchors.right: parent.right; anchors.verticalCenter: parent.verticalCenter
            spacing: 8
            Btn { visible: root.up.state === "available" && root.own; text: Theme.t("Novedades"); onClicked: root.up.openPage() }
            Btn { visible: root.up.state === "available" && root.own; primary: true; text: Theme.t("Actualizar"); onClicked: root.up.install() }
            Btn { visible: root.up.state === "available" && !root.own; primary: true; text: Theme.t("Ver descarga"); onClicked: root.up.openPage() }
            Btn { visible: root.up.state === "working" && root.up.progress >= 0; text: Theme.t("Cancelar"); onClicked: root.up.cancel() }
            Btn { visible: root.up.state === "ready"; primary: true; text: Theme.t("Reiniciar"); onClicked: root.up.restart() }
            Btn { visible: root.up.kind !== "system" && ["idle", "checking", "latest"].indexOf(root.up.state) >= 0; enabled: root.up.state !== "checking"; glyph: "update"; text: Theme.t("Buscar actualizaciones"); onClicked: root.up.check() }
        }
    }
    Bar { visible: root.up.state === "working"; width: parent.width; value: root.up.progress }
    T { visible: text; text: root.up.error; color: Theme.red; width: parent.width; wrapMode: Text.WordWrap }
    Item {
        visible: root.up.kind !== "system"
        width: parent.width; height: 26
        T { anchors.left: parent.left; anchors.verticalCenter: parent.verticalCenter; width: parent.width - 60; text: Theme.t("Buscar versiones nuevas al abrir") }
        Toggle { anchors.right: parent.right; anchors.verticalCenter: parent.verticalCenter; label: Theme.t("Buscar versiones nuevas al abrir"); checked: ceibo.autoupdate; onToggled: (on) => ceibo.setSetting("autoupdate", on) }
    }
    Btn { visible: root.up.previous !== "" && root.up.state !== "working"; anchors.left: parent.left; text: Theme.t("Volver a la versión %1", root.up.previous); onClicked: root.up.back() }
}
