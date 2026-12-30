"""Gestores de lenguajes. En la interfaz se ve el lenguaje; el gestor aparece al instalar."""
import html
import re
import time
from pathlib import Path

from ..core.i18n import _
from ..core.steps import Step, sh
from ..core.system import CACHE, HOME, LOCAL_BIN, get_json, http, norm, out, quote, read_json, which, write_json
from .base import Pkg


class Lang:
    id = language = tool = ""
    needs = ()
    about = ""

    def available(self):
        return bool(which(self.tool))

    def prepare(self, deps):
        return [] if self.available() else deps.need(*(self.needs or (self.tool,)))

    def update(self, name):
        return self.install(name)

    def updates(self):
        found = []
        for name, version in (self.installed() if self.available() else {}).items():
            try:
                new = self.latest(name)
            except (OSError, ValueError, KeyError, IndexError):
                continue
            if new and version and new.lstrip("v") != version.lstrip("v"):
                found.append((name, version, new))
        return found


class Python(Lang):
    id, language, tool = "python", "Python", "pipx"
    about = "Programas hechos en Python, cada uno en su propio entorno"

    def _names(self):
        """PyPI no permite buscar por Internet: se guarda la lista de nombres por una semana."""
        file = CACHE / "pypi-names.txt"
        if not file.exists() or time.time() - file.stat().st_mtime > 7 * 86400:
            data = get_json("https://pypi.org/simple/", timeout=60, limit=200 << 20,
                            headers={"Accept": "application/vnd.pypi.simple.v1+json"})
            file.parent.mkdir(parents=True, exist_ok=True)
            file.write_text("\n".join(p["name"] for p in data["projects"]))
        return file.read_text().split("\n")

    def _info(self, name):
        data = get_json(f"https://pypi.org/pypi/{quote(name)}/json", timeout=8)["info"]
        return Pkg(data["name"], data["version"], data.get("summary") or "", "PyPI")

    def search(self, text):
        import concurrent.futures as cf
        q = re.sub(r"[-_. ]+", "-", text.strip().lower())
        names = [n for n in self._names() if q in n.lower().replace("_", "-").replace(".", "-")]
        names.sort(key=lambda n: (n.lower() != q, not n.lower().startswith(q), len(n)))

        def info(name):
            try:
                return self._info(name)
            except (OSError, ValueError, KeyError):
                return None
        with cf.ThreadPoolExecutor(8) as pool:
            return [p for p in pool.map(info, names[:12]) if p]

    def latest(self, name):
        return self._info(name).version

    def installed(self):
        rows = (line.split() for line in out(["pipx", "list", "--short"]).splitlines())
        return {r[0]: r[1] for r in rows if len(r) == 2}

    def install(self, name):
        return [Step(_("Instalar %1 con %2", name, "pipx"), ["pipx", "install", name])]

    def remove(self, name):
        return [Step(_("Quitar %1", name), ["pipx", "uninstall", name])]

    def update(self, name):
        return [Step(_("Actualizar %1", name), ["pipx", "upgrade", name])]


class Rust(Lang):
    id, language, tool = "rust", "Rust", "cargo"
    needs = ("cargo", "base-devel")
    about = ("Programas de %1 (se compilan en tu equipo)", "crates.io")

    def search(self, text):
        rows = get_json(f"https://crates.io/api/v1/crates?q={quote(text)}&per_page=30")["crates"]
        return [Pkg(r["name"], r.get("max_stable_version") or r["max_version"], (r.get("description") or "").strip(),
                    "crates.io", {"downloads": r.get("downloads", 0)}) for r in rows]

    def latest(self, name):
        return get_json(f"https://crates.io/api/v1/crates/{quote(name)}")["crate"].get("max_stable_version")

    def installed(self):
        return dict(re.findall(r"^(\S+) v(\S+?)(?: \(.*\))?:$", out(["cargo", "install", "--list"]), re.M))

    def install(self, name):
        return [Step(_("Compilar e instalar %1", name), ["cargo", "install", "--locked", name])]

    def remove(self, name):
        return [Step(_("Quitar %1", name), ["cargo", "uninstall", name])]


class Node(Lang):
    id, language, tool = "node", "JavaScript (Node.js)", "npm"
    about = ("Programas de %1", "npm")
    prefix = ["--prefix", str(HOME / ".local")]

    def search(self, text):
        rows = get_json(f"https://registry.npmjs.org/-/v1/search?text={quote(text)}&size=30")["objects"]
        return [Pkg(r["package"]["name"], r["package"]["version"], r["package"].get("description") or "", "npm") for r in rows]

    def latest(self, name):
        return get_json(f"https://registry.npmjs.org/{quote(name)}/latest")["version"]

    def installed(self):
        import json
        try:
            data = json.loads(out(["npm", "ls", "-g", "--json", "--depth=0", *self.prefix]) or "{}")
        except ValueError:
            return {}
        return {n: v.get("version", "") for n, v in data.get("dependencies", {}).items()}

    def install(self, name):
        return [Step(_("Instalar %1 con %2", name, "npm"), ["npm", "install", "-g", *self.prefix, f"{name}@latest"])]

    def remove(self, name):
        return [Step(_("Quitar %1", name), ["npm", "uninstall", "-g", *self.prefix, name])]


class Go(Lang):
    id, language, tool = "go", "Go", "go"
    about = ("Programas de %1 (se compilan en tu equipo)", "pkg.go.dev")

    def _bin(self):
        paths = out(["go", "env", "GOBIN", "GOPATH"]).split("\n")
        if paths and paths[0].strip():
            return Path(paths[0].strip())
        gopath = paths[1].strip().split(":")[0] if len(paths) > 1 else ""
        return Path(gopath or HOME / "go") / "bin"

    def search(self, text):
        text = text.strip()
        page = http(f"https://pkg.go.dev/search?q={quote(text)}&m=package&limit=50", timeout=30)[0].decode("utf-8", "replace")
        found, roots = [], []
        for block in page.split('class="SearchSnippet-headerContainer"')[1:]:
            path = re.search(r'data-clicked-package="([^"]+)"', block)
            # El programa suele estar en la raíz del repositorio aunque la búsqueda muestre una subcarpeta.
            if path and (root := re.match(r"[\w.-]+\.[a-z]+/[\w.-]+/([\w.-]+)", path[1])) and norm(root[1]) == norm(text):
                roots.append(root[0])
            if not path or not re.search(r'go-Chip[^>]*>\s*command\s*<', block):
                continue                    # solo programas, no librerías
            summary = re.search(r'data-test-id="snippet-synopsis"[^>]*>(.*?)</p>', block, re.S)
            version = re.search(r"\bv\d+\.\d+\.\d+[\w.+-]*", block)
            clean = " ".join(html.unescape(re.sub(r"<[^>]+>", "", summary[1])).split()) if summary else ""
            found.append(Pkg(html.unescape(path[1]), version[0] if version else "", clean, "pkg.go.dev"))
        for root in list(dict.fromkeys(roots))[:3]:
            if root not in [p.name for p in found] and (pkg := self._command(root)):
                found.insert(0, pkg)
        if re.fullmatch(r"[\w.-]+\.[a-z]+/\S+", text) and text not in [p.name for p in found]:
            found.insert(0, Pkg(text, "", "", "Go"))
        return found

    @staticmethod
    def _command(path):
        """Paquete raíz, solo si es un programa."""
        try:
            page = http(f"https://pkg.go.dev/{path}", timeout=15)[0].decode("utf-8", "replace")
        except (OSError, ValueError):
            return None
        if not re.search(r"go-Chip[^>]*>\s*command\s*<", page):
            return None
        version = re.search(r"\bv\d+\.\d+\.\d+[\w.+-]*", page)
        return Pkg(path, version[0] if version else "", "", "pkg.go.dev")

    def _mods(self):
        base = self._bin()
        text = out(["go", "version", "-m", str(base)]) if base.is_dir() else ""
        for block in re.split(r"^(?=/)", text, flags=re.M):
            path, mod = re.search(r"^\tpath\t(\S+)", block, re.M), re.search(r"^\tmod\t(\S+)\t(\S+)", block, re.M)
            if path and mod:
                yield path[1], mod[1], mod[2], block.split(": ")[0]

    def installed(self):
        return {path: version for path, _, version, _ in self._mods()}

    def latest(self, name):
        module = next(m for p, m, _, _ in self._mods() if p == name)
        module = re.sub(r"[A-Z]", lambda c: "!" + c[0].lower(), module)
        return get_json(f"https://proxy.golang.org/{module}/@latest")["Version"]

    def install(self, name):
        return [Step(_("Compilar e instalar %1", name.split('/')[-1]), ["go", "install", f"{name}@latest"])]

    def remove(self, name):
        file = next((f for p, _other, _other, f in self._mods() if p == name), None)
        if not file:
            raise ValueError(_("No encontré el programa instalado."))
        return [Step(_("Quitar %1", Path(file).name), ["rm", "-v", "--", file])]


class Ruby(Lang):
    id, language, tool = "ruby", "Ruby", "gem"
    needs = ("gem", "base-devel")
    about = ("Programas de %1", "RubyGems")

    def search(self, text):
        rows = get_json(f"https://rubygems.org/api/v1/search.json?query={quote(text)}")
        return [Pkg(r["name"], r["version"], " ".join((r.get("info") or "").split())[:200], "RubyGems") for r in rows]

    def latest(self, name):
        return get_json(f"https://rubygems.org/api/v1/versions/{quote(name)}/latest.json")["version"]

    def _user_dir(self):
        return out(["ruby", "-e", "print Gem.user_dir"]).strip()

    def installed(self):
        folder = self._user_dir()
        specs = sorted(Path(folder, "specifications").glob("*.gemspec")) if folder else []
        found = {}
        for spec in specs:
            match = re.match(r"(.+)-(\d[\w.]*?)(?:-[\w-]+)?$", spec.stem)
            # Solo las que traen programa; el resto son dependencias.
            if match and re.search(r"^\s*s\.executables\s*=", spec.read_text(errors="replace"), re.M):
                found[match[1]] = match[2]
        return found

    def install(self, name):
        return [Step(_("Instalar %1 con %2", name, "gem"), ["gem", "install", "--user-install", "--no-document", "--bindir",
                                                 str(LOCAL_BIN), name])]

    def remove(self, name):
        return [Step(_("Quitar %1", name), ["gem", "uninstall", "--user-install", "--all", "--executables", "--bindir",
                                       str(LOCAL_BIN), name])]


class Php(Lang):
    id, language, tool = "php", "PHP", "composer"
    about = ("Programas de %1", "Packagist")

    def search(self, text):
        rows = get_json(f"https://packagist.org/search.json?q={quote(text)}&per_page=30")["results"]
        return [Pkg(r["name"], "", r.get("description") or "", "Packagist", {"downloads": r.get("downloads", 0)}) for r in rows]

    def latest(self, name):
        rows = get_json(f"https://repo.packagist.org/p2/{name}.json")["packages"][name]
        return next((r["version"] for r in rows if "-" not in r["version"]), "")

    def installed(self):
        import json
        try:
            data = json.loads(out(["composer", "global", "show", "--direct", "--format=json", "--no-interaction"]) or "{}")
        except ValueError:
            return {}
        return {r["name"]: r.get("version", "") for r in (data.get("installed", []) if isinstance(data, dict) else [])}

    def install(self, name):
        return [Step(_("Instalar %1 con %2", name, "composer"), ["composer", "global", "require", "--no-interaction", name])]

    def remove(self, name):
        return [Step(_("Quitar %1", name), ["composer", "global", "remove", "--no-interaction", name])]


class Lua(Lang):
    id, language, tool = "lua", "Lua", "luarocks"
    needs = ("luarocks", "base-devel")
    about = ("Programas de %1", "LuaRocks")

    def _manifest(self):
        file = CACHE / "luarocks.json"
        if not file.exists() or time.time() - file.stat().st_mtime > 2 * 86400:
            rows = get_json("https://luarocks.org/manifest.json", timeout=30)["repository"]
            write_json(file, {n: max(v, key=_version) for n, v in rows.items() if v})
        return read_json(file, {})

    def search(self, text):
        q = text.strip().lower()
        found = [Pkg(n, v, "", "LuaRocks") for n, v in self._manifest().items() if q in n.lower()]
        return sorted(found, key=lambda p: (p.name.lower() != q, not p.name.lower().startswith(q), len(p.name)))[:40]

    def latest(self, name):
        return self._manifest().get(name)

    def installed(self):
        rows = (line.split("\t") for line in out(["luarocks", "--local", "list", "--porcelain"]).splitlines())
        return {r[0]: r[1] for r in rows if len(r) > 2}

    def install(self, name):
        return [Step(_("Instalar %1 con %2", name, "luarocks"), ["luarocks", "--local", "install", name])]

    def remove(self, name):
        return [Step(_("Quitar %1", name), ["luarocks", "--local", "remove", name])]


def _version(text):
    return [int(p) for p in re.findall(r"\d+", text)] if text[:1].isdigit() else [-1]


class Java(Lang):
    id, language, tool = "java", "Java", "sdk"
    about = "Java y sus herramientas: Gradle, Maven, Kotlin…"
    home = HOME / ".sdkman"

    def available(self):
        return (self.home / "bin/sdkman-init.sh").exists()

    def prepare(self, deps):
        if self.available():
            return []
        return [*deps.need("curl", "zip", "unzip"),
                sh(_("Instalar %1", "SDKMAN!"), 'set -o pipefail; curl -fsSL "https://get.sdkman.io?rcupdate=false" | bash')]

    def _list(self):
        file = CACHE / "sdkman.txt"
        if not file.exists() or time.time() - file.stat().st_mtime > 2 * 86400:
            file.parent.mkdir(parents=True, exist_ok=True)
            file.write_bytes(http("https://api.sdkman.io/2/candidates/list")[0])
        return parse_sdkman(file.read_text())

    def search(self, text):
        q = text.strip().lower()
        return [p for p in self._list() if q in f"{p.name} {p.extra['title']} {p.summary}".lower()]

    def latest(self, name):
        return http(f"https://api.sdkman.io/2/candidates/default/{quote(name)}")[0].decode().strip()

    def installed(self):
        found = {}
        for link in self.home.glob("candidates/*/current"):
            found[link.parent.name] = link.resolve().name
        return found

    def _sdk(self, title, *args):
        return sh(title, 'source "$HOME/.sdkman/bin/sdkman-init.sh"; sdkman_auto_answer=true; sdk "$@"', *args)

    def install(self, name):
        return [self._sdk(_("Instalar %1 con %2", name, "SDKMAN!"), "install", name)]

    def remove(self, name):
        version = self.installed().get(name, "")
        return [self._sdk(_("Quitar %1", name), "uninstall", name, version, "--force")]

    def update(self, name):
        return [self._sdk(_("Actualizar %1", name), "upgrade", name)]


def parse_sdkman(text):
    found = []
    for block in re.split(r"^-{20,}$", text, flags=re.M)[1:]:
        head = re.search(r"^(\S.*?) \(([^)]*)\)\s+https?://\S+", block, re.M)
        name = re.search(r"\$ sdk install (\S+)", block)
        if head and name:
            body = block[head.end():name.start()]
            found.append(Pkg(name[1], head[2], " ".join(body.split())[:220], "SDKMAN!", {"title": head[1]}))
    return found


LANGS = [Python(), Rust(), Node(), Go(), Ruby(), Php(), Lua(), Java()]
WARNING = ("La comunidad de cada lenguaje publica estos programas. Algunos podrían traer virus: revisa bien el nombre antes "
           "de instalar.")
