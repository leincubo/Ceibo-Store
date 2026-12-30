import QtQuick
import QtQuick.Controls.Basic

Popup {
    id: root
    property var job: null
    property string content: ""
    function show(j) { job = j; refresh(); open(); Qt.callLater(function() { root.job && root.job.wantsPassword ? secret.forceActiveFocus() : screen.forceActiveFocus() }) }
    function refresh() { if (job) { content = job.screenHtml(); Qt.callLater(function() { flick.contentY = Math.max(0, flick.contentHeight - flick.height) }) } }
    parent: Overlay.overlay
    anchors.centerIn: parent
    width: Math.min(parent ? parent.width - 60 : 900, 940)
    height: Math.min(parent ? parent.height - 60 : 600, 620)
    modal: true
    focus: true
    padding: 0
    scale: Theme.zoom
    transformOrigin: Popup.TopLeft      // Qt centra contando ya el aumento
    closePolicy: Popup.CloseOnPressOutside
    Overlay.modal: Rectangle { color: "#80000000" }
    background: Rectangle { radius: Theme.mac ? 12 : 8; color: Theme.screen; border.color: "#3a3d45" }
    Connections { target: root.job; enabled: root.visible; function onScreenChanged() { root.refresh() } }
    Connections {
        target: root.job; enabled: root.visible
        function onChanged() { if (root.job.wantsPassword && !secret.activeFocus) secret.forceActiveFocus(); else if (!root.job.wantsPassword && secret.activeFocus) screen.forceActiveFocus() }
    }
    contentItem: Item {
        LayoutMirroring.enabled: Theme.rtl
        LayoutMirroring.childrenInherit: true
        Rectangle {
            id: bar
            width: parent.width; height: 42; color: "transparent"
            Glyph { name: "terminal"; anchors.left: parent.left; anchors.leftMargin: 16; color: "#aeb2bd"; anchors.verticalCenter: parent.verticalCenter }
            T { anchors.left: parent.left; anchors.leftMargin: 46; text: root.job ? root.job.title : ""; color: "#e8e8e8"; font.weight: Font.DemiBold; anchors.verticalCenter: parent.verticalCenter; width: parent.width - 200 }
            Row {
                anchors.right: parent.right; anchors.rightMargin: 10; anchors.verticalCenter: parent.verticalCenter
                spacing: 16
                Repeater {
                    model: [{ g: "copy", n: Theme.t("Copiar todo") }, { g: "close", n: Theme.t("Cerrar terminal") }]
                    Item {
                        required property var modelData
                        width: 24; height: 24
                        Accessible.role: Accessible.Button; Accessible.name: modelData.n
                        Glyph { anchors.centerIn: parent; name: parent.modelData.g; size: 18; color: "#c8ccd6" }
                        HoverHandler { cursorShape: Qt.PointingHandCursor }
                        TapHandler { onTapped: parent.modelData.g === "close" ? root.close() : ceibo.copy(root.job.plainText()) }
                    }
                }
            }
        }
        FocusScope {
            id: screen
            LayoutMirroring.enabled: false          // la terminal siempre va de izquierda a derecha
            LayoutMirroring.childrenInherit: true
            anchors { left: parent.left; right: parent.right; top: bar.bottom; bottom: foot.top; margins: 14; topMargin: 2 }
            focus: true
            Keys.onPressed: (e) => { if (root.job && root.job.active) { root.job.sendKey(e.key, e.text, e.modifiers); e.accepted = true } else if (e.key === Qt.Key_Escape) root.close() }
            Flickable {
                id: flick
                anchors.fill: parent
                contentHeight: out.height
                contentWidth: out.width
                clip: true
                boundsBehavior: Flickable.StopAtBounds
                ScrollBar.vertical: ScrollBar { }
                Text { id: out; text: root.content; textFormat: Text.RichText; color: "#d8dbe2"; font.family: Theme.mono; font.pixelSize: 13 }
            }
            TapHandler { onTapped: screen.forceActiveFocus() }
        }
        Item {
            id: foot
            width: parent.width; anchors.bottom: parent.bottom
            height: root.job && root.job.active ? 58 : 12
            Row {
                visible: root.job !== null && root.job.wantsPassword
                anchors.left: parent.left; anchors.leftMargin: 14; spacing: 10; anchors.verticalCenter: parent.verticalCenter
                Field { id: secret; width: 320; echoMode: TextInput.Password; placeholderText: Theme.t("Contraseña"); onAccepted: { root.job.sendLine(text); clear() } }
                Btn { primary: true; implicitHeight: 36; text: Theme.t("Enviar"); onClicked: { root.job.sendLine(secret.text); secret.clear() } }
            }
            T {
                visible: root.job !== null && root.job.active && !root.job.wantsPassword
                anchors.left: parent.left; anchors.leftMargin: 16; anchors.verticalCenter: parent.verticalCenter
                text: root.job && root.job.wantsInput ? Theme.t("El programa espera tu respuesta: escribe y pulsa Intro.") : Theme.t("Puedes escribir aquí si el programa lo pide.")
                color: root.job && root.job.wantsInput ? "#ffe08f" : "#9a9fab"
            }
        }
    }
}
