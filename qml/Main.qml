import QtQuick
import QtQuick.Controls.Basic

ApplicationWindow {
    id: win
    property string page: "home"
    property var arg: ({})
    property var trail: []         // páginas anteriores
    property var ahead: []         // páginas a las que se puede volver con «adelante»
    property bool langsOpen: false
    property var onRemove: null
    width: 1220
    height: 800
    minimumWidth: 860
    minimumHeight: 560
    visible: true
    title: "Ceibo Store"
    color: Theme.bg
    font.family: Theme.font
    LayoutMirroring.enabled: Theme.rtl
    LayoutMirroring.childrenInherit: true

    readonly property var files: ({ home: "HomePage", category: "CategoryPage", search: "SearchPage", app: "DetailPage", installed: "InstalledPage", updates: "UpdatesPage", lang: "LangPage", appimage: "FilePage", files: "FilePage", script: "ScriptPage", sources: "SourcesPage", settings: "SettingsPage" })

    function go(name, value) {
        if (name === page && JSON.stringify(value || {}) === JSON.stringify(arg || {})) return
        trail = trail.concat([here()]).slice(-30)
        ahead = []
        open(name, value)
    }
    function open(name, value) { arg = value || {}; page = name; load() }
    function load() {
        var props = page === "lang" || page === "category" ? { arg: arg } : page === "appimage" || page === "files" ? { arg: { mode: page } } : {}
        view.setSource(files[page] + ".qml", props)
    }
    function here() { return { page: page, arg: arg, query: ceibo.query } }
    function restore(place) {
        if (place.page === "app") ceibo.openApp(place.arg.key)
        if (place.page === "search" && ceibo.query !== place.query) { box.text = place.query; ceibo.search(place.query) }
        open(place.page, place.arg)
    }
    function back() { if (!trail.length) return; var place = trail[trail.length - 1]; ahead = ahead.concat([here()]); trail = trail.slice(0, -1); restore(place) }
    function forward() { if (!ahead.length) return; var place = ahead[ahead.length - 1]; trail = trail.concat([here()]); ahead = ahead.slice(0, -1); restore(place) }
    function showApp(key) { ceibo.openApp(key); go("app", { key: key }) }
    function wantApp(key) { ceibo.openApp(key); chooser.open() }
    function choose() { chooser.open() }
    function find(text) { box.text = text; ceibo.clearFilters("search"); ceibo.search(text); go("search") }
    function resume() { var text = box.text.trim(); if (!text || page === "search") return; if (ceibo.query !== text) ceibo.search(text); go("search") }
    function typed(text) { ceibo.search(text); if (text.trim()) { if (page !== "search") { ceibo.clearFilters("search"); go("search") } } else if (page === "search") { back(); ahead = [] } }
    function confirmRemove(name, action) { onRemove = action; removal.what = name; removal.open() }
    property alias box: search

    Component.onCompleted: load()
    Shortcut { sequences: ["Ctrl+F"]; onActivated: { search.forceActiveFocus(); search.selectAll(); win.resume() } }
    readonly property bool canMove: !term.visible && !ceibo.needsLanguage
    Shortcut { sequences: ["Alt+Left", "Back"]; enabled: win.canMove; onActivated: win.back() }
    Shortcut { sequences: ["Alt+Right", "Forward"]; enabled: win.canMove; onActivated: win.forward() }
    Binding { target: Theme; property: "zoom"; value: Math.max(1, Math.min(win.width / 2560, win.height / 1440)) }

    // Todo lo que se ve, salvo los diálogos. Se dibuja a tamaño normal y se agranda entero si la ventana es enorme.
    Item {
        id: stage
        width: win.width / Theme.zoom; height: win.height / Theme.zoom
        scale: Theme.zoom
        transformOrigin: Item.TopLeft
        // Botones laterales del mouse. Solo acepta esos dos: el resto pasa a lo que haya debajo.
        MouseArea {
            anchors.fill: parent
            z: 45
            enabled: win.canMove
            acceptedButtons: Qt.BackButton | Qt.ForwardButton
            onPressed: (e) => e.button === Qt.BackButton ? win.back() : win.forward()
        }

        // Barra superior (Windows) y navegación
        Rectangle {
            id: top
            width: parent.width; height: Theme.mac ? 0 : 56
            color: Theme.bg
            Image { visible: !Theme.mac; anchors.left: parent.left; anchors.leftMargin: 20; source: Theme.logo; sourceSize: Qt.size(width * 2, height * 2); mipmap: true; width: 26; height: 26; anchors.verticalCenter: parent.verticalCenter }
            T { visible: !Theme.mac; anchors.left: parent.left; anchors.leftMargin: 56; text: "Ceibo Store"; font.pixelSize: 13; anchors.verticalCenter: parent.verticalCenter }
        }
        Rectangle {
            id: side
            anchors.left: parent.left
            y: top.height
            width: Theme.mac ? 236 : 76
            height: parent.height - top.height - dock.height
            color: Theme.side
            Rectangle { visible: Theme.mac; anchors.right: parent.right; width: 1; height: parent.height; color: Theme.line }
            Row {
                visible: Theme.mac
                anchors.left: parent.left; anchors.leftMargin: 18; y: 18; spacing: 10
                Image { source: Theme.logo; sourceSize: Qt.size(width * 2, height * 2); mipmap: true; width: 28; height: 28 }
                T { text: "Ceibo Store"; font.pixelSize: 16; font.weight: Font.Bold; anchors.verticalCenter: parent.verticalCenter }
            }
            Flickable {
                anchors { fill: parent; topMargin: Theme.mac ? 112 : 4; bottomMargin: 8 }
                contentWidth: width
                contentHeight: menu.height
                clip: true
                boundsBehavior: Flickable.StopAtBounds
                Column {
                    id: menu
                    readonly property int start: Theme.mac ? 10 : 5
                    anchors.left: parent.left; anchors.leftMargin: start
                    width: side.width - start * 2
                    spacing: Theme.mac ? 2 : 1
                    component Head: T { visible: Theme.mac; width: parent.width; rightPadding: 10; soft: true; font.pixelSize: 11; font.weight: Font.DemiBold; leftPadding: 10; topPadding: 14; bottomPadding: 4 }
                    NavItem { glyph: "home"; label: Theme.t("Explorar"); current: win.page === "home" || win.page === "category"; onChosen: win.go("home") }
                    NavItem { glyph: "apps"; label: Theme.t("Instaladas"); current: win.page === "installed"; onChosen: win.go("installed") }
                    NavItem { glyph: "update"; label: Theme.t("Actualizaciones"); shortLabel: Theme.t("Actualizar"); badge: ceibo.updates.length; current: win.page === "updates"; onChosen: win.go("updates") }
                    Head { text: Theme.t("INSTALAR POR TU CUENTA") }
                    NavItem { glyph: "box"; label: "AppImage"; current: win.page === "appimage"; onChosen: win.go("appimage") }
                    NavItem { glyph: "file"; label: Theme.t("Instalar programas"); shortLabel: Theme.t("Archivos"); current: win.page === "files"; onChosen: win.go("files") }
                    NavItem { glyph: "terminal"; label: Theme.t("Script web"); current: win.page === "script"; onChosen: win.go("script") }
                    Head { text: Theme.t("GESTOR DE PAQUETES") }
                    NavItem { glyph: "code"; label: Theme.t("Lenguajes"); trailing: win.langsOpen ? "down" : "right"; current: win.page === "lang" && (!Theme.mac || !win.arg.id); onChosen: Theme.mac ? win.langsOpen = !win.langsOpen : win.go("lang", {}) }
                    Repeater {
                        model: Theme.mac && win.langsOpen ? ceibo.languages : []
                        NavItem { required property var modelData; label: modelData.name; current: win.page === "lang" && win.arg.id === modelData.id; onChosen: win.go("lang", modelData) }
                    }
                    Head { text: Theme.t("CONFIGURACIÓN") }
                    NavItem { glyph: "sources"; label: Theme.t("Orígenes"); current: win.page === "sources"; onChosen: win.go("sources") }
                    NavItem { glyph: "settings"; label: Theme.t("Ajustes"); badge: ceibo.updater.waiting ? 1 : 0; current: win.page === "settings"; onChosen: win.go("settings") }
                }
            }
        }
        Field {
            id: search
            glyph: "search"
            placeholderText: Theme.t("Buscar apps")
            anchors.left: parent.left; anchors.leftMargin: Theme.mac ? 14 : Math.max(180, (stage.width - width) / 2)
            y: Theme.mac ? 62 : 10
            width: Theme.mac ? 208 : Math.min(460, stage.width - 360)
            onTextEdited: win.typed(text)
            onPressed: win.resume()
            onAccepted: win.resume()
            Keys.onEscapePressed: { text = ""; win.typed("") }
        }
        Rectangle {
            anchors { left: side.right; right: parent.right }
            y: top.height
            height: side.height
            color: Theme.page
            radius: Theme.mac ? 0 : 8
            Btn { id: backBtn; visible: win.trail.length > 0 && (win.page === "app" || win.page === "category"); anchors.left: parent.left; anchors.leftMargin: Theme.pad - 10 + (view.item && view.item.offset || 0); y: 12; flatLook: true; glyph: "back"; text: Theme.t("Volver"); onClicked: win.back() }
            Loader { id: view; anchors.fill: parent; anchors.topMargin: backBtn.visible ? 40 : 0 }
        }
        JobDock { id: dock; width: parent.width; anchors.bottom: parent.bottom; onTerminal: (job) => term.show(job) }
        TerminalView { id: term }

        LanguageScreen { anchors.fill: parent; z: 40; visible: ceibo.needsLanguage }
    }

    // Elegir origen
    Dialog1 {
        id: chooser
        title: Theme.t("¿Desde dónde quieres instalar %1?", ceibo.app.name || "")
        readonly property var options: (ceibo.app.origins || []).filter(function(o) { return !o.installed })
        Repeater {
            model: chooser.options
            Rectangle {
                id: option
                required property var modelData
                required property int index
                width: parent.width; height: texts.height + 24
                radius: Theme.mac ? 12 : 6
                color: tap.hovered ? Theme.cardHover : Theme.card
                border.width: activeFocus ? 2 : 1; border.color: activeFocus ? Theme.accent : Theme.line
                activeFocusOnTab: true
                function pick() { chooser.close(); ceibo.install(ceibo.app.key, modelData.backend) }
                Keys.onReturnPressed: pick()
                Accessible.role: Accessible.Button; Accessible.name: Theme.t("Instalar") + ": " + modelData.label
                HoverHandler { id: tap; cursorShape: Qt.PointingHandCursor }
                TapHandler { onTapped: option.pick() }
                Column {
                    id: texts
                    anchors.horizontalCenter: parent.horizontalCenter; y: 12; width: parent.width - 28; spacing: 3
                    Row {
                        spacing: 8
                        T { text: option.modelData.label; font.weight: Font.DemiBold }
                        Chip { visible: option.index === 0 && !option.modelData.community; text: Theme.t("Recomendado"); ink: Theme.link }
                        Chip { visible: option.modelData.community; text: Theme.t("Comunidad") }
                        Chip { visible: option.modelData.outdated; text: Theme.t("Desactualizado"); ink: Theme.red }
                    }
                    T { text: option.modelData.pkg + (option.modelData.version ? "  ·  " + option.modelData.version : "") + (option.modelData.votes >= 0 ? "  ·  " + Theme.t("%1 votos", option.modelData.votes) : ""); soft: true; font.pixelSize: 12; width: parent.width }
                    T { visible: option.modelData.community && text; text: option.modelData.summary; soft: true; font.pixelSize: 12; width: parent.width }
                    Btn { anchors.left: parent.left; visible: option.modelData.backend === "aur"; flatLook: true; implicitHeight: 26; leftPadding: 0; text: Theme.t("Ver receta (PKGBUILD)"); onClicked: { recipe.text = ceibo.recipe(option.modelData.pkg); recipe.open() } }
                }
            }
        }
        T { visible: ceibo.appBusy; text: Theme.t("Buscando otros orígenes…"); soft: true; width: parent.width }
        T { visible: !ceibo.appBusy && !chooser.options.length; text: Theme.t("Ninguno de tus orígenes activos la tiene. Puedes activar más en «Orígenes»."); soft: true; width: parent.width; wrapMode: Text.WordWrap }
        buttons: Btn { text: Theme.t("Cancelar"); onClicked: chooser.close() }
    }
    Dialog1 {
        id: recipe
        property string text: ""
        title: Theme.t("Receta del paquete")
        width: Math.min(win.width - 60, 820)
        Rectangle {
            width: parent.width; height: Math.min(460, win.height - 220); color: Theme.screen; radius: 8; clip: true
            ScrollView { anchors.fill: parent; anchors.margins: 6; TextArea { readOnly: true; text: recipe.text; textFormat: TextEdit.PlainText; color: "#e8e8e8"; font.family: Theme.mono; font.pixelSize: 12; background: null } }
        }
        buttons: Btn { text: Theme.t("Cerrar"); onClicked: recipe.close() }
    }
    // Confirmaciones
    Dialog1 {
        id: consent
        property string key: ""
        property string text: ""
        property bool answered: false
        // Los orígenes de la comunidad se informan; el triángulo queda para lo que sí puede dañar algo.
        glyph: ["aur", "copr", "rpmfusion", "snap", "lang"].indexOf(key) < 0 ? "warn" : ""
        T { text: consent.text; width: parent.width; wrapMode: Text.WordWrap; lineHeight: 1.2 }
        buttons: [
            Btn { text: Theme.t("Cancelar"); onClicked: consent.close() },
            Btn { primary: true; text: Theme.t("Continuar"); onClicked: { consent.answered = true; consent.close() } }
        ]
        onClosed: ceibo.answerConsent(key, answered)
    }
    Dialog1 {
        id: removal
        property string what: ""
        title: Theme.t("¿Quitar %1?", what)
        T { text: Theme.t("Se desinstalará de tu equipo. Tus documentos no se borran."); soft: true; width: parent.width; wrapMode: Text.WordWrap }
        buttons: [
            Btn { text: Theme.t("Cancelar"); onClicked: removal.close() },
            Btn { danger: true; text: Theme.t("Quitar"); onClicked: { removal.close(); if (win.onRemove) win.onRemove() } }
        ]
    }
    Dialog1 {
        id: shortcut
        property string rid: ""
        property string what: ""
        title: Theme.t("¿Crear un acceso directo en el escritorio?")
        T { text: Theme.t("%1 ya está en tu menú de aplicaciones.", shortcut.what); soft: true; width: parent.width; wrapMode: Text.WordWrap }
        buttons: [
            Btn { text: Theme.t("No"); onClicked: shortcut.close() },
            Btn { primary: true; text: Theme.t("Sí, crear"); onClicked: { ceibo.createShortcut(shortcut.rid); shortcut.close() } }
        ]
    }
    Rectangle {
        id: note
        scale: Theme.zoom
        transformOrigin: Item.Top
        property bool bad: false
        visible: opacity > 0
        opacity: 0
        z: 50
        anchors.horizontalCenter: parent.horizontalCenter
        y: 18
        width: Math.min(message.implicitWidth + 36, win.width - 80); height: message.height + 22
        radius: Theme.mac ? 14 : 6
        color: Theme.dark ? "#f0f0f2" : "#26262a"
        T { id: message; anchors.centerIn: parent; width: Math.min(implicitWidth, win.width - 116); color: note.bad ? (Theme.dark ? "#a3150f" : "#ff9d99") : (Theme.dark ? "#1b1b1d" : "#ffffff"); wrapMode: Text.WordWrap }
        Behavior on opacity { NumberAnimation { duration: 160 } }
        Timer { id: hide; interval: 5000; onTriggered: note.opacity = 0 }
    }
    Connections {
        target: ceibo
        function onToast(text, bad) { message.text = text; note.bad = bad; note.opacity = 1; hide.restart() }
        function onAskConsent(key, title, text) { consent.key = key; consent.title = title; consent.text = text; consent.answered = false; consent.open() }
        function onAskShortcut(rid, name) { shortcut.rid = rid; shortcut.what = name; shortcut.open() }
        function onAskTerminal(job) { if (!term.visible) term.show(job) }
    }
}
