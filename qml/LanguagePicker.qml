import QtQuick

// Lista de idiomas con su bandera. Cada nombre se escribe en su propio idioma.
Flow {
    id: root
    property bool system: false             // agrega «Idioma del sistema»
    property string current: ""
    signal chosen(string code)
    readonly property int columns: Math.max(1, Math.floor((width + spacing) / (178 + spacing)))
    spacing: 10
    Repeater {
        model: (root.system ? [{ code: "system", name: "", flag: "" }] : []).concat(ceibo.allLanguages)
        Rectangle {
            id: option
            required property var modelData
            readonly property bool on: root.current === modelData.code
            readonly property string label: modelData.name || Theme.t("Idioma del sistema")
            width: Math.floor((root.width - root.spacing * (root.columns - 1)) / root.columns)
            height: 50
            radius: Theme.mac ? 12 : 6
            color: on ? Theme.accentSoft : hover.hovered ? Theme.cardHover : Theme.card
            border.width: on || activeFocus ? 2 : 1
            border.color: on || activeFocus ? Theme.accent : Theme.line
            activeFocusOnTab: true
            Keys.onReturnPressed: root.chosen(modelData.code)
            Keys.onSpacePressed: root.chosen(modelData.code)
            Accessible.role: Accessible.RadioButton
            Accessible.name: label
            Accessible.checked: on
            HoverHandler { id: hover; cursorShape: Qt.PointingHandCursor }
            TapHandler { onTapped: root.chosen(option.modelData.code) }
            Row {
                anchors { left: parent.left; right: parent.right; leftMargin: 12; rightMargin: 10; verticalCenter: parent.verticalCenter }
                spacing: 12
                Item {
                    width: 33; height: 22
                    anchors.verticalCenter: parent.verticalCenter
                    Image { visible: option.modelData.flag !== ""; anchors.fill: parent; source: option.modelData.flag ? "../data/flags/" + option.modelData.flag + ".svg" : ""; sourceSize: Qt.size(66, 44) }
                    Rectangle { visible: option.modelData.flag !== ""; anchors.fill: parent; color: "transparent"; border.width: 1; border.color: "#40808080" }
                    Glyph { visible: option.modelData.flag === ""; name: "settings"; size: 22; color: Theme.soft; anchors.centerIn: parent }
                }
                T { text: option.label; width: parent.width - 45; font.weight: option.on ? Font.DemiBold : Font.Normal; anchors.verticalCenter: parent.verticalCenter }
            }
        }
    }
}
