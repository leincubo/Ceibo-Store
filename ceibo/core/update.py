"""Actualiza Ceibo Store: busca la versión, la descarga, la prueba y cambia un enlace.

  DATA/versions/0.3.2/          código de cada versión
  DATA/runtime/IDENTIFICADOR/   Python y Qt incluidos, compartidos entre versiones
  DATA/current, DATA/previous   enlaces a la versión en uso y a la anterior

La versión abierta nunca se modifica: si algo falla antes del último paso, todo queda como estaba.
"""
import fcntl
import hashlib
import os
import re
import shutil
import subprocess
import tarfile
import time
import urllib.request
from pathlib import Path

from .. import __version__
from .i18n import _
from .system import ARCH, CACHE, DATA, HOME, UA, get_json, read_json, tls, write_json

REPO = "leincubo/Ceibo-Store"
API = f"https://api.github.com/repos/{REPO}/releases?per_page=30"
FILES = f"https://github.com/{REPO}/releases/download/"
PAGE = f"https://github.com/{REPO}/releases"
CODE = Path(__file__).resolve().parent.parent.parent
VERSIONS, RUNTIME = DATA / "versions", DATA / "runtime"
NAME = re.compile(r"CeiboStore-(\d+(?:\.\d+)+)-(?:update-([0-9a-f]{12})|(x86_64|aarch64))\.tar\.gz")
NUMBER = re.compile(r"\d+(\.\d+)+")
DAY = 24 * 3600


class Canceled(Exception):
    pass


def number(version):
    """0.3.10 es mayor que 0.3.9."""
    return tuple(int(n) for n in version.split("."))


def test_server():
    """Solo para pruebas: un servidor de este mismo equipo que hace de GitHub."""
    url = os.environ.get("CEIBO_UPDATE_TEST", "")
    return url if re.fullmatch(r"http://127\.0\.0\.1:\d+/", url) else ""


def kind(code=CODE):
    """own: instalada por install.sh · system: la trae la distro · loose: AppImage o carpeta suelta."""
    if code.parent == VERSIONS.resolve():
        return "own"
    return "system" if code.is_relative_to("/usr") or code.is_relative_to("/opt") else "loose"


def runtime_id(code=CODE):
    """Identifica el Python y Qt incluidos. Vacío si se usan los del sistema."""
    try:
        return (code / "runtime.id").read_text().strip() if (code / "python").is_dir() else ""
    except OSError:
        return ""


def choose(releases, current=__version__, runtime="", arch=ARCH):
    """La versión que corresponde instalar, o None.

    Hasta la 1.0 vale la pre-release más alta. Cuando exista una estable (1.0 o posterior), solo cuentan las estables.
    Nunca se propone una versión menor.
    """
    found = {}
    for release in releases:
        if release.get("draft"):
            continue
        for asset in release.get("assets", []):
            match = NAME.fullmatch(asset.get("name", ""))
            if not match or (asset.get("state") or "uploaded") != "uploaded" or match[3] not in (None, arch):
                continue
            stable = number(match[1]) >= (1, 0)
            if stable and release.get("prerelease"):
                continue
            entry = found.setdefault(match[1], {"version": match[1], "stable": stable, "page": release.get("html_url") or PAGE, "files": []})
            entry["files"].append({"url": asset["browser_download_url"], "size": asset["size"], "digest": asset.get("digest") or "",
                                   "runtime": match[2] or ""})
    ready = []
    for entry in found.values():
        # La actualización pequeña no trae Python ni Qt: solo sirve si son los mismos, o si se usan los del sistema.
        small = [f for f in entry["files"] if f["runtime"] and (f["runtime"] == runtime or not runtime)]
        full = [f for f in entry["files"] if not f["runtime"]]
        if small or full:
            ready.append({**{k: v for k, v in entry.items() if k != "files"}, **(small or full)[0]})
    if any(e["stable"] for e in ready):
        ready = [e for e in ready if e["stable"]]
    best = max(ready, key=lambda e: number(e["version"]), default=None)
    return best if best and number(best["version"]) > number(current) else None


def find(force=False):
    """Consulta GitHub, como mucho una vez al día salvo que se pida."""
    file = CACHE / "update.json"
    saved = read_json(file, {})
    if force or not 0 <= time.time() - saved.get("time", 0) < DAY:
        keep = ("name", "size", "digest", "state", "browser_download_url")
        releases = [{"draft": r["draft"], "prerelease": r["prerelease"], "html_url": r["html_url"],
                     "assets": [{k: a.get(k) for k in keep} for a in r["assets"]]} for r in get_json(test_server() or API, timeout=12)]
        saved = {"time": time.time(), "releases": releases}
        write_json(file, saved)
    return choose(saved["releases"], runtime=runtime_id())


def download(found, target, progress, canceled):
    """Descarga y comprueba tamaño y huella SHA-256."""
    base = test_server() or FILES
    if not found["url"].startswith(base) or not re.fullmatch(r"sha256:[0-9a-f]{64}", found["digest"]):
        raise ValueError(_("La descarga llegó dañada. No se cambió nada."))
    seen, digest = 0, hashlib.sha256()
    try:
        with urllib.request.urlopen(urllib.request.Request(found["url"], headers={"User-Agent": UA}), timeout=30, context=tls()) as res, \
                open(target, "wb") as out:
            while chunk := res.read(1 << 18):
                if canceled():
                    raise Canceled
                seen += len(chunk)
                if seen > found["size"]:
                    break
                digest.update(chunk)
                out.write(chunk)
                progress(seen / found["size"])
    except OSError as err:
        if getattr(err, "errno", None) == 28:
            raise ValueError(_("No queda espacio en el disco.")) from err
        raise ValueError(_("La descarga se cortó. No se cambió nada.")) from err
    if seen < found["size"]:
        raise ValueError(_("La descarga se cortó. No se cambió nada."))
    if seen != found["size"] or "sha256:" + digest.hexdigest() != found["digest"]:
        raise ValueError(_("La descarga llegó dañada. No se cambió nada."))


def works(folder, version):
    """Abre la versión sin mostrarla para saber si funciona en este equipo."""
    env = {**os.environ, "QT_QPA_PLATFORM": "offscreen"}
    try:
        run = [subprocess.run([str(folder / "ceibo-store"), option], capture_output=True, text=True, timeout=90, env=env, cwd=HOME).stdout.split()
               for option in ("--version", "--check")]
    except (OSError, subprocess.TimeoutExpired):
        return False
    return run == [[version], ["ok"]]


def link(name, target):
    """Cambia un enlace de una sola vez: nunca queda a medias."""
    tmp = DATA / f".{name}.new"
    tmp.unlink(missing_ok=True)
    os.symlink(target, tmp)
    os.replace(tmp, DATA / name)


def target_of(name):
    """Versión a la que apunta un enlace, si sigue existiendo."""
    try:
        version = Path(os.readlink(DATA / name)).name
    except OSError:
        return ""
    return version if NUMBER.fullmatch(version) and (VERSIONS / version / "ceibo-store").is_file() else ""


def switch(version):
    old = target_of("current")
    if old and old != version:
        link("previous", f"versions/{old}")
    link("current", f"versions/{version}")


def unpack(archive, version, stage):
    """Extrae en una carpeta provisional y la deja lista para usarse."""
    if not hasattr(tarfile, "data_filter"):
        raise ValueError(_("Tu versión de Python es muy antigua para actualizar desde aquí."))
    with tarfile.open(archive) as tar:
        tar.extractall(stage, filter="data")        # rechaza rutas y enlaces que salgan de la carpeta
    inside = list(stage.iterdir())
    if len(inside) != 1 or not (inside[0] / "ceibo-store").is_file():
        raise ValueError(_("La descarga llegó dañada. No se cambió nada."))
    folder = inside[0]
    ident = (folder / "runtime.id").read_text().strip() if (folder / "runtime.id").is_file() else ""
    if (folder / "python").is_dir():
        if not re.fullmatch(r"[0-9a-f]{12}", ident):
            raise ValueError(_("La descarga llegó dañada. No se cambió nada."))
        RUNTIME.mkdir(exist_ok=True)
        if (RUNTIME / ident).exists():
            shutil.rmtree(folder / "python")
        else:
            os.rename(folder / "python", RUNTIME / ident)
        os.symlink(f"../../runtime/{ident}", folder / "python")
    elif ident and ident == runtime_id():
        os.symlink(f"../../runtime/{ident}", folder / "python")
    elif (CODE / ".venv").is_dir():
        os.symlink("../../venv", folder / ".venv")
    return folder


def clean(keep):
    """Quita versiones viejas creadas por Ceibo. Conserva la nueva, la anterior y la que está abierta."""
    used = set()
    for folder in VERSIONS.iterdir():
        if folder.is_symlink() or not folder.is_dir():
            continue
        if NUMBER.fullmatch(folder.name) and folder.name not in keep:
            shutil.rmtree(folder, ignore_errors=True)
        elif (folder / "python").is_symlink():
            used.add(Path(os.readlink(folder / "python")).name)
    for folder in RUNTIME.iterdir() if RUNTIME.is_dir() else ():
        if re.fullmatch(r"[0-9a-f]{12}", folder.name) and folder.name not in used and not folder.is_symlink():
            shutil.rmtree(folder, ignore_errors=True)


def install(found, progress=lambda value: None, canceled=lambda: False):
    """Descarga, prueba y activa. progress recibe de 0 a 1 al descargar y -1 al instalar."""
    version = found["version"]
    if kind() != "own" or not NUMBER.fullmatch(version):
        raise ValueError(_("Esta copia no está instalada: descarga la versión nueva a mano."))
    with open(DATA / "update.lock", "w") as lock:
        try:
            fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
        except OSError:
            raise ValueError(_("Otra ventana de Ceibo Store se está actualizando.")) from None
        if shutil.disk_usage(DATA).free < found["size"] * 5:        # comprimida + extraída
            raise ValueError(_("No queda espacio en el disco."))
        final, stage, archive = VERSIONS / version, VERSIONS / ".stage", VERSIONS / ".download"
        try:
            shutil.rmtree(stage, ignore_errors=True)                # restos de un intento interrumpido
            # Si ya estaba (se volvió a la anterior), no hace falta descargarla otra vez.
            if not (final.is_dir() and works(final, version)):
                download(found, archive, progress, canceled)
                progress(-1)
                stage.mkdir()
                folder = unpack(archive, version, stage)
                # La carpeta provisional está un nivel más adentro: los enlaces relativos valen desde la definitiva.
                trial = VERSIONS / ".trial"
                shutil.rmtree(trial, ignore_errors=True)
                os.rename(folder, trial)
                if not works(trial, version):
                    raise ValueError(_("La versión nueva no pudo abrirse. Sigues con la actual."))
                if canceled():
                    raise Canceled
                shutil.rmtree(final, ignore_errors=True)
                os.rename(trial, final)
            switch(version)
        except OSError as err:
            raise ValueError(_("No queda espacio en el disco.") if err.errno == 28 else str(err)) from err
        except (tarfile.TarError, EOFError) as err:
            raise ValueError(_("La descarga llegó dañada. No se cambió nada.")) from err
        finally:
            archive.unlink(missing_ok=True)
            for left in (stage, VERSIONS / ".trial"):
                shutil.rmtree(left, ignore_errors=True)
            clean({version, target_of("current"), target_of("previous"), CODE.name})


def back():
    """Vuelve a la versión anterior."""
    version = target_of("previous")
    if not version or not works(VERSIONS / version, version):
        raise ValueError(_("La versión anterior ya no está disponible."))
    switch(version)


def restart():
    """Abre la versión activa como un programa aparte."""
    env = {k: v for k, v in os.environ.items() if k not in ("PYTHONHOME", "PYTHONPATH")}
    subprocess.Popen([str(DATA / "current/ceibo-store")], cwd=HOME, env=env, start_new_session=True,
                     stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
