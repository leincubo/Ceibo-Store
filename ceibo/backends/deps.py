"""Lo que falta se instala con el gestor de la distro, y solo cuando algo lo necesita."""
from ..core.i18n import _
from ..core.system import which

BUILD = {"pacman": ["base-devel"], "apt": ["build-essential"], "dnf": ["gcc", "gcc-c++", "make"],
         "zypper": ["gcc", "gcc-c++", "make"], "xbps": ["base-devel"], "eopkg": ["system.devel"], "emerge": [],
         "apk": ["build-base"]}
AUTO = {"pacman": [], "emerge": []}
SPECIAL = {
    "base-devel": BUILD,
    "autotools": {**AUTO, "*": ["autoconf", "automake", "libtool"]},
    "pipx": {"pacman": ["python-pipx"], "xbps": ["python3-pipx"], "emerge": ["dev-python/pipx"],
             "zypper": [("python313-pipx", "python314-pipx", "python312-pipx", "python311-pipx")]},
    "cargo": {"pacman": ["rust"], "eopkg": ["rust"], "emerge": ["dev-lang/rust-bin"]},
    "npm": {"dnf": [("nodejs-npm", "nodejs24-npm-bin", "nodejs22-npm-bin", "npm")], "zypper": ["nodejs-default", "npm-default"], "xbps": ["nodejs"], "eopkg": ["nodejs"], "emerge": ["net-libs/nodejs"]},
    "go": {"apt": ["golang-go"], "dnf": ["golang"], "eopkg": ["golang"], "emerge": ["dev-lang/go"]},
    "gem": {"apt": ["ruby-full"], "dnf": ["ruby-devel", "rubygems"], "zypper": ["ruby-devel"], "xbps": ["ruby-devel"],
            "apk": ["ruby-dev", "ruby"], "pacman": ["ruby", "rubygems"], "emerge": ["dev-lang/ruby"], "*": ["ruby"]},
    "composer": {"zypper": ["php-composer2"], "emerge": ["dev-php/composer"]},
    "luarocks": {"zypper": ["lua54-luarocks"], "emerge": ["dev-lua/luarocks"]},
    "unzip": {"emerge": ["app-arch/unzip"]}, "zip": {"emerge": ["app-arch/zip"]},
    "curl": {"emerge": ["net-misc/curl"]}, "git": {"emerge": ["dev-vcs/git"]},
    "cmake": {"emerge": ["dev-build/cmake"]}, "flatpak": {"emerge": ["sys-apps/flatpak"]},
    "zstd": {"emerge": ["app-arch/zstd"]},
    "unsquashfs": {"emerge": ["sys-fs/squashfs-tools"], "zypper": ["squashfs"], "*": ["squashfs-tools"]},
    "libfuse2": {"pacman": ["fuse2"], "apt": [("libfuse2t64", "libfuse2")], "dnf": ["fuse-libs"], "zypper": ["libfuse2"], "xbps": ["fuse"],
                 "eopkg": ["fuse"], "emerge": ["sys-fs/fuse:0"], "apk": ["fuse"]},
}
# Herramienta que delata si el conjunto ya está instalado.
PROBE = {"base-devel": "make", "autotools": "autoreconf", "snapd": "snap", "libfuse2": ""}


class Missing(Exception):
    pass


class Deps:
    def __init__(self, system, native, aur=None):
        self.system, self.native, self.aur = system, native, aur

    def packages(self, need):
        rule = SPECIAL.get(need, {})
        found = rule.get(self.native.id, rule.get("*", [need]))
        # Una tupla son nombres alternativos según la versión de la distro.
        return [next((n for n in p if n in self.native.names()), p[-1]) if isinstance(p, tuple) else p for p in found]

    def need(self, *names):
        """Pasos para lo que falte. Lista vacía si ya está todo."""
        missing = [n for n in names if not (PROBE.get(n, n) and which(PROBE.get(n, n)))]
        if "base-devel" in names and not (which("gcc") or which("cc")) and "base-devel" not in missing:
            missing.append("base-devel")
        if not missing:
            return []
        if not self.native:
            raise Missing(_("Hace falta %1 y no encontré un gestor de paquetes para instalarlo.", ", ".join(missing)))
        if "snapd" in missing and self.native.id == "pacman" and self.aur:
            missing.remove("snapd")     # en Arch, snapd solo está en el AUR
            rest = self.need(*missing) if missing else []
            return [*rest, *self.aur.prepare(self), *self.aur.install("snapd")]
        if "snapd" in missing and self.native.id in ("pacman", "zypper", "xbps", "apk", "emerge"):
            raise Missing(_("Esta distro no trae Snap en sus repositorios oficiales. Instala «snapd» siguiendo la guía de "
                          "snapcraft.io/docs/installing-snapd y vuelve a intentarlo."))
        steps = self.native.refresh() if self.native.id == "apt" else []
        for package in dict.fromkeys(p for n in missing for p in self.packages(n)):
            if package == "system.devel":
                steps.append(self.native.step(_("Preparar %1", package), "eopkg", "install", "-y", "-c", package, root=True))
            else:
                extra = self.native.install(package)
                for step in extra:
                    step.title = _("Preparar %1", package)
                steps += extra
        return steps
