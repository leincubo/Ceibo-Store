import QtQuick
import QtQuick.Controls.Basic

// Botón con menú desplegable para filtrar u ordenar. La primera opción (id vacío) es «sin filtro».
Btn {
    id: root
    property string label: ""
    property var options: []
    property string value: ""
    signal picked(string id)
    readonly property bool on: value !== ""
    function nameOf(id) { for (var i = 0; i < options.length; i++) if (options[i].id === id) return options[i].name; return "" }
    text: on ? label + ": " + nameOf(value) : label
    glyph: "down"
    glyphLast: true
    marked: on
    onClicked: menu.opened ? menu.close() : menu.open()
    Popup {
        id: menu
        y: root.height + 6
        x: Theme.rtl ? root.width - width : 0
        width: 250
        height: Math.min(list.contentHeight + 12, 340)
        padding: 6
        scale: Theme.zoom
        transformOrigin: Popup.TopLeft
        margins: 8
        focus: true
        background: Rectangle { radius: Theme.mac ? 12 : 6; color: Theme.popup; border.width: 1; border.color: Theme.line }
        onOpened: { for (var i = 0; i < root.options.length; i++) if (root.options[i].id === root.value) list.currentIndex = i; list.forceActiveFocus() }
        contentItem: ListView {
            id: list
            LayoutMirroring.enabled: Theme.rtl
            LayoutMirroring.childrenInherit: true
            clip: true
            model: root.options
            boundsBehavior: Flickable.StopAtBounds
            ScrollBar.vertical: ScrollBar { }
            function pick(index) { var id = root.options[index].id; menu.close(); root.picked(id) }
            Keys.onReturnPressed: pick(currentIndex)
            Keys.onSpacePressed: pick(currentIndex)
            delegate: Rectangle {
                id: option
                required property var modelData
                required property int index
                readonly property bool on: modelData.id === root.value
                width: ListView.view.width; height: 34
                radius: Theme.mac ? 7 : 4
                color: hover.hovered || ListView.isCurrentItem ? Theme.accentSoft : "transparent"
                Accessible.role: Accessible.MenuItem; Accessible.name: modelData.name; Accessible.checked: on
                HoverHandler { id: hover; cursorShape: Qt.PointingHandCursor }
                TapHandler { onTapped: list.pick(option.index) }
                Glyph { visible: option.on; name: "check"; size: 15; color: Theme.link; anchors.left: parent.left; anchors.leftMargin: 8; anchors.verticalCenter: parent.verticalCenter }
                T { text: option.modelData.name; font.weight: option.on ? Font.DemiBold : Font.Normal; anchors.left: parent.left; anchors.leftMargin: 30; width: parent.width - 80; anchors.verticalCenter: parent.verticalCenter }
                T { visible: option.modelData.count >= 0; text: option.modelData.count; soft: true; font.pixelSize: 12; anchors.right: parent.right; anchors.rightMargin: 10; anchors.verticalCenter: parent.verticalCenter }
            }
        }
    }
}
