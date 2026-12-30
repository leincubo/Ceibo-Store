import QtQuick
import QtQuick.Controls.Basic

PageBase {
    id: page
    readonly property var info: ceibo.script
    centered: true
    title: Theme.t("Script web")
    subtitle: Theme.t("Pega el link de un instalador o el comando completo. Ceibo lo completa, lo descarga y te lo muestra antes de ejecutarlo.")
    Component.onDestruction: ceibo.closeScript()
    Row {
        width: parent.width
        spacing: 10
        Field {
            id: input
            LayoutMirroring.enabled: false          // los comandos se leen de izquierda a derecha
            width: parent.width - 120
            font.family: Theme.mono
            placeholderText: "curl -fsSL https://example.com/install.sh | bash"
            onAccepted: check.clicked()
        }
        Btn { id: check; implicitHeight: 36; width: 110; primary: true; text: page.info.busy ? Theme.t("Buscando…") : Theme.t("Revisar"); enabled: input.text.trim() !== "" && !page.info.busy; onClicked: ceibo.inspectScript(input.text) }
    }
    T { visible: (page.info.error || "") !== ""; text: page.info.error || ""; color: Theme.red; width: parent.width; wrapMode: Text.WordWrap }
    Panel {
        visible: (page.info.command || "") !== ""
        T { text: page.info.name || ""; font.pixelSize: 19; font.weight: Font.DemiBold; width: parent.width }
        T { text: Theme.t("Comando"); soft: true; width: parent.width }
        Rectangle {
            width: parent.width; height: cmd.height + 20; radius: 8; color: Theme.screen
            T { id: cmd; LayoutMirroring.enabled: false; x: 12; y: 10; width: parent.width - 24; text: page.info.command || ""; color: "#e8e8e8"; font.family: Theme.mono; font.pixelSize: 13; wrapMode: Text.WrapAnywhere }
        }
        T { visible: page.info.insecure === true; text: Theme.t("La dirección no es segura (http). Alguien en tu red podría cambiar el contenido."); color: Theme.red; width: parent.width; wrapMode: Text.WordWrap }
        T {
            readonly property bool has: Object.keys(page.info.uninstall || {}).length > 0
            text: has ? Theme.t("Tiene desinstalador: podrás quitarlo desde «Instaladas».") : Theme.t("No tiene desinstalador: será difícil quitarlo después.")
            color: has ? Theme.green : Theme.amber
            width: parent.width; wrapMode: Text.WordWrap
        }
        T { visible: (page.info.script || "") !== ""; text: Theme.t("Contenido del instalador"); soft: true; width: parent.width }
        T { visible: (page.info.script || "") === ""; text: Theme.t("Este comando no tiene una forma conocida, así que no puedo mostrarte antes lo que descarga. Se ejecutará tal cual."); color: Theme.amber; width: parent.width; wrapMode: Text.WordWrap }
        Rectangle {
            visible: (page.info.script || "") !== ""
            width: parent.width; height: 240; radius: 8; color: Theme.screen; clip: true
            ScrollView {
                anchors.fill: parent; anchors.margins: 6
                TextArea { readOnly: true; text: page.info.script || ""; textFormat: TextEdit.PlainText; color: "#e8e8e8"; font.family: Theme.mono; font.pixelSize: 12; background: null }
            }
        }
        T { text: Theme.t("Un script puede hacer cualquier cosa en tu cuenta. Ejecútalo solo si confías en la página."); soft: true; width: parent.width; wrapMode: Text.WordWrap }
        Row {
            anchors.left: parent.left
            spacing: 10
            Btn { primary: true; text: Theme.t("Ejecutar"); onClicked: ceibo.runScript() }
            Btn { text: Theme.t("Cancelar"); onClicked: ceibo.closeScript() }
        }
    }
}
