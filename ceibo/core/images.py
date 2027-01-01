"""Logos locales como archivos normales.

A propósito no se usa QQuickImageProvider ni una fábrica de red en Python: Qt las llama desde sus
propios hilos y eso puede bloquear la ventana (el hilo principal espera a Qt y Qt espera a Python).
"""
import hashlib
import os
import subprocess
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

from .system import CACHE, HOME, USER_SHARE, which

SIZES = ("scalable", "256x256", "128x128", "512x512", "96x96", "64x64", "48x48")
_theme = {}


def _bases():
    found = [USER_SHARE, *map(Path, os.environ.get("XDG_DATA_DIRS", "/usr/local/share:/usr/share").split(":")),
             Path("/usr/share"), Path("/var/lib/flatpak/exports/share"), HOME / ".local/share/flatpak/exports/share"]
    return list(dict.fromkeys(found))


def theme_icon(name):
    """Icono instalado con ese nombre (URL de archivo) o cadena vacía."""
    if name not in _theme:
        _theme[name] = ""
        if name and "/" not in name:
            # Con texto y no con Path: una categoría puede buscar cientos de logos de una vez.
            folders = [f"{b}/icons/{t}/{s}/apps" for b in _bases() for t in ("hicolor", "Adwaita", "breeze") for s in SIZES]
            options = (f"{f}/{name}{e}" for f in [*folders, "/usr/share/pixmaps"] for e in (".svg", ".png"))
            _theme[name] = next((Path(p).as_uri() for p in options if os.path.isfile(p)), "")
    return _theme[name]


def forget_theme():
    _theme.clear()


def jxl_copy(path):
    return CACHE / "jxl" / (hashlib.sha1(path.encode()).hexdigest() + ".png")


def convert_jxl(paths):
    """Arch reparte sus logos en JPEG XL, que Qt no siempre abre: se pasan a PNG una sola vez."""
    todo = [p for p in dict.fromkeys(paths) if not jxl_copy(p).exists()]
    tool = which("djxl")
    if not todo or not tool:
        return 0
    (CACHE / "jxl").mkdir(parents=True, exist_ok=True)

    def one(path):
        final = jxl_copy(path)
        draft = final.with_name(f"{os.getpid()}-{final.name}")
        if subprocess.run([tool, path, str(draft)], capture_output=True, timeout=20).returncode == 0:
            draft.replace(final)
    with ThreadPoolExecutor(4) as pool:
        list(pool.map(one, todo))
    return len(todo)
