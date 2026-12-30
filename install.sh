#!/bin/sh
# Instala o actualiza Ceibo Store para tu usuario, sin permisos de administrador.
set -eu
here=$(dirname "$(readlink -f "$0")")
share="${XDG_DATA_HOME:-$HOME/.local/share}"
dest="$share/ceibo-store/app"
bin="$HOME/.local/bin"

if [ "$(id -u)" = 0 ] && [ -z "${CEIBO_ALLOW_ROOT:-}" ]; then
    echo "No lo ejecutes como administrador: se instala solo para tu usuario." >&2; exit 1
fi
portable=
if [ -x "$here/python/bin/python3" ] && "$here/python/bin/python3" -s -c 'import PySide6.QtCore' 2>/dev/null; then
    portable=1              # versión portátil: no hace falta descargar nada
else
    command -v python3 >/dev/null || { echo "Falta python3. Instálalo con el gestor de tu distro." >&2; exit 1; }
    python3 -c 'import sys; sys.exit(sys.version_info < (3, 10))' || { echo "Hace falta Python 3.10 o posterior." >&2; exit 1; }
fi

echo "Copiando Ceibo Store en $dest"
icons="$share/icons/hicolor"
mkdir -p "$dest" "$bin" "$share/applications" "$icons/256x256/apps"
cp -r "$here/ceibo" "$here/qml" "$here/data" "$here/ceibo-store" "$here/uninstall.sh" "$dest/"
chmod +x "$dest/ceibo-store" "$dest/uninstall.sh"

if [ -n "$portable" ]; then
    cp -r "$here/python" "$dest/"
    QT_QPA_PLATFORM=offscreen "$dest/ceibo-store" --check 2>"$dest/check.log" | grep -qx ok || {
        echo "La interfaz no pudo iniciar. Detalle:" >&2; cat "$dest/check.log" >&2; exit 1; }
else
    py="$dest/.venv/bin/python"
    if ! "$py" -c 'import pip' 2>/dev/null; then
        python3 -m venv --system-site-packages "$dest/.venv" >/dev/null 2>&1 || {
            echo "Falta el módulo venv de Python (en Debian y Ubuntu: sudo apt install python3-venv)." >&2; exit 1; }
    fi
    "$py" -c 'import pyte' 2>/dev/null || "$py" -m pip install -q --disable-pip-version-check pyte
    check() { (cd "$dest" && QT_QPA_PLATFORM=offscreen "$py" -m ceibo --check 2>"$dest/check.log" | grep -qx ok); }
    if ! check; then
        echo "Descargando la interfaz (Qt). Son unos 100 MB y solo pasa una vez…"
        "$py" -m pip install -q --disable-pip-version-check PySide6-Essentials || {
            echo "No hay una versión de Qt lista para este sistema. Instala PySide6 desde tu distro y repite." >&2; exit 1; }
        check || { echo "La interfaz no pudo iniciar. Detalle:" >&2; cat "$dest/check.log" >&2; exit 1; }
    fi
fi

ln -sf "$dest/ceibo-store" "$bin/ceibo-store"
cp "$here/data/ceibo-store.png" "$icons/256x256/apps/"
[ ! -e "$icons/scalable/apps/ceibo-store.svg" ] || unlink "$icons/scalable/apps/ceibo-store.svg"     # logo de versiones anteriores
sed "s|@EXEC@|\"$dest/ceibo-store\"|" "$here/data/ceibo-store.desktop" > "$share/applications/ceibo-store.desktop"
command -v update-desktop-database >/dev/null && update-desktop-database "$share/applications" 2>/dev/null || true
echo "Listo. Búscala en tu menú como «Ceibo Store» o ejecuta: $bin/ceibo-store"
