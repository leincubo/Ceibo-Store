import QtQuick

// Menús de filtro y orden de una pantalla.
Flow {
    id: root
    property string page: ""
    property var picks: []
    readonly property bool active: picks.some(function(p) { return p.value !== "" })
    spacing: 8
    Repeater {
        model: root.picks.length        // el número y no la lista: así un menú abierto no se cierra al llegar resultados
        Pick {
            required property int index
            readonly property var info: root.picks[index] || ({ label: "", options: [], value: "", id: "", useful: false })
            visible: info.useful
            label: info.label; options: info.options; value: info.value
            onPicked: (id) => ceibo.setFilter(root.page, info.id, id)
        }
    }
    Btn { visible: root.active; flatLook: true; glyph: "close"; text: Theme.t("Quitar filtros"); onClicked: ceibo.clearFilters(root.page) }
}
