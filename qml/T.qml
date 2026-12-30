import QtQuick

// Texto base: siempre plano, porque muchas descripciones llegan de Internet.
Text {
    property bool soft: false
    color: soft ? Theme.soft : Theme.text
    horizontalAlignment: Text.AlignLeft         // en árabe Qt lo refleja a la derecha
    font.family: Theme.font
    font.pixelSize: 14
    textFormat: Text.PlainText
    elide: wrapMode === Text.NoWrap ? Text.ElideRight : Text.ElideNone
}
