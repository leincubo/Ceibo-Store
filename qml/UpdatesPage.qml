import QtQuick

PageBase {
    id: page
    property var view: ({ rows: [], picks: [], total: 0 })
    function reload() { view = ceibo.updatesView(filter.text) }
    readonly property var apps: view.rows.filter(function(u) { return u.app })
    readonly property var system: view.rows.filter(function(u) { return !u.app })
    // Buscando o filtrando, los componentes del sistema se muestran sin tener que abrirlos.
    property bool open: false
    readonly property bool narrowed: filter.text !== "" || filters.active
    Component.onCompleted: reload()
    Connections { target: ceibo; function onUpdatesChanged() { page.reload() } function onLanguageChanged() { page.reload() } function onFiltersChanged(name) { if (name === "updates") page.reload() } }
    title: Theme.t("Actualizaciones")
    subtitle: ceibo.updatesBusy ? Theme.t("Buscando…") : ceibo.updates.length ? Theme.t("%1 disponibles", ceibo.updates.length) : Theme.t("Todo está al día")
    actions: [
        Btn { text: Theme.t("Buscar"); glyph: "update"; enabled: !ceibo.updatesBusy; onClicked: ceibo.checkUpdates() },
        Btn { primary: true; text: Theme.t("Actualizar todo"); enabled: ceibo.updates.length > 0; onClicked: ceibo.updateAll() }
    ]
    Row {
        visible: ceibo.updates.length > 0
        width: parent.width
        spacing: 8
        Field { id: filter; width: 240; implicitHeight: 32; glyph: "search"; placeholderText: Theme.t("Filtrar"); onTextChanged: page.reload() }
        FilterBar { id: filters; width: parent.width - 248; page: "updates"; picks: page.view.picks }
    }
    T { visible: page.narrowed && !page.view.rows.length; text: Theme.t("Nada coincide con estos filtros."); soft: true; width: parent.width }
    Component {
        id: line
        Row1 {
            property var u: ({})
            icons: u.icons || []; name: u.name || ""; tag: u.label || ""
            detail: u.old === u.new ? (u.new ? u.new + "  ·  " : "") + Theme.t("Correcciones") : [u.old, u.new].filter(Boolean).join("  →  ")
            link: true
            onOpened: u.type === "lang" ? win.go("lang", { id: u.backend }) : win.showApp(u.key)
            Btn { text: Theme.t("Actualizar"); onClicked: ceibo.updateOne(u.type, u.backend, u.pkg) }
        }
    }
    Section {
        title: Theme.t("Aplicaciones")
        visible: page.apps.length > 0
        Cells { count: page.apps.length; Repeater { model: page.apps; Loader { required property var modelData; width: parent ? parent.cell : 0; sourceComponent: line; onLoaded: item.u = modelData } } }
    }
    Section {
        title: Theme.t("Sistema")
        visible: page.system.length > 0
        Row1 {
            showIcon: false
            name: Theme.t("Componentes del sistema")
            detail: Theme.t("%1 paquetes: %2", page.system.length, page.system.slice(0, 6).map(function(u) { return u.name }).join(", ") + (page.system.length > 6 ? "…" : ""))
            Btn { visible: !page.narrowed; text: page.open ? Theme.t("Ocultar") : Theme.t("Ver"); onClicked: page.open = !page.open }
        }
        Cells { visible: page.open || page.narrowed; count: page.system.length; Repeater { model: page.open || page.narrowed ? page.system : []; Loader { required property var modelData; width: parent ? parent.cell : 0; sourceComponent: line; onLoaded: item.u = modelData } } }
    }
}
