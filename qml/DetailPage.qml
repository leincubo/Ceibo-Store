import QtQuick
import QtQuick.Controls.Basic

PageBase {
    id: page
    readonly property var app: ceibo.app
    readonly property var origins: app.origins || []
    readonly property var owned: origins.filter(function(o) { return o.installed })
    readonly property var pending: owned.filter(function(o) { return o.pending })
    readonly property var job: { var l = ceibo.jobs.jobs; for (var i = 0; i < l.length; i++) if (l[i].key === app.key && l[i].active) return l[i]; return null }

    Row {
        width: parent.width
        spacing: 24
        AppIcon { id: logo; size: 120; icons: page.app.icons || []; name: page.app.name || "" }
        Column {
            width: parent.width - 144
            spacing: 7
            anchors.verticalCenter: parent.verticalCenter
            T { text: page.app.name || ""; font.pixelSize: 29; font.weight: Font.Bold; width: parent.width; wrapMode: Text.WordWrap; maximumLineCount: 2; elide: Text.ElideRight }
            T { text: page.app.summary || ""; soft: true; font.pixelSize: 15; width: parent.width; wrapMode: Text.WordWrap }
            T { visible: text; text: page.app.dev || ""; color: Theme.link; width: parent.width }
            Repeater {
                model: page.job ? [] : page.pending
                T { required property var modelData; text: Theme.t("Hay una actualización: %1", modelData.news || Theme.t("Correcciones")) + (page.pending.length > 1 ? "  ·  " + modelData.short : ""); color: Theme.green; font.weight: Font.DemiBold; width: parent.width }
            }
            Item { width: 1; height: 2 }
            Flow {
                width: parent.width
                spacing: 10
                visible: !page.job
                Repeater {
                    model: page.pending
                    Btn { required property var modelData; primary: true; glyph: "update"; text: Theme.t("Actualizar") + (page.pending.length > 1 ? " (" + modelData.short + ")" : ""); onClicked: ceibo.updateOne("pkg", modelData.backend, modelData.pkg) }
                }
                Btn { primary: page.pending.length === 0; visible: page.owned.length > 0 && page.app.canOpen === true; text: Theme.t("Abrir"); onClicked: ceibo.launch(page.app.key) }
                Btn {
                    primary: page.owned.length === 0
                    visible: page.origins.length > page.owned.length
                    text: page.owned.length ? Theme.t("Instalar desde otro origen") : (Theme.mac ? Theme.t("OBTENER") : Theme.t("Instalar"))
                    onClicked: win.choose()
                }
                Repeater {
                    model: page.owned
                    Btn { required property var modelData; danger: true; glyph: "trash"; text: Theme.t("Quitar") + (page.owned.length > 1 ? " (" + modelData.short + ")" : ""); onClicked: win.confirmRemove(page.app.name, function() { ceibo.remove(page.app.key, modelData.backend) }) }
                }
                T { visible: ceibo.appBusy; text: Theme.t("Buscando otros orígenes…"); soft: true; height: 32; verticalAlignment: Text.AlignVCenter }
            }
            Column {
                visible: page.job !== null
                anchors.left: parent.left
                width: Math.min(parent.width, 420)
                spacing: 6
                T { text: page.job ? page.job.step || Theme.t("En cola…") : ""; soft: true; width: parent.width }
                Bar { width: parent.width; value: page.job ? page.job.progress : -1 }
            }
        }
    }
    ListView {
        width: parent.width
        height: 260
        visible: count > 0
        orientation: ListView.Horizontal
        spacing: 12
        clip: true
        model: page.app.shots || []
        delegate: Rectangle {
            required property string modelData
            height: 260
            width: shot.status === Image.Ready ? Math.max(140, shot.implicitWidth * 260 / shot.implicitHeight) : 400
            radius: 10
            color: Theme.card
            Image { id: shot; anchors.fill: parent; source: parent.modelData; asynchronous: true; fillMode: Image.PreserveAspectFit; sourceSize.height: 520 }
        }
    }
    Section {
        title: Theme.t("Descripción")
        Text {
            anchors.left: parent.left
            width: Math.min(parent.width, 820)
            text: page.app.desc || ""
            textFormat: Text.RichText
            wrapMode: Text.WordWrap
            color: Theme.text
            font.family: Theme.font
            font.pixelSize: 14
            lineHeight: 1.2
        }
    }
    Section {
        title: Theme.t("Dónde está disponible")
        Repeater {
            model: page.origins
            Row1 {
                required property var modelData
                showIcon: false
                name: modelData.label
                detail: modelData.pkg + (modelData.version ? "  ·  " + modelData.version : "") + (modelData.repo ? "  ·  " + modelData.repo : "")
                tag: modelData.installed ? Theme.t("Instalado") : modelData.community ? Theme.t("Comunidad") : ""
            }
        }
    }
    Section {
        title: Theme.t("Información")
        visible: (page.app.home || page.app.license || "") !== ""
        T { visible: (page.app.license || "") !== ""; text: Theme.t("Licencia: %1", page.app.license || ""); soft: true; width: parent.width }
        Btn { anchors.left: parent.left; visible: (page.app.home || "") !== ""; text: Theme.t("Página web"); onClicked: ceibo.openUrl(page.app.home) }
    }
}
