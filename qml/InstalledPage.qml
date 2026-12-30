import QtQuick
import QtQuick.Controls.Basic

Item {
    id: page
    property var view: ({ rows: [], picks: [], total: 0 })
    function reload() { view = ceibo.installedView(filter.text) }
    Component.onCompleted: reload()
    Connections { target: ceibo; function onInstalledChanged() { page.reload() } function onUpdatesChanged() { page.reload() } function onFiltersChanged(name) { if (name === "installed") page.reload() } }
    T { id: head; anchors.left: parent.left; anchors.leftMargin: Theme.pad; y: Theme.pad - 8; text: Theme.t("Instaladas"); font.pixelSize: Theme.title; font.weight: Font.Bold }
    Column {
        id: bar
        anchors { left: parent.left; right: parent.right; leftMargin: Theme.pad; rightMargin: Theme.pad }
        y: head.y + head.height + 14
        spacing: 10
        Row {
            width: parent.width
            spacing: 8
            Field { id: filter; width: 240; implicitHeight: 32; glyph: "search"; placeholderText: Theme.t("Filtrar"); onTextChanged: page.reload() }
            FilterBar { id: filters; width: parent.width - 248; page: "installed"; picks: page.view.picks }
        }
        Row {
            anchors.left: parent.left
            spacing: 10
            Toggle { checked: ceibo.technical; label: Theme.t("Mostrar paquetes técnicos"); onToggled: (on) => ceibo.setSetting("technical", on); anchors.verticalCenter: parent.verticalCenter }
            T { text: Theme.t("Mostrar paquetes técnicos"); anchors.verticalCenter: parent.verticalCenter }
            T { text: "·  " + Theme.t("%1 elementos", page.view.rows.length); soft: true; anchors.verticalCenter: parent.verticalCenter }
        }
    }
    T { visible: !page.view.rows.length && (filters.active || filter.text !== ""); text: Theme.t("Nada coincide con estos filtros."); soft: true; anchors { left: bar.left; right: bar.right; top: bar.bottom; topMargin: 20 } }
    GridView {
        id: grid
        // Tantas columnas como quepan; con pocas apps se reparten el ancho.
        readonly property int room: width - Theme.pad * 2 + 10
        readonly property int columns: Math.max(1, Math.min(count, Math.floor(room / (520 * Theme.stretch(room) + 10))))
        cellWidth: Math.floor(room / columns)
        cellHeight: 72
        anchors { left: parent.left; right: parent.right; top: bar.bottom; bottom: parent.bottom; topMargin: 16 }
        leftMargin: Theme.pad; rightMargin: Theme.pad - 10; bottomMargin: Theme.pad
        clip: true
        model: page.view.rows
        ScrollBar.vertical: ScrollBar { }
        delegate: Row1 {
            id: line
            required property var modelData
            width: grid.cellWidth - 10
            icons: modelData.icons; name: modelData.name; tag: modelData.label
            detail: [modelData.version, modelData.summary].filter(Boolean).join("  ·  ")
            link: modelData.type === "pkg"
            onOpened: win.showApp(modelData.key)
            Btn { visible: line.modelData.type === "own" && line.modelData.backend !== "script"; text: Theme.t("Abrir"); onClicked: ceibo.openOwn(line.modelData.key) }
            Btn {
                danger: true; glyph: "trash"; Accessible.name: Theme.t("Quitar %1", line.modelData.name)
                onClicked: line.modelData.type === "own" && line.modelData.backend === "script" ? ceibo.removeOwn(line.modelData.key)
                           : win.confirmRemove(line.modelData.name, function() { line.modelData.type === "own" ? ceibo.removeOwn(line.modelData.key) : ceibo.remove(line.modelData.key, line.modelData.backend) })
            }
        }
    }
}
