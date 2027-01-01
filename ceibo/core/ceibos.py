"""Archivo maestro de CeibOS: /etc/ceibos/system.conf.

Solo usa la biblioteca estándar: puede copiarse tal cual a otros programas de CeibOS.
No existe una variable de entorno para cambiar la ruta ni los valores: el usuario podría modificarla.
"""
import os
import stat
from pathlib import Path

FILE = Path("/etc/ceibos/system.conf")
OWNER = 0                   # solo vale si es de root y nadie más puede escribirlo
THEMES = ("light", "dark", "oled", "catppuccin")
FLAVORS = ("latte", "frappe", "macchiato", "mocha")
ACCENTS = ("rosewater", "flamingo", "pink", "mauve", "red", "maroon", "peach", "yellow", "green", "teal", "sky", "sapphire",
           "blue", "lavender")


def read():
    """{variable: valor}. Vacío si no existe, no se entiende o lo pudo escribir alguien que no sea root."""
    try:
        with open(FILE, encoding="utf-8") as file:
            info = os.fstat(file.fileno())
            if not stat.S_ISREG(info.st_mode) or info.st_uid != OWNER or info.st_mode & 0o022:
                return {}
            lines = file.read(65536).splitlines()
    except (OSError, UnicodeDecodeError):
        return {}
    pairs = (line.partition("=") for line in lines if not line.lstrip().startswith("#"))
    return {key.strip(): value.strip().strip("\"'") for key, sep, value in pairs if sep}


def language(values=None):
    return (read() if values is None else values).get("CEIBOS_LANG", "")


def theme(values=None):
    """{"theme", "flavor", "accent"}, o {} si el tema del sistema está apagado o no es válido."""
    values = {k: v.lower() for k, v in (read() if values is None else values).items()}
    name = values.get("CEIBOS_THEME", "")
    if values.get("CEIBOS_SYSTEM_THEME") != "on" or name not in THEMES:
        return {}
    flavor, accent = values.get("CEIBOS_CATPPUCCIN_FLAVOR"), values.get("CEIBOS_CATPPUCCIN_ACCENT")
    return {"theme": name, "flavor": flavor if flavor in FLAVORS else "mocha", "accent": accent if accent in ACCENTS else "mauve"}
