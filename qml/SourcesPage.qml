import QtQuick

PageBase {
    id: page
    property var rows: []
    function reload() { rows = ceibo.sourceList() }
    Component.onCompleted: reload()
    Connections { target: ceibo; function onSourcesChanged() { page.reload() } }
    centered: true
    title: Theme.t("Orígenes")
    subtitle: ceibo.distroNote || Theme.t("De dónde salen las apps. Los gestores que falten se instalan solo cuando los uses.")
    Repeater {
        model: [{ id: "system", name: Theme.t("Tu distro") }, { id: "universal", name: Theme.t("Universales") }, { id: "community", name: Theme.t("De la comunidad") }, { id: "foreign", name: Theme.t("De otras distribuciones") }]
        Section {
            id: group
            required property var modelData
            readonly property var mine: page.rows.filter(function(r) { return r.group === modelData.id })
            title: modelData.name
            visible: mine.length > 0
            T {
                visible: group.modelData.id === "community" || group.modelData.id === "foreign"
                text: group.modelData.id === "community" ? Theme.t("Mantenidos por la comunidad. Algunos paquetes podrían traer virus.") : Theme.t("Pensado para Bedrock Linux, donde conviven varias distros.")
                soft: true; width: parent.width; wrapMode: Text.WordWrap
            }
            Cells { count: group.mine.length; Repeater {
                model: group.mine
                Row1 {
                    id: line
                    required property var modelData
                    showIcon: false
                    name: modelData.name; detail: modelData.about; tag: modelData.note
                    opacity: modelData.locked ? 0.55 : 1
                    Toggle { label: line.modelData.name; checked: line.modelData.enabled; enabled: !line.modelData.locked; onToggled: (on) => ceibo.toggleSource(line.modelData.id, on) }
                }
            } }
        }
    }
}
