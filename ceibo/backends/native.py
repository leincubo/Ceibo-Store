"""Gestores propios de cada distro."""
import re
import xml.etree.ElementTree as ET
from pathlib import Path

from ..core.i18n import _
from ..core.steps import Step, sh
from ..core.system import CACHE, which
from .base import Backend, Pkg, split_nvr, table


class Pacman(Backend):
    id, name, tool = "pacman", "Pacman", "pacman"
    distros = ("arch", "archlinux", "manjaro", "endeavouros", "cachyos", "garuda", "artix")
    about = ("Repositorios de %1", "Arch Linux")

    def fetch_names(self):
        names = {}
        for line in self.query("pacman", "-Sl").splitlines():
            parts = line.split()
            if len(parts) >= 3:
                names.setdefault(parts[1], [parts[2], parts[0], ""])
        return names

    def search(self, text, limit=60):
        found, lines = [], self.query("pacman", "-Ss", *map(re.escape, text.split())).splitlines()
        for head, summary in zip(lines[::2], lines[1::2]):
            repo, _, rest = head.partition("/")
            parts = rest.split()
            if len(parts) >= 2:
                found.append(Pkg(parts[0], parts[1], summary.strip(), repo))
        joined = "-".join(text.lower().split())
        found.sort(key=lambda p: (p.name != joined, not p.name.startswith(joined), joined not in p.name, len(p.name)))
        return found[:limit]

    def installed(self):
        return {p[0]: p[1] for p in table(self.query("pacman", "-Qn"), " ", 2)}

    def updates(self):
        text = self.query("checkupdates", "--nocolor", timeout=90) if self.has("checkupdates") else ""
        if not text and self.has("fakeroot"):
            text = self._check()
        text = text or self.query("pacman", "-Qu")
        found = re.findall(r"^(\S+) (\S+) -> (\S+)(?!.*\[ignored\])", text, re.M)
        return [tuple(f) for f in found]

    def _check(self):
        """Como checkupdates: consulta con una copia de la base, sin tocar la del sistema."""
        db = CACHE / "pacman-db"
        (db / "sync").mkdir(parents=True, exist_ok=True)
        if not (db / "local").is_symlink():
            (db / "local").symlink_to("/var/lib/pacman/local")
        self.query("fakeroot", "--", "pacman", "-Sy", "--dbpath", str(db), "--logfile", "/dev/null",
                   "--disable-sandbox", timeout=90)
        return self.query("pacman", "-Qu", "--dbpath", str(db))

    def install(self, pkg, origin=None):
        return [self.step(_("Instalar %1", pkg), "pacman", "-S", "--needed", "--noconfirm", "--", pkg, root=True)]

    def remove(self, pkg):
        return [self.step(_("Quitar %1", pkg), "pacman", "-Rs", "--noconfirm", "--", pkg, root=True)]

    def update(self, pkg):
        return [self.step(_("Actualizar %1", pkg), "pacman", "-Sy", "--noconfirm", "--", pkg, root=True)]

    def update_all(self):
        return [self.step(_("Actualizar el sistema"), "pacman", "-Syu", "--noconfirm", root=True)]

    def refresh(self):
        return [self.step(_("Actualizar la lista de paquetes"), "pacman", "-Sy", "--noconfirm", root=True)]


class Apt(Backend):
    id, name, tool = "apt", "APT", "apt-get"
    distros = ("debian", "ubuntu", "linuxmint", "pop", "elementary", "zorin", "raspbian", "kali")
    about = ("Repositorios de %1", "Debian / Ubuntu")
    env = {"DEBIAN_FRONTEND": "noninteractive"}

    def _apt(self, title, *args):
        return self.step(title, "env", "DEBIAN_FRONTEND=noninteractive", "apt-get", "-y", "-o",
                         "Dpkg::Progress-Fancy=1", *args, root=True)

    def fetch_names(self):
        names = {}
        for line in self.query("apt-cache", "search", "--", ".").splitlines():
            name, _, summary = line.partition(" - ")
            names[name.strip()] = ["", "", summary.strip()]
        return names

    def pkg(self, name):
        found = super().pkg(name)
        text = self.query("apt-cache", "policy", "--", name)
        match = re.search(r"Candidate: (\S+)", text)
        found.version = match[1] if match and match[1] != "(none)" else ""
        return found

    def search(self, text, limit=60):
        words = text.lower().split()
        joined = "-".join(words)
        found = [Pkg(n, "", v[2]) for n, v in self.names().items() if all(w in n or w in v[2].lower() for w in words)]
        found.sort(key=lambda p: (p.name != joined, not p.name.startswith(joined), joined not in p.name, len(p.name)))
        return found[:limit]

    def installed(self):
        text = self.query("dpkg-query", "-W", "-f", "${db:Status-Abbrev}\t${Package}\t${Version}\n")
        return {p[1]: p[2] for p in table(text, "\t", 3) if p[0].startswith("ii")}

    def updates(self):
        text = self.query("apt", "list", "--upgradable")
        return [(n, old, new) for n, new, old in
                re.findall(r"^([^/\s]+)/\S+ (\S+) \S+ \[upgradable from: ([^\]]+)\]", text, re.M)]

    def refresh(self):
        return [self._apt(_("Actualizar la lista de paquetes"), "update")]

    def install(self, pkg, origin=None):
        return [self._apt(_("Instalar %1", pkg), "install", "--", pkg)]

    def remove(self, pkg):
        return [self._apt(_("Quitar %1", pkg), "remove", "--autoremove", "--", pkg)]

    def update(self, pkg):
        return [self._apt(_("Actualizar %1", pkg), "install", "--only-upgrade", "--", pkg)]

    def update_all(self):
        return [*self.refresh(), self._apt(_("Actualizar el sistema"), "upgrade", "--with-new-pkgs")]


class Rpm(Backend):
    def installed(self):
        text = self.query("rpm", "-qa", "--qf", "%{NAME}\t%{VERSION}-%{RELEASE}\n")
        return {p[0]: p[1] for p in table(text, "\t", 2)}


class Dnf(Rpm):
    id, name, tool = "dnf", "DNF", "dnf"
    distros = ("fedora", "rhel", "centos", "rocky", "almalinux", "nobara", "ultramarine")
    about = ("Repositorios de %1", "Fedora / RHEL")

    def fetch_names(self):
        text = self.query("dnf", "-q", "repoquery", "--latest-limit=1", "--qf",
                          "%{name}\t%{version}\t%{repoid}\t%{summary}\n", timeout=180)
        return {p[0]: p[1:4] for p in table(text, "\t", 4)}

    def updates(self):
        text = self.query("dnf", "-q", "check-upgrade", timeout=180).split("Obsoleting")[0]
        have = self.installed()
        found = re.findall(r"^(\S+)\.(?:x86_64|aarch64|noarch|i686)\s+(\S+)\s+\S+", text, re.M)
        return [(n, have.get(n, ""), v.split(":")[-1]) for n, v in found if n in have]

    def install(self, pkg, origin=None):
        return [self.step(_("Instalar %1", pkg), "dnf", "install", "-y", pkg, root=True)]

    def remove(self, pkg):
        return [self.step(_("Quitar %1", pkg), "dnf", "remove", "-y", pkg, root=True)]

    def update(self, pkg):
        return [self.step(_("Actualizar %1", pkg), "dnf", "upgrade", "-y", pkg, root=True)]

    def update_all(self):
        return [self.step(_("Actualizar el sistema"), "dnf", "upgrade", "--refresh", "-y", root=True)]

    def refresh(self):
        return [self.step(_("Actualizar la lista de paquetes"), "dnf", "makecache", "--refresh", root=True)]


class Zypper(Rpm):
    id, name, tool = "zypper", "Zypper", "zypper"
    distros = ("opensuse", "suse", "opensuse-tumbleweed", "opensuse-leap", "sles")
    about = ("Repositorios de %1", "openSUSE")

    def _xml(self, *args):
        text = self.query("zypper", "--xmlout", "--non-interactive", "--no-refresh", *args, timeout=180)
        try:
            return ET.fromstring(text[text.index("<?xml"):])
        except (ValueError, ET.ParseError):
            return ET.Element("stream")

    def fetch_names(self):
        names = {}
        for node in self._xml("search", "--type", "package", "--details").iter("solvable"):
            names.setdefault(node.get("name"), [node.get("edition", ""), node.get("repository", ""), node.get("summary", "")])
        if not any(v[2] for v in names.values()):   # --details no trae resumen
            for node in self._xml("search", "--type", "package").iter("solvable"):
                if node.get("name") in names:
                    names[node.get("name")][2] = node.get("summary", "")
        return names

    def updates(self):
        return [(n.get("name"), n.get("edition-old", ""), n.get("edition", ""))
                for n in self._xml("list-updates").iter("update") if n.get("kind", "package") == "package"]

    def _z(self, title, *args):
        return self.step(title, "zypper", "--non-interactive", *args, root=True)

    def refresh(self):
        return [self._z(_("Actualizar la lista de paquetes"), "refresh")]

    def install(self, pkg, origin=None):
        return [self._z(_("Instalar %1", pkg), "install", "--auto-agree-with-licenses", pkg)]

    def remove(self, pkg):
        return [self._z(_("Quitar %1", pkg), "remove", "--clean-deps", pkg)]

    def update(self, pkg):
        return [self._z(_("Actualizar %1", pkg), "update", "--auto-agree-with-licenses", pkg)]

    def update_all(self):
        rolling = self.system.is_like("opensuse-tumbleweed") or "tumbleweed" in self.system.name.lower()
        return [*self.refresh(), self._z(_("Actualizar el sistema"), "dist-upgrade" if rolling else "update",
                                         "--auto-agree-with-licenses")]


class Xbps(Backend):
    id, name, tool = "xbps", "XBPS", "xbps-install"
    distros = ("void",)
    about = ("Repositorios de %1", "Void Linux")

    def fetch_names(self):
        names = {}
        for line in self.query("xbps-query", "-Rs", "").splitlines():
            match = re.match(r"\[.\] (\S+)\s+(.*)", line)
            if match:
                name, version = split_nvr(match[1])
                names[name] = [version, "", match[2].strip()]
        return names

    def installed(self):
        found = {}
        for line in self.query("xbps-query", "-l").splitlines():
            parts = line.split(None, 2)
            if len(parts) > 1 and parts[0] == "ii":
                name, version = split_nvr(parts[1])
                found[name] = version
        return found

    def updates(self):
        have, found = self.installed(), []
        for line in self.query("xbps-install", "-Mun").splitlines():
            parts = line.split()
            if len(parts) > 1 and parts[1] == "update":
                name, version = split_nvr(parts[0])
                found.append((name, have.get(name, ""), version))
        return found

    def refresh(self):
        return [self.step(_("Actualizar la lista de paquetes"), "xbps-install", "-S", root=True)]

    def install(self, pkg, origin=None):
        return [self.step(_("Instalar %1", pkg), "xbps-install", "-Sy", pkg, root=True)]

    def remove(self, pkg):
        return [self.step(_("Quitar %1", pkg), "xbps-remove", "-Ry", pkg, root=True)]

    def update(self, pkg):
        return [self.step(_("Actualizar %1", pkg), "xbps-install", "-Suy", pkg, root=True)]

    def update_all(self):
        return [self.step(_("Actualizar %1", "XBPS"), "xbps-install", "-Suy", "xbps", root=True),
                self.step(_("Actualizar el sistema"), "xbps-install", "-Suy", root=True)]


class Eopkg(Backend):
    id, name, tool = "eopkg", "eopkg", "eopkg"
    distros = ("solus",)
    about = ("Repositorios de %1", "Solus")

    def fetch_names(self):
        names = {}
        for line in self.query("eopkg", "list-available", "--no-color", timeout=120).splitlines():
            name, sep, summary = line.partition(" - ")
            if sep and " " not in name.strip():
                names[name.strip()] = ["", "", summary.strip()]
        return names

    def installed(self):
        found = {}
        for folder in ("var/lib/eopkg/package", "var/lib/pisi/package"):
            base = self.root / folder
            if base.is_dir():
                for item in base.iterdir():
                    match = re.match(r"(.+)-([^-]+)-(\d+)$", item.name)
                    if match:
                        found[match[1]] = match[2]
        return found

    def updates(self):
        have = self.installed()
        found = [line.partition(" - ")[0].strip() for line in
                 self.query("eopkg", "list-upgrades", "--no-color").splitlines() if " - " in line]
        return [(n, have.get(n, ""), "") for n in found if n in have]

    def refresh(self):
        return [self.step(_("Actualizar la lista de paquetes"), "eopkg", "update-repo", root=True)]

    def install(self, pkg, origin=None):
        return [self.step(_("Instalar %1", pkg), "eopkg", "install", "-y", pkg, root=True)]

    def remove(self, pkg):
        return [self.step(_("Quitar %1", pkg), "eopkg", "remove", "-y", pkg, root=True)]

    def update(self, pkg):
        return [self.step(_("Actualizar %1", pkg), "eopkg", "upgrade", "-y", pkg, root=True)]

    def update_all(self):
        return [self.step(_("Actualizar el sistema"), "eopkg", "upgrade", "-y", root=True)]


class Emerge(Backend):
    """Lee el árbol de Portage directamente: `emerge --search` tarda demasiado."""
    id, name, tool = "emerge", "Portage", "emerge"
    distros = ("gentoo", "funtoo", "calculate")
    about = ("Repositorios de %1", "Gentoo")
    NVR = re.compile(r"(.+?)-(\d[^-]*(?:-r\d+)?)$")

    def fetch_names(self):
        names = {}
        for repo in sorted((self.root / "var/db/repos").glob("*")):
            cache = repo / "metadata/md5-cache"
            for file in cache.glob("*/*") if cache.is_dir() else []:
                match = self.NVR.match(file.name)
                if not match or match[2].startswith("9999"):
                    continue
                full = f"{file.parent.name}/{match[1]}"
                if full in names and _vkey(names[full][0]) >= _vkey(match[2]):
                    continue
                text = file.read_text(errors="replace")
                summary = re.search(r"^DESCRIPTION=(.*)$", text, re.M)
                names[full] = [match[2], repo.name, summary[1] if summary else ""]
        return names

    def lookup(self, candidates):
        by_name = {}
        for full in self.names():
            by_name.setdefault(full.split("/")[1], full)
        return next((self.pkg(by_name[c]) for c in candidates if c in by_name), None)

    def installed(self):
        found = {}
        for folder in (self.root / "var/db/pkg").glob("*/*"):
            if match := self.NVR.match(folder.name):
                found[f"{folder.parent.name}/{match[1]}"] = match[2]
        return found

    def updates(self):
        text = self.query("emerge", "--pretend", "--update", "--deep", "--newuse", "--color=n", "@world", timeout=180)
        return parse_emerge(text)

    def _e(self, title, *args):
        return self.step(title, "emerge", "--ask=n", "--autounmask-write=n", "--quiet-build=y", *args, root=True)

    def refresh(self):
        return [self.step(_("Actualizar la lista de paquetes"), "emerge", "--sync", "--quiet", root=True)]

    def install(self, pkg, origin=None):
        return [self._e(_("Compilar e instalar %1", pkg), "--noreplace", pkg)]

    def remove(self, pkg):
        return [self.step(_("Quitar %1", pkg), "emerge", "--ask=n", "--depclean", pkg, root=True)]

    def update(self, pkg):
        return [self._e(_("Actualizar %1", pkg), "--update", "--oneshot", pkg)]

    def update_all(self):
        return [*self.refresh(), self._e(_("Actualizar el sistema"), "--update", "--deep", "--newuse", "@world")]


def _vkey(version):
    return [int(p) if p.isdigit() else -1 for p in re.split(r"[^0-9]+", version) if p]


def parse_emerge(text):
    found = []
    for flags, name, new, old in re.findall(r"^\[ebuild([^\]]*)\]\s+(\S+?)-(\d\S*)(?:\s+\[(\d[^\]]*)\])?", text, re.M):
        if "U" in flags and old:
            found.append((name, old.split("::")[0], new.split("::")[0]))
    return found


class Apk(Backend):
    id, name, tool = "apk", "APK", "apk"
    distros = ("alpine", "postmarketos", "chimera")
    about = ("Repositorios de %1", "Alpine Linux")

    def fetch_names(self):
        names = {}
        for line in self.query("apk", "search", "-v").splitlines():
            full, _, summary = line.partition(" - ")
            match = re.match(r"(.+)-(\d[^-]*-r\d+)$", full.strip())
            if match:
                names[match[1]] = [match[2], "", summary.strip()]
        return names

    def installed(self):
        found = re.findall(r"^(\S+)-(\d[^-\s]*-r\d+)\s.*\[installed", self.query("apk", "list", "-I"), re.M)
        return dict(found)

    def updates(self):
        return [tuple(f) for f in re.findall(r"^(\S+)-(\d[^-\s]*-r\d+)\s+<\s+(\S+)",
                                             self.query("apk", "version", "-l", "<"), re.M)]

    def refresh(self):
        return [self.step(_("Actualizar la lista de paquetes"), "apk", "update", root=True)]

    def install(self, pkg, origin=None):
        return [self.step(_("Instalar %1", pkg), "apk", "add", pkg, root=True)]

    def remove(self, pkg):
        return [self.step(_("Quitar %1", pkg), "apk", "del", pkg, root=True)]

    def update(self, pkg):
        return [self.step(_("Actualizar %1", pkg), "apk", "add", "--upgrade", pkg, root=True)]

    def update_all(self):
        return [self.step(_("Actualizar el sistema"), "apk", "upgrade", "--update-cache", root=True)]


NATIVE = [Pacman, Apt, Dnf, Zypper, Xbps, Eopkg, Emerge, Apk]
