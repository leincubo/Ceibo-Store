#!/bin/sh
# Quita Ceibo Store del menú. Las carpetas las borras tú, para que nada se elimine por error.
set -eu
share="${XDG_DATA_HOME:-$HOME/.local/share}"
unlink "$HOME/.local/bin/ceibo-store" || true
unlink "$share/applications/ceibo-store.desktop" || true
unlink "$share/icons/hicolor/256x256/apps/ceibo-store.png" || true
echo "Ceibo Store ya no está en tu menú. Los programas que instalaste siguen ahí."
echo "Para terminar, borra a mano estas carpetas de $share/ceibo-store: versions, runtime, venv y app"
echo "Tus ajustes y la lista de instalados están en: $share/ceibo-store y ${XDG_CONFIG_HOME:-$HOME/.config}/ceibo-store"
