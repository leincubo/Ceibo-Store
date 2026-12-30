"""Piezas comunes: menú de aplicaciones, iconos y enlaces. Nunca pisa archivos ajenos."""
import os
import re
import shutil
from pathlib import Path

from ..core.i18n import _
from ..core.system import LOCAL_BIN, OPT, USER_SHARE, desktop_dir, out, slug, which

APPS = USER_SHARE / "applications"
ICONS = USER_SHARE / "icons/ceibo"


def quote_exec(path):
    return '"' + re.sub(r'(["`$\\])', r"\\\1", str(path)).replace("%", "%%") + '"'


def read_desktop(path):
    """Sección [Desktop Entry] como diccionario ordenado."""
    data, inside = {}, False
    for line in Path(path).read_text(errors="replace").splitlines():
        if line.startswith("["):
            inside = line.strip() == "[Desktop Entry]"
        elif inside and "=" in line and not line.startswith("#"):
            key, _, value = line.partition("=")
            data[key.strip()] = value.strip()
    return data


def write_desktop(name, title, target, icon="", base=None, args="%U", terminal=False):
    """Crea ~/.local/share/applications/ceibo-NOMBRE.desktop y devuelve su ruta."""
    entry = {"Type": "Application", "Name": title}
    for key, value in (base or {}).items():
        if re.match(r"(Name|GenericName|Comment|Keywords)(\[|$)|^(Categories|MimeType|StartupWMClass|StartupNotify|Terminal)$", key):
            entry[key] = value
    entry.setdefault("Categories", "Utility;")
    entry.update({"Exec": f"{quote_exec(target)} {args}".strip(), "TryExec": str(target)})
    if terminal:
        entry["Terminal"] = "true"
    if icon:
        entry["Icon"] = str(icon)
    APPS.mkdir(parents=True, exist_ok=True)
    file = APPS / f"ceibo-{slug(name)}.desktop"
    clean = {k: str(v).replace("\n", " ") for k, v in entry.items()}
    file.write_text("[Desktop Entry]\n" + "".join(f"{k}={v}\n" for k, v in clean.items()) + "X-Ceibo=true\n")
    if which("update-desktop-database"):
        out(["update-desktop-database", str(APPS)], 20)
    return file


def save_icon(name, source):
    source = Path(source).resolve()
    ICONS.mkdir(parents=True, exist_ok=True)
    head = source.read_bytes()[:256]
    ext = ".png" if head.startswith(b"\x89PNG") else ".svg" if b"<svg" in head or b"<?xml" in head else source.suffix or ".png"
    file = ICONS / f"{slug(name)}{ext}"
    shutil.copyfile(source, file)
    return file


def best_icon(folder, hint=""):
    """El icono más grande cuyo nombre se parezca al programa."""
    folder = Path(folder)
    if hint.startswith("/"):
        hint = Path(hint).name
    hint = re.sub(r"\.(png|svg|xpm)$", "", hint)
    best, score = None, 0
    for file in folder.rglob("*"):
        if file.suffix not in (".png", ".svg") or not file.is_file():
            continue
        try:
            if not folder.resolve() in file.resolve().parents:
                continue
            size = 512 if file.suffix == ".svg" else _png_width(file)
        except OSError:
            continue
        value = size + (4000 if hint and file.stem == hint else 2000 if hint and hint.lower() in file.stem.lower() else 0)
        value += 800 if re.search(r"icon|logo", file.stem, re.I) else 0
        value += 500 if "/apps/" in str(file) or file.parent == folder else 0
        if value > score and (size >= 32):
            best, score = file, value
    return best if score > 1000 else None


def _png_width(file):
    with open(file, "rb") as stream:
        head = stream.read(24)
    width, height = int.from_bytes(head[16:20], "big"), int.from_bytes(head[20:24], "big")
    return min(width, 512) if head[:4] == b"\x89PNG" and 0.8 < width / max(height, 1) < 1.25 else 0


def link_bin(target, name=None):
    """Enlace en ~/.local/bin; devuelve None si ya hay algo ajeno con ese nombre."""
    LOCAL_BIN.mkdir(parents=True, exist_ok=True)
    link = LOCAL_BIN / (name or Path(target).name)
    if link.is_symlink() and OPT in Path(os.readlink(link)).parents:
        link.unlink()
    elif link.exists() or link.is_symlink():
        return None
    link.symlink_to(target)
    return link


def add_shortcut(desktop_file):
    """Copia el lanzador al escritorio y lo marca como de confianza."""
    folder = desktop_dir()
    folder.mkdir(parents=True, exist_ok=True)
    copy = folder / Path(desktop_file).name
    shutil.copyfile(desktop_file, copy)
    copy.chmod(0o755)
    if which("gio"):
        out(["gio", "set", str(copy), "metadata::trusted", "true"], 5)
    return copy


def uninstall(entry, log):
    """Borra solo lo anotado en el registro."""
    home = Path.home().resolve()
    for name in entry.get("files", []):
        file = Path(name)
        if file.is_symlink() or file.is_file():
            file.unlink()
            log(_("Borrado: %1", file))
    for name in entry.get("dirs", []):
        folder = Path(name)
        if folder.is_dir() and not folder.is_symlink() and OPT in folder.parents and home in folder.resolve().parents:
            shutil.rmtree(folder)
            log(_("Borrado: %1", folder))
