import QtQuick

PageBase {
    id: page
    readonly property var found: ceibo.results
    readonly property var extra: ceibo.extraResults
    property bool open: ceibo.technical
    title: Theme.t("Resultados para «%1»", ceibo.query)
    subtitle: ceibo.searching ? Theme.t("Buscando…") : ""
    FilterBar { visible: picks.length > 0; width: parent.width; page: "search"; picks: ceibo.searchPicks; id: filters }
    AppGrid { width: parent.width; apps: page.found }
    T {
        visible: !page.found.length && !ceibo.searching
        text: filters.active ? Theme.t("Nada coincide con estos filtros.") : page.extra.length ? Theme.t("No hay apps con ese nombre, pero sí paquetes técnicos.") : Theme.t("No encontré nada con ese nombre. Prueba otra palabra o activa más orígenes.")
        soft: true; width: parent.width; wrapMode: Text.WordWrap
    }
    Btn {
        anchors.left: parent.left
        visible: page.extra.length > 0
        flatLook: true
        glyph: page.open ? "down" : "right"
        text: page.open ? Theme.t("Ocultar paquetes técnicos (%1)", page.extra.length) : Theme.t("Mostrar paquetes técnicos (%1)", page.extra.length)
        onClicked: page.open = !page.open
    }
    Column {
        visible: page.open
        width: parent.width
        spacing: 8
        Repeater {
            model: page.open ? page.extra : []
            Row1 {
                required property var modelData
                name: modelData.name; detail: (modelData.note ? modelData.note + "  ·  " : "") + modelData.summary; icons: modelData.icons; tag: modelData.sources.join(" · ")
                link: true
                onOpened: win.showApp(modelData.key)
                Btn { text: modelData.installed ? Theme.t("Ver") : Theme.t("Instalar"); onClicked: modelData.installed ? win.showApp(modelData.key) : win.wantApp(modelData.key) }
            }
        }
    }
}
