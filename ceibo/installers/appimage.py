"""AppImage: mover a ~/Applications, dar permiso, crear lanzador."""
import os
import re
import shutil
import struct
import subprocess
import tempfile
from pathlib import Path

from ..core.i18n import _
from ..core.steps import Step
from ..core.system import CACHE, HOME, which
from .common import best_icon, read_desktop, save_icon, uninstall, write_desktop

FOLDER = HOME / "Applications"


def elf_size(path):
    """Donde termina el arranque ELF empieza el sistema de archivos de la AppImage."""
    with open(path, "rb") as stream:
        head = stream.read(64)
    if head[:4] != b"\x7fELF" or head[4] != 2:
        return 0
    end = "<" if head[5] == 1 else ">"
    offset, = struct.unpack_from(end + "Q", head, 0x28)
    size, count = struct.unpack_from(end + "HH", head, 0x3A)
    return offset + size * count


def inspect(path):
    path = Path(path)
    if not path.is_file():
        raise ValueError(_("No encuentro ese archivo."))
    with open(path, "rb") as stream:
        head = stream.read(1 << 20)
    if head[:4] != b"\x7fELF" or not (head[8:10] == b"AI" or path.suffix.lower() == ".appimage"):
        raise ValueError(_("Este archivo no es una AppImage válida."))
    machine = {0x3E: "x86_64", 0xB7: "aarch64", 0x03: "i686", 0x28: "armv7l"}.get(int.from_bytes(head[18:20], "little"))
    if machine and machine != os.uname().machine and (machine, os.uname().machine) != ("i686", "x86_64"):
        raise ValueError(_("Esta AppImage es para otro tipo de procesador (%1).", machine))
    title = re.sub(r"[-_.]?(x86_64|amd64|aarch64|arm64|x64|linux)\b", "", path.stem, flags=re.I)
    title = re.sub(r"[-_ ]v?\d[\w.+-]*$", "", title).strip("-_. ") or path.stem
    return {"kind": "appimage", "path": str(path), "name": title, "size": path.stat().st_size,
            "fuse2": b"libfuse.so.2" in head[:elf_size(path) or None]}


def _extract(path, folder, log):
    """Saca lanzador e icono. Prefiere unsquashfs porque así no se ejecuta la AppImage."""
    offset = elf_size(path)
    wanted = ["*.desktop", ".DirIcon", "*.png", "*.svg", "usr/share/icons"]
    if which("unsquashfs") and offset:
        dest = Path(folder) / "raiz"
        for i, group in enumerate((wanted, ["usr/share/icons", "usr/share/applications"])):
            subprocess.run([which("unsquashfs"), "-q", "-n", "-f", "-o", str(offset), "-d", str(dest), str(path), *group],
                           capture_output=True, timeout=120)
            if i == 0 and list(dest.glob("*.desktop")):
                break
        if dest.is_dir():
            return dest
    for pattern in ("*.desktop", ".DirIcon", "*.png", "*.svg"):
        subprocess.run([str(path), "--appimage-extract", pattern], cwd=folder, capture_output=True, timeout=120)
    return Path(folder) / "squashfs-root"


def steps(info, registry, deps, done):
    source = Path(info["path"])

    def work(log):
        FOLDER.mkdir(parents=True, exist_ok=True)
        target = FOLDER / re.sub(r"[^\w.+-]+", "-", source.name)
        old = next((e for e in registry.all() if e["kind"] == "appimage" and e["name"] == info["name"]), None)
        if source.resolve() != target.resolve():
            if target.exists() and not (old and str(target) in old["files"]):
                raise ValueError(_("Ya existe %1. Cámbiale el nombre o bórralo antes de continuar.", target))
            shutil.move(str(source), target)
            log(_("Movido a %1", target))
        target.chmod(target.stat().st_mode | 0o755)
        log(_("Permiso de ejecución activado (chmod +x)"))
        CACHE.mkdir(parents=True, exist_ok=True)
        base, icon, args = {}, "", "%U"
        with tempfile.TemporaryDirectory(dir=CACHE) as tmp:
            root = _extract(target, tmp, log)
            launcher = next(iter(sorted(root.glob("*.desktop"))), None) if root.is_dir() else None
            if launcher and launcher.is_file():
                base = read_desktop(launcher)
                args = " ".join(base.get("Exec", "").split()[1:]) or "%U"
            image = root / ".DirIcon"
            image = image if image.is_file() and image.stat().st_size else best_icon(root, base.get("Icon", "")) if root.is_dir() else None
            if image:
                icon = save_icon(info["name"], image)
        if old:
            uninstall({"files": [f for f in old["files"] if f not in (str(target), str(icon))]}, log)
        name = base.get("Name") or info["name"]
        file = write_desktop(info["name"], name, target, icon, base, args)
        log(_("Lanzador creado en %1", file))
        done(registry.add(kind="appimage", name=info["name"], title=name, icon=str(icon), summary=base.get("Comment", "AppImage"),
                          desktop=str(file), run=str(target), files=[str(target), str(file), *([str(icon)] if icon else [])]))

    before = []
    if info["fuse2"] and not _has_fuse2():
        before = deps.need("libfuse2")
    return [*before, Step(_("Instalar %1", info['name']), func=work)]


def _has_fuse2():
    import ctypes.util
    return bool(ctypes.util.find_library("fuse")) or any(
        next(Path(p).glob("libfuse.so.2*"), None) for p in ("/usr/lib", "/usr/lib64", "/lib/x86_64-linux-gnu", "/usr/lib/x86_64-linux-gnu"))
