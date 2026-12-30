import QtQuick

PageBase {
    id: page
    property var arg: ({})
    readonly property var lang: ceibo.lang
    readonly property bool list: !arg || !arg.id
    title: list ? Theme.t("Gestor de paquetes: Lenguajes") : lang.name || ""
    subtitle: list ? Theme.t("Elige un lenguaje para buscar e instalar sus programas.") : lang.about || ""
    Component.onCompleted: if (!list) ceibo.openLang(arg.id)

    Grid {
        visible: page.list
        width: parent.width
        columns: Math.max(1, Math.min(ceibo.languages.length, Math.floor(width / (330 * Theme.stretch(width)))))
        spacing: 14
        Repeater {
            model: page.list ? ceibo.languages : []
            Row1 {
                required property var modelData
                width: (parent.width - 14 * (parent.columns - 1)) / parent.columns
                name: modelData.name; detail: modelData.about; link: true
                onOpened: win.go("lang", modelData)
            }
        }
    }
    Field {
        visible: !page.list
        anchors.left: parent.left
        width: Math.min(parent.width, 520)
        glyph: "search"
        placeholderText: Theme.t("Buscar programas de %1", page.lang.name || "")
        onTextChanged: ceibo.searchLang(text)
    }
    T { visible: !page.list && page.lang.ready === false; text: Theme.t("Lo necesario para %1 se instalará cuando elijas el primer programa.", page.lang.name || ""); soft: true; width: parent.width; wrapMode: Text.WordWrap }
    T { visible: page.lang.busy === true && !page.list; text: page.lang.id === "python" ? Theme.t("Buscando… La primera vez se descarga la lista de nombres de Python (unos 11 MB).") : Theme.t("Buscando…"); soft: true; width: parent.width }
    T { visible: !page.list && page.lang.searched === true && !page.lang.busy && !page.lang.results.length; text: Theme.t("No encontré programas con ese nombre."); soft: true; width: parent.width }
    Section {
        title: Theme.t("Resultados")
        visible: !page.list && page.lang.results.length > 0
        Cells { count: page.lang.results ? page.lang.results.length : 1; Repeater {
            model: page.list ? [] : page.lang.results
            Row1 {
                required property var modelData
                showIcon: false
                name: modelData.title; tag: modelData.version; detail: modelData.summary || modelData.name
                Btn { text: modelData.installed ? Theme.t("Instalado") : Theme.t("Instalar"); enabled: !modelData.installed; onClicked: ceibo.langAction("install", modelData.name) }
            }
        } }
    }
    Section {
        title: Theme.t("Instalado")
        visible: !page.list && page.lang.installed.length > 0
        Cells { count: page.lang.installed ? page.lang.installed.length : 1; Repeater {
            model: page.list ? [] : page.lang.installed
            Row1 {
                required property var modelData
                showIcon: false
                name: modelData.name; detail: modelData.version
                Btn { danger: true; glyph: "trash"; text: Theme.t("Quitar"); onClicked: win.confirmRemove(modelData.name, function() { ceibo.langAction("remove", modelData.name) }) }
            }
        } }
    }
}
