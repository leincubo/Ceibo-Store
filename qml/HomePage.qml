import QtQuick

PageBase {
    id: page
    title: Theme.mac ? Theme.t("Explorar") : ""
    property var rows: []
    function reload() { rows = ceibo.home() }
    Component.onCompleted: reload()
    Connections { target: ceibo; function onHomeChanged() { page.reload() } }
    readonly property var star: rows.length && rows[0].apps.length ? rows[0].apps : []

    Row {
        id: hero
        width: parent.width
        spacing: 14
        visible: page.star.length > 2
        readonly property int count: Math.max(1, Math.min(6, page.star.length, Math.floor(page.inner / (Theme.mac ? 410 : 325))))
        Repeater {
            model: hero.visible ? page.star.slice(0, hero.count) : []
            Rectangle {
                id: banner
                required property var modelData
                required property int index
                width: (hero.width - hero.spacing * (hero.count - 1)) / hero.count
                height: Theme.mac ? 210 : 180
                radius: Theme.radius
                gradient: Gradient {
                    orientation: Gradient.Horizontal
                    GradientStop { position: 0; color: banner.index === 0 ? Theme.ceiboB : banner.index % 3 === 0 ? "#4a2a63" : banner.index % 3 === 1 ? "#123a5e" : "#22463a" }
                    GradientStop { position: 1; color: banner.index === 0 ? Theme.ceiboA : banner.index % 3 === 0 ? "#8250a8" : banner.index % 3 === 1 ? "#2d6ea3" : "#3a7a62" }
                }
                HoverHandler { cursorShape: Qt.PointingHandCursor }
                TapHandler { onTapped: win.showApp(banner.modelData.key) }
                AppIcon { size: Theme.mac ? 108 : 84; icons: banner.modelData.icons; name: banner.modelData.name; anchors.right: parent.right; anchors.rightMargin: 26; anchors.verticalCenter: parent.verticalCenter }
                Column {
                    anchors.left: parent.left; anchors.leftMargin: 24; width: parent.width - 184; spacing: 6
                    anchors.verticalCenter: parent.verticalCenter
                    T { text: banner.modelData.name; color: "white"; font.pixelSize: 25; font.weight: Font.Bold; width: parent.width }
                    T { text: banner.modelData.summary; color: "#f0ffffff"; width: parent.width; wrapMode: Text.WordWrap; maximumLineCount: 3; elide: Text.ElideRight }
                }
            }
        }
    }
    Section {
        title: Theme.t("Categorías")
        visible: ceibo.ready
        Flow {
            width: parent.width
            spacing: 8
            Repeater {
                model: ceibo.categories
                Btn { required property var modelData; text: modelData.name; onClicked: win.go("category", { id: modelData.id }) }
            }
        }
    }
    Repeater {
        model: page.rows
        Section {
            required property var modelData
            title: modelData.title
            AppGrid { width: parent.width; apps: modelData.apps; rowsFor: 18 }
        }
    }
    T { visible: !ceibo.ready; text: Theme.t("Preparando el catálogo… La primera vez tarda unos segundos."); soft: true; width: parent.width }
    T { visible: ceibo.ready && !page.rows.length; text: Theme.t("No pude cargar la portada. Revisa tu conexión; la búsqueda en tus repositorios sigue funcionando."); soft: true; width: parent.width; wrapMode: Text.WordWrap }
}
