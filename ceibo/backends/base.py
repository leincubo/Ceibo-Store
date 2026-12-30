"""Contrato común. Cada gestor solo traduce a comandos que ya existen."""
import time
from dataclasses import dataclass, field
from pathlib import Path

from ..core.steps import Step
from ..core.system import CACHE, out, read_json, slug, which, write_json


@dataclass
class Pkg:
    name: str
    version: str = ""
    summary: str = ""
    repo: str = ""
    extra: dict = field(default_factory=dict)


class Backend:
    id = name = tool = ""
    kind = "system"             # system | universal | community
    distros = ()                # ID / ID_LIKE donde es el gestor propio
    warning = ()                # partes traducibles; si hay, se confirma la primera vez
    about = ""                  # texto, o (texto, valor de %1)

    def __init__(self, system, stratum="", root=Path("/")):
        self.system, self.stratum, self.root = system, stratum, Path(root)
        if stratum:
            self.id = f"{self.id}@{stratum}"
        self._names = None

    # ----- ejecución -----
    @property
    def prefix(self):
        return [which("strat") or "/bedrock/bin/strat", "-r", self.stratum] if self.stratum else []

    def has(self, tool):
        if self.stratum:
            return any((self.root / d / tool).exists() for d in ("usr/bin", "bin", "usr/sbin", "sbin", "usr/local/bin"))
        return bool(which(tool))

    def available(self):
        return self.has(self.tool)

    def query(self, *argv, timeout=60):
        return out([*self.prefix, *argv], timeout)

    def step(self, title, *argv, root=False, **kw):
        return Step(title, [*self.prefix, *argv], root=root, **kw)

    # ----- consultas -----
    def fetch_names(self):
        """{nombre: [versión, repo, resumen]} de todo lo disponible."""
        return {}

    def names(self, refresh=False):
        if self._names is None or refresh:
            file = CACHE / f"names-{slug(self.id)}.json"
            saved = read_json(file, {})
            if refresh or time.time() - saved.get("time", 0) > 86400 or not saved.get("names"):
                fresh = self.fetch_names()
                if fresh:
                    saved = {"time": time.time(), "names": fresh}
                    write_json(file, saved)
            self._names = saved.get("names", {})
        return self._names

    def pkg(self, name):
        version, repo, summary = self.names()[name]
        return Pkg(name, version, summary, repo)

    def search(self, text, limit=60):
        words = text.lower().split()
        joined = "-".join(words)
        found = [n for n, v in self.names().items() if all(w in n.lower() or w in v[2].lower() for w in words)]
        found.sort(key=lambda n: (n.lower() != joined, not n.lower().startswith(joined), joined not in n.lower(), len(n)))
        return [self.pkg(n) for n in found[:limit]]

    def lookup(self, candidates):
        """El primer candidato que exista tal cual en este gestor."""
        names = self.names()
        return next((self.pkg(n) for n in candidates if n in names), None)

    def installed(self):
        """{nombre: versión}"""
        return {}

    def updates(self):
        """[(nombre, versión actual, versión nueva)]"""
        return []

    # ----- acciones: devuelven pasos, no ejecutan nada -----
    def prepare(self, deps):
        """Pasos para instalar el propio gestor si falta. Solo se usan al instalar algo."""
        return []

    def refresh(self):
        return []

    def install(self, pkg, origin=None):
        raise NotImplementedError

    def remove(self, pkg):
        raise NotImplementedError

    def update(self, pkg):
        return self.install(pkg)

    def update_all(self):
        return []


def table(text, sep="\t", cols=1):
    for line in text.splitlines():
        parts = [p.strip() for p in line.split(sep)]
        if len(parts) >= cols and parts[0]:
            yield parts


def split_nvr(text):
    """«foo-bar-1.2_3» → («foo-bar», «1.2_3»)"""
    name, _, version = text.rpartition("-")
    return name, version
