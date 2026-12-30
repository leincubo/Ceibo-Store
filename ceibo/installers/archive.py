"""Paquetes locales, programas comprimidos y compilación de código fuente."""
import bz2
import gzip
import lzma
import os
import re
import shutil
import subprocess
import tarfile
import uuid
from pathlib import Path

from ..core.i18n import _
from ..core.steps import Step
from ..core.system import CACHE, OPT, slug, which
from .common import APPS, best_icon, link_bin, read_desktop, save_icon, write_desktop

MAGIC = [(b"\x1f\x8b", "gz"), (b"BZh", "bz2"), (b"\xfd7zXZ\x00", "xz"), (b"\x28\xb5\x2f\xfd", "zst")]
OWNER = {"deb": ("apt", ".deb", "Debian, Ubuntu"), "rpm": ("dnf zypper", ".rpm", "Fedora, openSUSE"),
         "pacman": ("pacman", ".pkg.tar.zst", "Arch")}


def clean_name(path):
    name = re.sub(r"(\.(tar|t?gz|tgz|t?bz2|tbz|txz|t?xz|t?zst|zst|deb|rpm|pkg))+$", "", Path(path).name, flags=re.I)
    name = re.sub(r"[-_.](x86_64|amd64|aarch64|arm64|x64|linux(64)?|any|noarch|unknown|gnu|musl|bin)\b", "", name, flags=re.I)
    return re.sub(r"[-_ ]v?\d[\w.+~:-]*$", "", name).strip("-_. ") or Path(path).stem


def kind_of(path):
    name = Path(path).name.lower()
    if name.endswith(".deb"):
        return "deb"
    if name.endswith(".rpm"):
        return "rpm"
    if re.search(r"\.pkg\.tar\.(zst|xz|gz)$", name):
        return "pacman"
    if name.endswith((".flatpakref", ".flatpak")):
        return "flatpak"
    with open(path, "rb") as stream:
        head = stream.read(512)
    if any(head.startswith(m) for m, _ in MAGIC) or head[257:262] == b"ustar":
        return "tar"
    raise ValueError(_("No reconozco este archivo. Acepto .deb, .rpm, .pkg.tar.zst, .flatpakref, .tar.gz, .tar.xz, .tar.bz2 y .tar.zst."))


def unpack(path, dest):
    """Descomprime por contenido, no por extensión: también capas repetidas como .tar.gz.zst."""
    dest.mkdir(parents=True)
    current = Path(path)
    for layer in range(4):
        with open(current, "rb") as stream:
            head = stream.read(8)
        packed = next((k for m, k in MAGIC if head.startswith(m)), None)
        if not packed:
            break
        output = dest.parent / f"capa{layer}.tmp"
        if packed == "zst":
            if not which("zstd"):
                raise ValueError(_("Falta el programa «%1» para abrir este archivo.", "zstd"))
            subprocess.run([which("zstd"), "-dqf", str(current), "-o", str(output)], check=True, capture_output=True)
        else:
            opener = {"gz": gzip, "bz2": bz2, "xz": lzma}[packed]
            with opener.open(current, "rb") as src, open(output, "wb") as out:
                shutil.copyfileobj(src, out, 1 << 20)
        if current != Path(path):
            current.unlink()
        current = output
    try:
        with tarfile.open(current, "r:") as tar:
            tar.extractall(dest, filter="data")     # rechaza rutas que salgan de la carpeta
    except (tarfile.TarError, OSError) as err:
        raise ValueError(_("No pude abrir el archivo: %1", err)) from err
    finally:
        if current != Path(path):
            current.unlink(missing_ok=True)
    items = list(dest.iterdir())
    return items[0] if len(items) == 1 and items[0].is_dir() and not items[0].is_symlink() else dest


def _is_elf(file):
    try:
        with open(file, "rb") as stream:
            head = stream.read(18)
        return head[:4] == b"\x7fELF" and head[16] in (2, 3)
    except OSError:
        return False


def _head(file):
    with open(file, "rb") as stream:
        return stream.read(2)


def programs(root, name):
    """Ejecutables posibles, el más probable primero."""
    found = []
    for file in root.rglob("*"):
        depth = len(file.relative_to(root).parts)
        if depth > 4 or not file.is_file() or file.is_symlink() or re.search(r"\.so(\.|$)|\.(o|a|py|js|txt|md)$", file.name):
            continue
        elf = _is_elf(file)
        script = not elf and os.access(file, os.X_OK) and _head(file) == b"#!"
        if not (elf or script) or re.fullmatch(r"(un)?install(\.sh)?|configure|chrome-sandbox|chrome_crashpad_handler", file.name):
            continue
        want, have = slug(name), slug(re.sub(r"\.sh$", "", file.name))
        score = (have == want) * 100 + (have in want or want in have) * 40 + (file.parent.name == "bin") * 30 - depth * 5 + elf * 3
        found.append((score, str(file.relative_to(root))))
    return [f for _, f in sorted(found, key=lambda x: (-x[0], x[1]))][:12]


def build_system(root):
    if (root / "CMakeLists.txt").exists():
        return "cmake"
    if any((root / f).exists() for f in ("configure", "configure.ac", "configure.in", "autogen.sh")):
        return "autotools"
    return ""


def inspect(path, native_id=""):
    path = Path(path)
    if not path.is_file():
        raise ValueError(_("No encuentro ese archivo."))
    kind = kind_of(path)
    info = {"kind": kind, "path": str(path), "name": clean_name(path), "size": path.stat().st_size, "blocked": "",
            "programs": [], "build": ""}
    if kind in OWNER:
        tools, ext, family = OWNER[kind]
        family = _("%1 y derivadas", family)
        info["label"] = _("Paquete %1 para %2", ext, family)
        if native_id not in tools.split():
            info["blocked"] = _("Los archivos %1 son para %2, y tu sistema usa otro formato. Instalarlo a la fuerza podría romper "
                                "cosas. Lo mejor es buscar el mismo programa en la tienda.", ext, family)
        return info
    if kind == "flatpak":
        info["label"] = _("Aplicación Flatpak")
        return info
    work = CACHE / "work" / uuid.uuid4().hex[:10]
    try:
        root = unpack(path, work / "src")
    except Exception:
        shutil.rmtree(work, ignore_errors=True)
        raise
    build = build_system(root)
    found = programs(root, info["name"])
    if build and not any(_is_elf(root / f) for f in found):
        found = []
    if not build and not found:
        shutil.rmtree(work, ignore_errors=True)
        raise ValueError(_("El archivo se abrió bien, pero no contiene un programa listo ni código con CMake o Autotools."))
    info.update(work=str(work), root=str(root), build=build, programs=found,
                label={"cmake": _("Código fuente (%1)", "CMake"), "autotools": _("Código fuente (%1)", "GNU Autotools")}.get(build, _("Programa listo para usar")))
    return info


def discard(info):
    work = Path(info.get("work") or "/nada")
    if CACHE / "work" in work.parents:
        shutil.rmtree(work, ignore_errors=True)


def package_steps(info, native, deps):
    path = str(Path(info["path"]).resolve())
    title = _("Instalar %1", info['name'])
    if info["kind"] == "flatpak":
        flag = ["--from"] if path.endswith("ref") else []
        return [*([] if which("flatpak") else deps.need("flatpak")),
                Step(title, ["flatpak", "install", "--user", "-y", *flag, path])]
    if info["blocked"] or not native:
        raise ValueError(info["blocked"] or _("No encontré el gestor de paquetes de tu sistema."))
    commands = {"apt": ["env", "DEBIAN_FRONTEND=noninteractive", "apt-get", "-y", "-o", "Dpkg::Progress-Fancy=1", "install", path],
                "dnf": ["dnf", "install", "-y", path], "pacman": ["pacman", "-U", "--noconfirm", path],
                "zypper": ["zypper", "--non-interactive", "install", "--allow-unsigned-rpm", path]}
    return [native.step(title, *commands[native.id], root=True)]


def program_steps(info, main, registry, done):
    """Programa ya compilado: se copia a su propia carpeta y se enlaza."""
    def work(log):
        root, dest = Path(info["root"]), OPT / slug(info["name"])
        if main not in info["programs"]:
            raise ValueError(_("Elige qué programa se debe abrir."))
        _clear(info["name"], registry, log)
        dest.parent.mkdir(parents=True, exist_ok=True)
        shutil.move(str(root), dest)
        target = dest / main
        target.chmod(target.stat().st_mode | 0o755)
        log(_("Copiado a %1", dest))
        files = []
        if link := link_bin(target):
            files.append(str(link))
            log(_("Disponible en la terminal como «%1»", link.name))
        launcher = next((f for f in dest.rglob("*.desktop") if f.is_file()), None)
        base = read_desktop(launcher) if launcher else {}
        icon = best_icon(dest, base.get("Icon") or info["name"])
        icon = save_icon(info["name"], icon) if icon else ""
        # Sin lanzador ni icono propios suele ser una herramienta de terminal.
        file = write_desktop(info["name"], base.get("Name") or info["name"], target, icon, base, terminal=not (base or icon))
        done(registry.add(kind="archive", name=info["name"], title=base.get("Name") or info["name"], icon=str(icon),
                          summary=base.get("Comment", "Instalado desde un archivo"), desktop=str(file), run=str(target),
                          files=[*files, str(file), *([str(icon)] if icon else [])], dirs=[str(dest)]))
        discard(info)
    return [Step(_("Instalar %1", info['name']), func=work)]


def source_steps(info, options, registry, deps, done):
    """Compila en la caché e instala en una carpeta propia, para poder borrarlo entero después."""
    root, prefix = info["root"], OPT / slug(info["name"])
    import shlex
    extra = shlex.split(options or "")
    jobs = str(max(1, (os.cpu_count() or 2) - 1))
    rpath = f"-Wl,-rpath,{prefix}/lib:{prefix}/lib64"
    steps = [Step(_("Preparar"), func=lambda log: _clear(info["name"], registry, log))]
    if info["build"] == "cmake":
        steps = [*deps.need("base-devel", "cmake"), *steps,
                 Step(_("Configurar"), ["cmake", "-S", root, "-B", f"{root}/build-ceibo", "-DCMAKE_BUILD_TYPE=Release",
                                               f"-DCMAKE_INSTALL_PREFIX={prefix}",
                                               f"-DCMAKE_INSTALL_RPATH={prefix}/lib;{prefix}/lib64", *extra], cwd=root),
                 Step(_("Compilar"), ["cmake", "--build", f"{root}/build-ceibo", "--parallel", jobs], cwd=root),
                 Step(_("Instalar"), ["cmake", "--install", f"{root}/build-ceibo"], cwd=root)]
    else:
        ready = Path(root, "configure").exists()
        steps = [*deps.need("base-devel", *([] if ready else ["autotools"])), *steps]
        if not ready:
            script = "if [ -f autogen.sh ]; then NOCONFIGURE=1 sh ./autogen.sh; else autoreconf -fi; fi"
            steps.append(Step(_("Preparar"), ["sh", "-c", script], cwd=root))
        steps += [Step(_("Configurar"), ["sh", "./configure", f"--prefix={prefix}", *extra], cwd=root, env={"LDFLAGS": rpath}),
                  Step(_("Compilar"), ["make", "-j", jobs], cwd=root),
                  Step(_("Instalar"), ["make", "install"], cwd=root)]

    def finish(log):
        files = []
        bins = sorted(f for f in (prefix / "bin").glob("*") if f.is_file()) if (prefix / "bin").is_dir() else []
        for file in bins:
            if link := link_bin(file):
                files.append(str(link))
                log(_("Disponible en la terminal como «%1»", link.name))
        launchers = sorted((prefix / "share/applications").glob("*.desktop"))
        icon = title = desktop = summary = ""
        for launcher in launchers:
            base = read_desktop(launcher)
            command = re.sub(r'^"([^"]+)".*|^(\S+).*', r"\1\2", base.get("Exec", ""))
            target = prefix / "bin" / Path(command).name
            if not target.exists() or base.get("NoDisplay") == "true":
                continue
            image = best_icon(prefix / "share", base.get("Icon", ""))
            image = save_icon(info["name"], image) if image else ""
            file = write_desktop(launcher.stem, base.get("Name") or info["name"], target, image, base,
                                 " ".join(base.get("Exec", "").split()[1:]))
            files += [str(file), *([str(image)] if image else [])]
            icon, title = icon or str(image), title or base.get("Name", "")
            desktop, summary = desktop or str(file), summary or base.get("Comment", "")
        done(registry.add(kind="source", name=info["name"], title=title or info["name"], icon=icon, desktop=desktop,
                          summary=summary or "Compilado desde código fuente", run=str(bins[0]) if bins else "",
                          files=list(dict.fromkeys(files)), dirs=[str(prefix)]))
        discard(info)
    return [*steps, Step(_("Crear accesos"), func=finish)]


def _clear(name, registry, log):
    """Quita la versión anterior solo si la instaló Ceibo."""
    from .common import uninstall
    dest = OPT / slug(name)
    old = next((e for e in registry.all() if str(dest) in e.get("dirs", [])), None)
    if old:
        uninstall(old, log)
        registry.drop(old["id"])
    if dest.exists():
        if any(dest.iterdir()):
            raise ValueError(_("La carpeta %1 ya existe y no la creó esta tienda. Revísala antes de continuar.", dest))
        dest.rmdir()
