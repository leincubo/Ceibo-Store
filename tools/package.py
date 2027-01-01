"""Crea en dist/ la versión para otros PC, con Python y Qt incluidos:

  CeiboStore-VERSIÓN-x86_64/ y .tar.gz    carpeta que se abre sin instalar, o se instala con install.sh
  CeiboStore-VERSIÓN-update-ID.tar.gz     solo Ceibo, para el actualizador (se sube también al release)
  CeiboStore-VERSIÓN-x86_64.AppImage      un solo archivo

  .venv/bin/python tools/package.py

Descarga en .sandbox/dl lo que falte. Para la AppImage hace falta mksquashfs (squashfs-tools).
No reemplaza nada de dist/: las versiones anteriores se conservan.
"""
import hashlib, re, shutil, subprocess, sys, tarfile, tempfile, urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
DL, VERSION = ROOT / ".sandbox/dl", re.search(r'"([\d.]+)"', (ROOT / "ceibo/__init__.py").read_text())[1]
PYTHON = ("https://github.com/astral-sh/python-build-standalone/releases/download/20261215/"
          "cpython-3.13.18%2B20261215-x86_64-unknown-linux-gnu-install_only_stripped.tar.gz",
          "ff74eb4cbfedf13968cb04545b4626bbcd1c05bf976f7dbaa625cb5143ef44b7")
RUNTIME = ("https://github.com/AppImage/type2-runtime/releases/download/20251108/runtime-x86_64",
           "2fca8b443c92510f1483a883f60061ad09b46b978b2631c807cd873a47ec260d")
WHEELS = ["PySide6-Essentials", "pyte", "PyYAML"]
# Lo que Ceibo no usa: herramientas de desarrollo, pruebas de Python y Tk.
TRIM_PY = ["lib/python3.13/test", "lib/python3.13/idlelib", "lib/python3.13/tkinter", "lib/python3.13/turtledemo",
           "lib/python3.13/ensurepip", "lib/tcl9.0", "lib/tcl9", "lib/tk9.0", "lib/tcl8.6", "lib/tk8.6", "include", "share"]
TRIM_QT = ["Qt/translations", "Qt/metatypes", "include", "typesystems", "glue", "doc", "scripts", "Qt/plugins/designer", "Qt/qml/QtTest",
           "assistant", "designer", "linguist", "lupdate", "lrelease", "qmlls", "qmllint", "qmlformat", "balsam", "balsamui", "svgtoqml", "qsb"]


def fetch(name, source):
    file = DL / name
    if not file.exists():
        urllib.request.urlretrieve(source[0], file)
    if hashlib.sha256(file.read_bytes()).hexdigest() != source[1]:
        sys.exit(f"La descarga de {name} no coincide con su firma.")
    return file


def appimage(folder, target):
    """Un solo archivo: arrancador oficial de AppImage + carpeta comprimida."""
    runtime = fetch("runtime-x86_64", RUNTIME)
    with tempfile.TemporaryDirectory(dir=ROOT / ".sandbox") as tmp:
        app = Path(tmp) / "AppDir"
        shutil.copytree(folder, app)
        drop(app, ["install.sh", "uninstall.sh", "LEEME.txt", "runtime.id"])
        (app / "AppRun").symlink_to("ceibo-store")
        (app / ".DirIcon").symlink_to("ceibo-store.png")
        shutil.copyfile(ROOT / "data/ceibo-store.png", app / "ceibo-store.png")
        entry = (ROOT / "data/ceibo-store.desktop").read_text().replace("@EXEC@", "ceibo-store")
        (app / "ceibo-store.desktop").write_text(entry + f"X-AppImage-Version={VERSION}\n")
        # Es de solo lectura: el Python ya va compilado para que abra rápido.
        subprocess.run([app / "python/bin/python3", "-I", "-B", "-m", "compileall", "-q", "--invalidation-mode", "unchecked-hash",
                        "-s", str(app), "-p", "/ceibo", str(app)], check=False, stdout=subprocess.DEVNULL)
        image = Path(tmp) / "image"
        subprocess.run(["mksquashfs", app, image, "-root-owned", "-noappend", "-quiet", "-no-progress", "-comp", "zstd",
                        "-Xcompression-level", "19", "-b", "256K"], check=True)
        with open(target, "wb") as out:
            for part in (runtime, image):
                with open(part, "rb") as src:
                    shutil.copyfileobj(src, out)
    target.chmod(0o755)
    print(target, target.stat().st_size >> 20, "MB")


def drop(base, names):
    for name in names:
        path = base / name
        assert base in path.parents
        if path.is_dir():
            shutil.rmtree(path)
        elif path.exists():
            path.unlink()


def runtime_id(python):
    """Cambia solo si cambian Python, Qt o las bibliotecas incluidas."""
    total = hashlib.sha256()
    for file in sorted(p for p in python.rglob("*") if p.is_file() and "__pycache__" not in p.parts and p.name not in ("RECORD", "INSTALLER", "REQUESTED")):
        total.update(f"{file.relative_to(python)}\0{hashlib.sha256(file.read_bytes()).hexdigest()}\n".encode())
    return total.hexdigest()[:12]


def main():
    dest = ROOT / "dist" / f"CeiboStore-{VERSION}-x86_64"
    if dest.exists():
        sys.exit(f"Ya existe {dest}. Muévela o bórrala antes de crear otra.")
    DL.mkdir(parents=True, exist_ok=True)
    archive = fetch("python.tar.gz", PYTHON)
    dest.mkdir(parents=True)
    with tarfile.open(archive) as tar:
        tar.extractall(dest, filter="tar")
    python = dest / "python"
    wheels = ["--no-index", "--find-links", str(DL / "wheels")] if (DL / "wheels").is_dir() else []
    # El Python del paquete se ejecuta con -B: si no, deja archivos compilados con la ruta de este equipo.
    subprocess.run([python / "bin/python3", "-I", "-B", "-m", "pip", "install", "-q", "--no-compile", "--only-binary", ":all:",
                    "--disable-pip-version-check", *wheels, *WHEELS], check=True)
    site = python / "lib/python3.13/site-packages"
    drop(python, TRIM_PY)
    drop(site / "PySide6", TRIM_QT)
    drop(site, [p.name for p in site.glob("pip*")])
    for extra in [*site.rglob("*.pyi"), *(python / "lib").glob("libtcl*"), *(python / "lib").glob("libtk*")]:
        extra.unlink()
    for script in (python / "bin").iterdir():       # solo hace falta el intérprete; los demás guardan la ruta de este equipo
        if not script.name.startswith("python"):
            script.unlink()
    # Qt en X11 necesita estas bibliotecas pequeñas, que Debian y Ubuntu no siempre traen.
    for lib in (DL / "xcb/out").rglob("*.so.*"):
        if not lib.is_symlink():
            name = re.sub(r"(\.so\.\d+).*", r"\1", lib.name)
            shutil.copyfile(lib, site / "PySide6/Qt/lib" / name)
    licenses = dest / "licencias"
    licenses.mkdir()
    for note in (DL / "xcb/out").rglob("copyright"):
        shutil.copyfile(note, licenses / f"{note.parent.name}.txt")
    for note in (ROOT / "tools/licencias").iterdir():
        shutil.copyfile(note, licenses / note.name)
    skip = shutil.ignore_patterns("__pycache__", "*.pyc")
    for name in ("ceibo", "qml", "data"):
        shutil.copytree(ROOT / name, dest / name, ignore=skip)
    for name in ("ceibo-store", "install.sh", "uninstall.sh", "README.md", "LICENSE"):
        shutil.copy2(ROOT / name, dest / name)
    (dest / "LEEME.txt").write_text(f"""Ceibo Store {VERSION}

Probar sin instalar:   ./ceibo-store
Instalar en el menú:   ./install.sh     (solo para tu usuario, sin contraseña)
Quitar del menú:       ./uninstall.sh

Software libre con licencia GPL 3 (LICENSE). Los componentes incluidos conservan la suya (carpeta licencias).

Incluye Python y Qt. Sirve en PC de 64 bits (x86_64) con una distro de 2022 o posterior:
Ubuntu 22.04, Debian 12, Fedora 36, openSUSE Tumbleweed, Arch y derivadas.
Si en Debian o Ubuntu no se abre la ventana: sudo apt install libxkbcommon-x11-0 libegl1
En Alpine y Void musl usa ./install.sh con el Python de la distro.
""")
    ident = runtime_id(python)
    (dest / "runtime.id").write_text(ident + "\n")
    # Actualización pequeña: lo mismo sin Python ni Qt. La usa el actualizador cuando esos no cambiaron.
    small = dest.parent / f"CeiboStore-{VERSION}-update-{ident}.tar.gz"
    subprocess.run(["tar", "-I", "gzip -9", "-cf", small, "-C", dest.parent, f"--exclude={dest.name}/python", f"--exclude={dest.name}/licencias", dest.name], check=True)
    print(small, round(small.stat().st_size / 1e6, 1), "MB")
    subprocess.run(["tar", "-I", "gzip -6", "-cf", f"{dest}.tar.gz", "-C", dest.parent, dest.name], check=True)
    print(dest, Path(f"{dest}.tar.gz").stat().st_size >> 20, "MB")
    appimage(dest, dest.parent / f"{dest.name}.AppImage")


main()
