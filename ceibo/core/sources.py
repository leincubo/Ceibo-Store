"""Qué orígenes existen en este equipo y cuáles están activados."""
from ..backends.deps import Deps
from ..backends.extra import EXTRA
from ..backends.native import NATIVE
from .i18n import _
from .system import System

FOREIGN = ("Vas a activar los repositorios y el gestor de paquetes de otra distribución (%1). Está pensado para Bedrock "
           "Linux, donde conviven varias distros. En un sistema normal puede fallar o dañar la instalación.")


class Sources:
    def __init__(self, settings, system=None):
        self.settings = settings
        self.system = system or System()
        self.native = None if self.system.immutable else self._find_native()
        self.items = {}
        for cls in EXTRA:
            self.items[cls.id] = cls(self.system)
        if self.native:
            self.items[self.native.id] = self.native
        for name, root in self.system.strata().items():
            for cls in NATIVE:
                backend = cls(self.system, name, root)
                if backend.available() and not (self.native and cls is type(self.native) and self._is_init(root)):
                    self.items[backend.id] = backend
        for cls in NATIVE:                      # los demás se ven, pero apagados
            if cls.id not in self.items and not any(i.startswith(cls.id + "@") for i in self.items):
                self.items[cls.id] = cls(self.system)
        self.deps = Deps(self.system, self.native, self.items.get("aur") if self.usable(self.items["aur"]) else None)

    def _find_native(self):
        options = [cls(self.system) for cls in NATIVE]
        ready = [b for b in options if b.available()]
        return next((b for b in ready if self.system.is_like(*b.distros)), ready[0] if len(ready) == 1 else None)

    def _is_init(self, root):
        from .system import os_release
        return os_release(root).get("ID") == self.system.release.get("ID")

    def group(self, backend):
        if backend is self.native:
            return "system"
        return backend.kind if backend.kind != "system" else "foreign"

    def usable(self, backend):
        """¿Tiene sentido en esta distro? (no exige que ya esté instalado)"""
        if backend.kind == "universal":
            return True
        if backend.kind == "community":
            return bool(self.native) and self.system.is_like(*backend.distros) and backend.distros[0] in {
                "pacman": ("arch",), "dnf": ("fedora",)}.get(self.native.id, ())
        return backend.available()

    def enabled(self, backend):
        if hasattr(backend, "repo_toggle"):
            return self.usable(backend) and backend.enabled()
        default = backend is self.native or backend.id == "flatpak"
        return self.settings["sources"].get(backend.id, default) and self.usable(backend)

    def active(self):
        return [b for b in self.items.values() if self.enabled(b) and not hasattr(b, "repo_toggle")]

    def set(self, bid, on):
        self.settings["sources"] = {**self.settings["sources"], bid: bool(on)}

    def warning(self, backend):
        if self.group(backend) == "foreign":
            return _(FOREIGN, backend.name)
        return "\n\n".join(_(*part) for part in backend.warning)

    def label(self, bid):
        backend = self.items.get(bid)
        if not backend:
            return bid
        if backend is self.native:
            return _("Repositorios de %1", self.system.release.get("NAME", "Linux"))
        return backend.name + (f" ({backend.stratum})" if backend.stratum else "")
