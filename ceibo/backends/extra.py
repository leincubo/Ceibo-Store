"""Orígenes universales (Flatpak, Snap) y de la comunidad (AUR, Copr, RPM Fusion)."""
import html
import re
from pathlib import Path

from ..core.i18n import _
from ..core.steps import Step, sh
from ..core.system import ARCH, CACHE, get_json, http, quote, which
from .base import Backend, Pkg, table

COMMUNITY = "%1 es un repositorio mantenido por la comunidad. Algunos paquetes podrían traer virus."
FLATHUB_REPO = "https://dl.flathub.org/repo/flathub.flatpakrepo"


class Flatpak(Backend):
    id, name, tool, kind = "flatpak", "Flatpak", "flatpak", "universal"
    about = "Flathub: apps que funcionan igual en cualquier distro"

    def __init__(self, *a, **kw):
        super().__init__(*a, **kw)
        self.where = {}

    def prepare(self, deps):
        steps = [] if self.available() else deps.need("flatpak")
        return [*steps, Step(_("Conectar con Flathub"), ["flatpak", "remote-add", "--user", "--if-not-exists", "flathub",
                                                     FLATHUB_REPO])]

    def search(self, text, limit=60):
        return []               # el catálogo ya contiene Flathub completo

    def lookup(self, candidates):
        return None

    def installed(self):
        found, self.where = {}, {}
        for p in table(self.query("flatpak", "list", "--app", "--columns=application,version,installation"), "\t", 1):
            found[p[0]] = p[1] if len(p) > 1 else ""
            self.where[p[0]] = p[2] if len(p) > 2 else "user"
        return found

    def _scope(self, pkg):
        if not self.where:
            self.installed()
        return "--user" if self.where.get(pkg, "user") == "user" else "--system"

    def updates(self):
        have, found = self.installed(), {}
        for scope in ("--user", "--system"):
            for p in table(self.query("flatpak", "remote-ls", scope, "--updates", "--app",
                                      "--columns=application,version", timeout=90), "\t", 1):
                found[p[0]] = (p[0], have.get(p[0], ""), p[1] if len(p) > 1 else "")
        return list(found.values())

    def install(self, pkg, origin=None):
        return [Step(_("Instalar %1", pkg), ["flatpak", "install", "--user", "-y", "flathub", pkg])]

    def remove(self, pkg):
        return [Step(_("Quitar %1", pkg), ["flatpak", "uninstall", self._scope(pkg), "-y", pkg])]

    def update(self, pkg):
        return [Step(_("Actualizar %1", pkg), ["flatpak", "update", self._scope(pkg), "-y", pkg])]

    def update_all(self):
        return [Step(_("Actualizar %1", "Flatpak"), ["flatpak", "update", "-y"])]


class Snap(Backend):
    id, name, tool, kind = "snap", "Snap", "snap", "universal"
    about = "Tienda de Canonical, con actualizaciones automáticas"
    warning = [("Snap es la tienda de Canonical. Usa un servicio (snapd) que actualiza las apps por su cuenta. Si falta, se "
                "instalará la primera vez que lo uses.",)]
    API = "https://api.snapcraft.io/v2/snaps/"
    HEAD = {"Snap-Device-Series": "16"}
    FIELDS = "title,summary,description,media,publisher,version,confinement,website"

    def prepare(self, deps):
        if self.available():
            return []
        steps = deps.need("snapd")
        return [*steps, Step(_("Activar %1", "Snap"), ["systemctl", "enable", "--now", "snapd.socket"], root=True),
                Step(_("Preparar %1", "Snap"), ["sh", "-c", "[ -e /snap ] || ln -s /var/lib/snapd/snap /snap"], root=True),
                Step(_("Preparar %1", "Snap"), ["snap", "wait", "system", "seed.loaded"], root=True)]

    @staticmethod
    def parse(name, data):
        media = data.get("media") or []
        channel = data.get("revision") or data
        return Pkg(name, channel.get("version", ""), data.get("summary", ""), "Snap Store", {
            "title": data.get("title") or name, "icon": next((m["url"] for m in media if m.get("type") == "icon"), ""),
            "shots": [m["url"] for m in media if m.get("type") == "screenshot"][:6], "url": data.get("website") or "",
            "dev": (data.get("publisher") or {}).get("display-name", ""), "classic": channel.get("confinement") == "classic",
            "desc": "".join(f"<p>{html.escape(p)}</p>" for p in (data.get("description") or "").split("\n\n") if p.strip())})

    def search(self, text, limit=30):
        data = get_json(f"{self.API}find?q={quote(text)}&fields={self.FIELDS}", headers=self.HEAD)
        return [self.parse(r["name"], {**r["snap"], "revision": r.get("revision")}) for r in data.get("results", [])[:limit]]

    def lookup(self, candidates):
        for name in candidates[:4]:
            for pkg in self.search(name, 5):
                if pkg.name in candidates:
                    return pkg
        return None

    def installed(self):
        rows = [line.split() for line in self.query("snap", "list").splitlines()[1:]] if self.available() else []
        base = re.compile(r"^(core\d*|bare|snapd|gnome-.*-\d+|gtk-common-themes|kf5-.*|mesa-\d+)$")
        return {r[0]: r[1] for r in rows if len(r) > 1 and not base.match(r[0])}

    def updates(self):
        if not self.available():
            return []
        have = self.installed()
        rows = [line.split() for line in self.query("snap", "refresh", "--list").splitlines()[1:]]
        return [(r[0], have.get(r[0], ""), r[1]) for r in rows if len(r) > 1]

    def install(self, pkg, origin=None):
        classic = ["--classic"] if (origin or {}).get("classic") else []
        return [Step(_("Instalar %1", pkg), ["snap", "install", pkg, *classic], root=True)]

    def remove(self, pkg):
        return [Step(_("Quitar %1", pkg), ["snap", "remove", pkg], root=True)]

    def update(self, pkg):
        return [Step(_("Actualizar %1", pkg), ["snap", "refresh", pkg], root=True)]

    def update_all(self):
        return [Step(_("Actualizar %1", "Snap"), ["snap", "refresh"], root=True)]


class Aur(Backend):
    id, name, tool, kind, distros = "aur", "AUR", "paru", "community", ("arch",)
    about = "Repositorio de la comunidad de Arch"
    warning = [(COMMUNITY, "AUR"), ("Si falta Paru, se instalará la primera vez que lo uses.",)]
    RPC = "https://aur.archlinux.org/rpc/v5/"

    @property
    def helper(self):
        return next((t for t in ("paru", "yay") if self.has(t)), "paru")

    def available(self):
        return self.has("paru") or self.has("yay")

    def prepare(self, deps):
        if self.available():
            return []
        script = """
get() {
    dir="$1/$2"
    for try in 1 2 3; do
        rm -rf "$dir"
        git clone --depth 1 "https://aur.archlinux.org/$2.git" "$dir" && break
        [ "$try" = 3 ] && return 1
        sleep 3
    done
    cd "$dir" && makepkg -si --noconfirm
}
mkdir -p "$1"
# paru-bin es inmediato; si no encaja con el pacman instalado, se compila desde el código.
( get "$1" paru-bin ) && paru --version || ( get "$1" paru ) && paru --version
"""
        return [*deps.need("base-devel", "git"), sh(_("Instalar %1", "Paru"), script, str(CACHE / "paru"))]

    @staticmethod
    def parse(r):
        return Pkg(r["Name"], r.get("Version", ""), r.get("Description") or "", "AUR",
                   {"votes": r.get("NumVotes", 0), "url": r.get("URL") or "", "outdated": bool(r.get("OutOfDate"))})

    def search(self, text, limit=40):
        words = text.lower().split()
        if len("".join(words)) < 2:
            return []
        rows = get_json(f"{self.RPC}search/{quote(max(words, key=len))}?by=name-desc").get("results", [])
        rows = [r for r in rows if all(w in f"{r['Name']} {r.get('Description') or ''}".lower() for w in words)]
        joined = "-".join(words)
        rows.sort(key=lambda r: (r["Name"] not in (joined, joined + "-bin"), -r.get("NumVotes", 0)))
        return [self.parse(r) for r in rows[:limit]]

    def lookup(self, candidates):
        names = [n for c in candidates[:6] for n in (c, c + "-bin")]
        rows = get_json(self.RPC + "info?" + "&".join(f"arg[]={quote(n)}" for n in names)).get("results", [])
        rows.sort(key=lambda r: -r.get("NumVotes", 0))
        return self.parse(rows[0]) if rows else None

    def recipe(self, pkg):
        info = get_json(f"{self.RPC}info?arg[]={quote(pkg)}").get("results", [])
        base = info[0]["PackageBase"] if info else pkg
        return http(f"https://aur.archlinux.org/cgit/aur.git/plain/PKGBUILD?h={quote(base)}")[0].decode("utf-8", "replace")

    def installed(self):
        return {p[0]: p[1] for p in table(self.query("pacman", "-Qm"), " ", 2)}

    def updates(self):
        text = self.query(self.helper, "-Qua", timeout=90) if self.available() else ""
        return [tuple(f) for f in re.findall(r"^(\S+) (\S+) -> (\S+)(?!.*\[ignored\])", text, re.M)]

    def _run(self, title, *args):
        skip = ["--skipreview", "--sudoloop"] if self.helper == "paru" else ["--answerdiff", "None", "--answerclean", "None", "--sudoloop"]
        return [Step(title, [self.helper, *args[:1], "--noconfirm", *skip, *args[1:]])]

    def install(self, pkg, origin=None):
        return self._run(_("Instalar %1", pkg), "-S", "--aur", "--needed", "--", pkg)

    def remove(self, pkg):
        return [Step(_("Quitar %1", pkg), ["pacman", "-Rs", "--noconfirm", "--", pkg], root=True)]

    def update(self, pkg):
        return self._run(_("Actualizar %1", pkg), "-S", "--aur", "--", pkg)

    def update_all(self):
        return self._run(_("Actualizar %1", "AUR"), "-Sua")


class Copr(Backend):
    id, name, tool, kind, distros = "copr", "Copr", "dnf", "community", ("fedora", "rhel", "centos")
    about = "Repositorios personales para Fedora"
    warning = [(COMMUNITY, "Copr")]
    API = "https://copr.fedorainfracloud.org/api_3/"

    def search(self, text, limit=20):
        rows = get_json(f"{self.API}project/search?query={quote(text)}&limit={limit}", timeout=25).get("items", [])
        chroot = f"{'fedora' if self.system.id == 'fedora' else 'epel'}-{self.system.version.split('.')[0]}-{ARCH}"
        return [Pkg(r["full_name"], "", " ".join((r.get("description") or "").split())[:160], "Copr",
                    {"url": r.get("homepage") or "", "copr": r["full_name"]})
                for r in rows if chroot in (r.get("chroot_repos") or {})]

    def lookup(self, candidates):
        return None             # un nombre igual no garantiza que sea la misma app

    def install(self, pkg, origin=None):
        owner, _sep, project = pkg.rpartition("/")
        rows = get_json(f"{self.API}package/list?ownername={quote(owner)}&projectname={quote(project)}&limit=100",
                        timeout=25).get("items", [])
        names = [r["name"] for r in rows]
        target = project if project in names or not names else names[0]
        return [Step(_("Preparar %1", "Copr"), ["dnf", "install", "-y", "dnf-command(copr)"], root=True),
                Step(_("Activar %1", pkg), ["dnf", "copr", "enable", "-y", pkg], root=True),
                Step(_("Instalar %1", target), ["dnf", "install", "-y", target], root=True)]


class RpmFusion(Backend):
    """No es un gestor: al activarlo, sus paquetes aparecen dentro de DNF."""
    id, name, tool, kind, distros = "rpmfusion", "RPM Fusion", "dnf", "community", ("fedora",)
    about = "Códecs, controladores y programas que Fedora no incluye"
    warning = [("RPM Fusion es un repositorio mantenido por la comunidad, con programas que Fedora no incluye. Se agregará a tu "
                "sistema.",)]
    repo_toggle = True

    def enabled(self):
        return (self.root / "etc/yum.repos.d/rpmfusion-free.repo").exists()

    def enable(self):
        base = "https://mirrors.rpmfusion.org/{0}/fedora/rpmfusion-{0}-release-{1}.noarch.rpm"
        return [Step(_("Activar %1", "RPM Fusion"), ["dnf", "install", "-y", *(base.format(k, self.system.version)
                                                                       for k in ("free", "nonfree"))], root=True)]

    def disable(self):
        return [Step(_("Quitar %1", "RPM Fusion"), ["dnf", "remove", "-y", "rpmfusion-free-release", "rpmfusion-nonfree-release"],
                     root=True)]


EXTRA = [Flatpak, Snap, Aur, Copr, RpmFusion]
