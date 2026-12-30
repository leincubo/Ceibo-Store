import QtQuick
import QtQuick.Controls.Basic

PageBase {
    id: page
    property var arg: ({})
    readonly property bool image: arg.mode === "appimage"
    readonly property var file: ceibo.file
    centered: true
    title: image ? Theme.t("Instalador de AppImages") : Theme.t("Instalar programas")
    subtitle: image ? Theme.t("Instala una AppImage: Ceibo la guarda en ~/Applications, le da permiso y la agrega a tu menú de aplicaciones.")
                    : Theme.t("Abre paquetes .deb y .rpm, programas comprimidos (.tar.gz, .tar.xz, .tar.zst…) o código fuente para compilar.")
    Component.onDestruction: ceibo.closeFile()

    DropZone {
        visible: !page.file.kind && !page.file.busy
        text: page.image ? Theme.t("Arrastra aquí una AppImage") : Theme.t("Arrastra aquí un archivo")
        filters: page.image ? ["AppImage (*.AppImage *.appimage)", "* (*)"]
                            : [Theme.t("Archivos") + " (*.deb *.rpm *.zst *.gz *.tgz *.xz *.bz2 *.tar *.flatpakref *.flatpak)", "* (*)"]
        onPicked: (url) => ceibo.openFile(url, page.image)
    }
    T { visible: page.file.busy === true; text: Theme.t("Revisando el archivo…"); soft: true; width: parent.width }
    T { visible: (page.file.error || "") !== ""; text: page.file.error || ""; color: Theme.red; width: parent.width; wrapMode: Text.WordWrap }

    Panel {
        visible: (page.file.kind || "") !== ""
        gap: 16
        Row {
            spacing: 16
            width: parent.width
            AppIcon { size: 56; name: page.file.name || "" }
            Column {
                spacing: 4
                width: parent.width - 72
                T { text: page.file.name || ""; font.pixelSize: 19; font.weight: Font.DemiBold; width: parent.width }
                T { text: (page.image ? "AppImage" : page.file.label || "AppImage") + "  ·  " + ((page.file.size || 0) / 1048576).toFixed(1) + " MB"; soft: true; width: parent.width }
            }
        }
        T { visible: (page.file.blocked || "") !== ""; text: page.file.blocked || ""; color: Theme.amber; width: parent.width; wrapMode: Text.WordWrap }
        T { visible: page.file.kind === "appimage"; text: Theme.t("El archivo se moverá de su carpeta actual a ~/Applications."); soft: true; width: parent.width; wrapMode: Text.WordWrap }
        Column {
            visible: (page.file.programs || []).length > 1 && !page.file.build
            width: parent.width
            spacing: 6
            T { text: Theme.t("Programa que se abrirá"); width: parent.width }
            ComboBox { id: main; anchors.left: parent.left; width: 420; model: page.file.programs || []; font.family: Theme.font }
        }
        Column {
            visible: (page.file.build || "") !== ""
            width: parent.width
            spacing: 6
            T { text: Theme.t("Se compilará en tu equipo. Puede tardar, y si falta alguna librería el proceso lo dirá en la terminal."); soft: true; width: parent.width; wrapMode: Text.WordWrap }
            T { text: Theme.t("Opciones de configuración (opcional)"); width: parent.width }
            Field { id: options; LayoutMirroring.enabled: false; width: parent.width; font.family: Theme.mono; placeholderText: page.file.build === "cmake" ? "-DOPTION=ON" : "--enable-option" }
        }
        Row {
            anchors.left: parent.left
            spacing: 10
            Btn { visible: !page.file.blocked; primary: true; text: page.file.build ? Theme.t("Compilar e instalar") : Theme.t("Instalar"); onClicked: ceibo.installFile(main.currentText || (page.file.programs || [""])[0] || "", options.text) }
            Btn { visible: (page.file.blocked || "") !== ""; primary: true; glyph: "search"; text: Theme.t("Buscar en la tienda"); onClicked: win.find(page.file.name) }
            Btn { text: Theme.t("Cancelar"); onClicked: ceibo.closeFile() }
        }
    }
}
