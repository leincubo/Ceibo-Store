import QtQuick

// Primera vez, solo si ni la distro ni el escritorio dicen qué idioma usar.
Rectangle {
    id: root
    color: Theme.bg
    // No deja pasar clics a lo que hay debajo.
    MouseArea { anchors.fill: parent; hoverEnabled: true; onWheel: (e) => e.accepted = true }
    Flickable {
        anchors.fill: parent
        contentHeight: Math.max(height, box.height + 80)
        boundsBehavior: Flickable.StopAtBounds
        clip: true
        Column {
            id: box
            anchors.centerIn: parent
            width: Math.min(parent.width - 80, 742)
            spacing: 12
            Image { source: Theme.logo; sourceSize: Qt.size(width * 2, height * 2); mipmap: true; width: 72; height: 72; anchors.horizontalCenter: parent.horizontalCenter }
            T { text: Theme.t("Elige tu idioma"); font.pixelSize: Theme.title; font.weight: Font.Bold; anchors.horizontalCenter: parent.horizontalCenter }
            T { text: Theme.t("Podrás cambiarlo después en Ajustes."); soft: true; anchors.horizontalCenter: parent.horizontalCenter }
            Item { width: 1; height: 10 }
            LanguagePicker { width: parent.width; current: ceibo.currentLanguage; onChosen: (code) => ceibo.setLanguage(code) }
        }
    }
}
