pragma Singleton
import QtQuick
import "Palettes.js" as Palettes

QtObject {
    readonly property bool mac: ceibo.style === "mac"
    readonly property bool dark: ceibo.dark
    readonly property bool rtl: ceibo.currentLanguage === "ar"      // se escribe de derecha a izquierda
    readonly property string font: mac ? fontMac : fontWin
    readonly property string mono: fontMono

    readonly property var strings: JSON.parse(ceibo.strings)
    // Texto en el idioma actual; %1, %2… se cambian por los valores.
    function t(text) {
        var result = strings[text] || text
        for (var i = 1; i < arguments.length; i++) result = result.split("%" + i).join(arguments[i])
        return result
    }

    // Logo provisional. Para cambiarlo basta con reemplazar este archivo.
    readonly property url logo: Qt.resolvedUrl("../data/ceibo-store.png")

    // ----- colores -----
    readonly property bool oled: ceibo.theme === "oled"
    readonly property var flavors: Palettes.flavors
    readonly property var accents: Palettes.accents
    readonly property var cat: ceibo.theme === "catppuccin" ? Palettes.flavors[ceibo.flavor] || Palettes.flavors.mocha : null
    // Color según el tema: Catppuccin, OLED o el propio (Clásico oscuro/claro, Compacto oscuro/claro).
    function shade(name, black, macDark, macLight, winDark, winLight) {
        return cat ? cat[name] : oled ? black : mac ? (dark ? macDark : macLight) : (dark ? winDark : winLight)
    }
    function light(c) {
        function part(v) { return v <= 0.03928 ? v / 12.92 : Math.pow((v + 0.055) / 1.055, 2.4) }
        return 0.2126 * part(c.r) + 0.7152 * part(c.g) + 0.0722 * part(c.b)
    }
    function contrast(a, b) { var x = light(a), y = light(b); return (Math.max(x, y) + 0.05) / (Math.min(x, y) + 0.05) }
    // El mismo tono, aclarado u oscurecido hasta que se lea bien como texto sobre los botones.
    function readable(name) {
        var c = Qt.color(cat[name])
        for (var i = 0; i < 24 && contrast(c, button) < 4.5; i++) c = dark ? Qt.lighter(c, 1.06) : Qt.darker(c, 1.06)
        return c
    }

    readonly property color bg: shade(mac ? "base" : "mantle", "#000000", "#1c1c1e", "#ffffff", "#202020", "#f3f3f3")
    readonly property color page: shade("base", "#000000", "#1c1c1e", "#ffffff", "#272727", "#f9f9f9")
    readonly property color side: shade("mantle", "#000000", "#262629", "#f0f0f3", "#202020", "#f3f3f3")
    readonly property color card: cat ? Qt.tint(cat.base, Qt.alpha(cat.surface0, dark ? 0.55 : 0.5)) : shade("", "#0f0f11", "#2a2a2d", "#f5f5f7", "#2b2b2b", "#fbfbfb")
    readonly property color cardHover: shade("surface0", "#1b1b1e", "#343438", "#ebebef", "#333333", "#ffffff")
    readonly property color field: shade("surface0", "#1a1a1d", "#3a3a3d", "#e4e4e8", "#2d2d2d", "#ffffff")
    readonly property color popup: shade("mantle", "#0c0c0e", "#2a2a2d", "#ffffff", "#2c2c2c", "#f9f9f9")
    readonly property color button: shade("surface0", "#212125", "#3a3a3d", "#e6e6ea", "#373737", "#ffffff")
    readonly property color chip: shade("surface1", "#26262a", "#3c3c40", "#e4e4e9", "#3c3c40", "#e4e4e9")
    readonly property color line: shade("surface1", "#2b2b30", "#3d3d40", "#dcdce0", "#3d3d40", "#e2e2e2")
    readonly property color text: shade("text", "#f5f5f7", "#f5f5f7", "#1b1b1d", "#f5f5f7", "#1b1b1d")
    readonly property color soft: shade(dark ? "subtext0" : "subtext1", "#a9a9b1", "#aeaeb5", "#5f5f66", "#aeaeb5", "#5f5f66")
    readonly property color off: shade("surface2", "#48484d", "#55555a", "#cfcfd4", "transparent", "transparent")       // interruptor apagado
    readonly property color screen: cat && dark ? cat.crust : oled ? "#0b0b0d" : "#16181d"
    readonly property color accent: cat ? cat[ceibo.accent] || cat.mauve : mac ? (dark ? "#3d95ff" : "#0069e0") : (dark ? "#4cc2ff" : "#0067c0")
    readonly property color link: cat ? readable(cat[ceibo.accent] ? ceibo.accent : "mauve") : accent                   // el acento, usado en textos
    readonly property color accentInk: cat ? (contrast(accent, Qt.color("#ffffff")) >= contrast(accent, Qt.color("#11111b")) ? "#ffffff" : "#11111b") : mac ? "#ffffff" : (dark ? "#00131f" : "#ffffff")
    readonly property color accentSoft: Qt.rgba(accent.r, accent.g, accent.b, dark ? 0.22 : 0.12)
    readonly property color red: cat ? readable("red") : dark ? "#ff7a75" : "#c4231c"
    readonly property color amber: cat ? readable("yellow") : dark ? "#ffcc66" : "#8a5700"
    readonly property color green: cat ? readable("green") : dark ? "#6ddc85" : "#1b7f37"
    readonly property color ceiboA: "#e0364a"
    readonly property color ceiboB: "#7d0f26"

    // Aumento de toda la interfaz en ventanas enormes (4K u 8K sin escalado del escritorio). Lo calcula Main.qml.
    property real zoom: 1
    // En pantallas enormes las tarjetas también crecen, en vez de solo multiplicarse.
    function stretch(width) { return Math.max(1, Math.min(2, width / 2600)) }

    readonly property int radius: mac ? 14 : 8
    readonly property int control: mac ? 16 : 4
    readonly property int title: mac ? 30 : 26
    readonly property int pad: 32
}
