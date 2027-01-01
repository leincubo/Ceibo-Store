import QtQuick

PageBase {
    centered: true
    title: Theme.t("Ajustes")
    QtObject {
        id: shades
        readonly property var light: ["#ffffff", "#e9e9ee", "#d5d5dc"]
        readonly property var dark: ["#202022", "#303034", "#46464c"]
        readonly property var oled: ["#000000", "#0f0f11", "#2b2b30"]
        function cat(flavor, accent) { var f = Theme.flavors[flavor] || Theme.flavors.mocha; return [f.base, f.mantle, f[accent] || f.mauve] }
        function system(s) { return s.theme === "catppuccin" ? cat(s.flavor, s.accent) : shades[s.theme] || dark }
    }
    component Choice: Rectangle {
        id: choice
        property string label: ""
        property bool on: false
        property bool macLook: true
        // Colores de la vista previa: fondo, barra lateral y tarjetas.
        property var look: Theme.cat ? shades.cat(ceibo.flavor, ceibo.accent) : Theme.oled ? shades.oled : Theme.dark ? shades.dark : shades.light
        signal chosen()
        property int perRow: 4
        width: Math.max(perRow > 4 ? 150 : 190, Math.min(440, Math.floor((parent.width - 14 * (perRow - 1)) / perRow)))
        readonly property real zoom: (width - 28) / 162
        height: 56 + 90 * zoom
        radius: Theme.radius
        color: Theme.card
        border.width: on ? 2 : 1
        border.color: on ? Theme.accent : Theme.line
        activeFocusOnTab: true
        Keys.onReturnPressed: chosen()
        Keys.onSpacePressed: chosen()
        Accessible.role: Accessible.RadioButton
        Accessible.name: label
        Accessible.checked: on
        HoverHandler { cursorShape: Qt.PointingHandCursor }
        TapHandler { onTapped: choice.chosen() }
        Rectangle {
            transform: Scale { xScale: Theme.rtl ? -choice.zoom : choice.zoom; yScale: choice.zoom }
            LayoutMirroring.enabled: false
            x: Theme.rtl ? choice.width - 14 : 14; y: 14; width: 162; height: 90; radius: choice.macLook ? 9 : 4
            color: choice.look[0]
            border.color: Theme.line
            clip: true
            Rectangle { width: choice.macLook ? 44 : 16; height: parent.height; color: choice.look[1]; radius: parent.radius }
            Repeater {
                model: 4
                Rectangle {
                    required property int index
                    readonly property int base: choice.macLook ? 52 : 26
                    x: choice.macLook ? base + (index % 2) * 53 : base + index * 33
                    y: choice.macLook ? 16 + Math.floor(index / 2) * 32 : 24
                    width: choice.macLook ? 47 : 27; height: choice.macLook ? 24 : 48
                    radius: choice.macLook ? 6 : 2
                    color: choice.look[2]
                }
            }
        }
        T { text: choice.label; y: choice.height - 32; anchors.horizontalCenter: parent.horizontalCenter; font.weight: choice.on ? Font.DemiBold : Font.Normal }
    }
    Section {
        title: Theme.t("Actualizaciones de Ceibo Store")
        UpdatePanel { }
    }
    Section {
        title: Theme.t("Idioma")
        LanguagePicker { width: parent.width; system: true; current: ceibo.language; onChosen: (code) => ceibo.setLanguage(code) }
    }
    Section {
        title: Theme.t("Estilo")
        Flow {
            width: parent.width
            spacing: 14
            Choice { label: Theme.t("Clásico"); macLook: true; on: Theme.mac; onChosen: ceibo.setSetting("style", "mac") }
            Choice { label: Theme.t("Compacto"); macLook: false; on: !Theme.mac; onChosen: ceibo.setSetting("style", "win") }
        }
    }
    Section {
        title: Theme.t("Modo")
        Flow {
            id: modes
            readonly property int count: ceibo.systemTheme.theme !== undefined ? 5 : 4
            width: parent.width
            spacing: 14
            // Solo existe si CeibOS lo activa en /etc/ceibos/system.conf.
            Choice { perRow: modes.count; visible: modes.count > 4; label: Theme.t("Tema del sistema"); macLook: Theme.mac; look: shades.system(ceibo.systemTheme); on: ceibo.followsSystem; onChosen: ceibo.setTheme("system") }
            Choice { perRow: modes.count; label: Theme.t("Claro"); macLook: Theme.mac; look: shades.light; on: !ceibo.followsSystem && !ceibo.theme && !Theme.dark; onChosen: ceibo.setTheme("light") }
            Choice { perRow: modes.count; label: Theme.t("Oscuro"); macLook: Theme.mac; look: shades.dark; on: !ceibo.followsSystem && !ceibo.theme && Theme.dark; onChosen: ceibo.setTheme("dark") }
            Choice { perRow: modes.count; label: "OLED"; macLook: Theme.mac; look: shades.oled; on: !ceibo.followsSystem && Theme.oled; onChosen: ceibo.setTheme("oled") }
            Choice { perRow: modes.count; label: "Catppuccin"; macLook: Theme.mac; look: shades.cat(ceibo.ownFlavor, ceibo.ownAccent); on: !ceibo.followsSystem && ceibo.theme === "catppuccin"; onChosen: ceibo.setTheme("catppuccin") }
        }
        // Solo con Catppuccin: primero la variante y después el color.
        Panel {
            visible: ceibo.theme === "catppuccin" && !ceibo.followsSystem
            T { text: Theme.t("Variante"); font.weight: Font.DemiBold; width: parent.width }
            Flow {
                width: parent.width; spacing: 6
                Repeater {
                    model: ["latte", "frappe", "macchiato", "mocha"]
                    HalfDot { required property string modelData; readonly property var f: Theme.flavors[modelData]; size: 44; half: f.base; tone: f[ceibo.accent] || f.mauve; label: f.name; caption: f.name; on: ceibo.flavor === modelData; onChosen: ceibo.setSetting("flavor", modelData) }
                }
            }
            T { text: Theme.t("Color") + ": " + ceibo.accent.charAt(0).toUpperCase() + ceibo.accent.slice(1); font.weight: Font.DemiBold; width: parent.width }
            Flow {
                width: parent.width; spacing: 6
                Repeater {
                    model: Theme.accents
                    HalfDot { required property string modelData; readonly property var f: Theme.flavors[ceibo.flavor] || Theme.flavors.mocha; half: f.base; tone: f[modelData]; label: modelData; on: ceibo.accent === modelData; onChosen: ceibo.setSetting("accent", modelData) }
                }
            }
        }
    }
    Section {
        title: Theme.t("Catálogo")
        Row1 {
            showIcon: false
            name: Theme.t("Mostrar paquetes técnicos"); detail: Theme.t("Librerías y herramientas que normalmente no se instalan a mano")
            Toggle { label: Theme.t("Mostrar paquetes técnicos"); checked: ceibo.technical; onToggled: (on) => ceibo.setSetting("technical", on) }
        }
    }
    Section {
        title: Theme.t("Acerca de")
        T { text: Theme.t("Ceibo Store %1 en %2", ceibo.version, ceibo.distro); soft: true; width: parent.width }
        T { text: Theme.t("Licencia GPL 3.0"); soft: true; width: parent.width; wrapMode: Text.WordWrap }
        Btn { anchors.left: parent.left; text: Theme.t("Ver licencia"); onClicked: ceibo.openUrl("https://www.gnu.org/licenses/gpl-3.0.html") }
    }
}
