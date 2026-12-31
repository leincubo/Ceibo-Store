"""Ajustes del usuario y registro de lo que Ceibo instaló por su cuenta."""
import threading
import time
import uuid

from .system import CONFIG, DATA, read_json, write_json

DEFAULTS = {"style": "mac", "dark": None, "theme": "", "flavor": "mocha", "accent": "mauve", "sources": {}, "consents": [], "technical": False, "language": "system", "asked": False, "autoupdate": True}


class Settings:
    def __init__(self):
        self.path = CONFIG / "config.json"
        self.data = {**DEFAULTS, **read_json(self.path, {})}

    def __getitem__(self, key):
        return self.data[key]

    def __setitem__(self, key, value):
        self.data[key] = value
        write_json(self.path, self.data)

    def consent(self, key):
        if key not in self.data["consents"]:
            self["consents"] = [*self.data["consents"], key]


class Registry:
    """Archivos que creó Ceibo, para poder desinstalar exactamente eso."""

    def __init__(self):
        self.path = DATA / "registry.json"
        self.lock = threading.Lock()

    def all(self):
        return read_json(self.path, [])

    def get(self, rid):
        return next((e for e in self.all() if e["id"] == rid), None)

    def add(self, **entry):
        with self.lock:
            items = [e for e in self.all() if (e["kind"], e["name"]) != (entry["kind"], entry["name"])]
            entry = {"id": uuid.uuid4().hex[:12], "date": int(time.time()), **entry}
            write_json(self.path, [*items, entry])
            return entry

    def update(self, rid, **changes):
        with self.lock:
            write_json(self.path, [{**e, **changes} if e["id"] == rid else e for e in self.all()])

    def drop(self, rid):
        with self.lock:
            write_json(self.path, [e for e in self.all() if e["id"] != rid])
