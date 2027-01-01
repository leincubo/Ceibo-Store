"""Puente entre la interfaz y los gestores. Consulta en hilos; nunca bloquea la ventana."""
import html
import json
import os
import re
import shlex
import subprocess
import time
from collections import Counter
from concurrent.futures import ThreadPoolExecutor, as_completed
from pathlib import Path

from PySide6.QtCore import Property, QObject, Qt, QTimer, QUrl, Signal, Slot
from PySide6.QtGui import QDesktopServices, QGuiApplication, QImageReader

from . import __version__
from .backends.deps import Missing
from .backends.langs import LANGS, WARNING as LANG_WARNING
from .core import ceibos, filters, i18n, images
from .core.catalog import CATEGORIES, Catalog
from .core.i18n import _, tr
from .core.jobs import Job, JobQueue
from .core.sources import Sources
from .core.steps import Step
from .core.store import Registry, Settings
from .core.system import CACHE, HOME, USER_SHARE, full_path, get_json, read_json, write_json
from .installers import appimage, archive, common, script
from .updater import Updater

CURATED = ["org.mozilla.firefox", "org.videolan.VLC", "org.libreoffice.LibreOffice", "org.gimp.GIMP", "com.spotify.Client",
           "com.discordapp.Discord", "com.valvesoftware.Steam", "com.obsproject.Studio", "org.telegram.desktop",
           "org.inkscape.Inkscape", "org.blender.Blender", "org.kde.kdenlive", "com.visualstudio.code", "org.audacityteam.Audacity"]
FLATHUB_API = "https://flathub.org/api/v2/collection/"


class Controller(QObject):
    _ui = Signal(object)                    # ejecuta una función en el hilo de la interfaz
    readyChanged = Signal()
    settingsChanged = Signal()
    languageChanged = Signal()
    sourcesChanged = Signal()
    homeChanged = Signal()
    resultsChanged = Signal()
    appChanged = Signal()
    installedChanged = Signal()
    updatesChanged = Signal()
    filtersChanged = Signal(str)            # pantalla
    langChanged = Signal()
    fileChanged = Signal()
    scriptChanged = Signal()
    toast = Signal(str, bool)               # mensaje, es_error
    askConsent = Signal(str, str, str)      # clave, título, texto
    askShortcut = Signal(str, str)          # id del registro, nombre
    askTerminal = Signal(QObject)

    def __init__(self, parent=None):
        super().__init__(parent)
        self._ui.connect(lambda f: f(), Qt.QueuedConnection)
        self.pool = ThreadPoolExecutor(8)
        self.settings, self.registry = Settings(), Registry()
        self._system_theme = ceibos.theme()
        self._needs_language = False
        i18n.use(self._wanted_language())
        self._language_timer = QTimer(self, interval=3000, timeout=self._follow_system)
        self._language_timer.start()
        QGuiApplication.instance().applicationStateChanged.connect(self._window_state)
        self.sources = Sources(self.settings)
        self.catalog = Catalog()
        self.queue = JobQueue(self)
        self.queue.wantsTerminal.connect(self.askTerminal)
        self.formats = {bytes(f).decode() for f in QImageReader.supportedImageFormats()}
        self._ready = False
        self._home, self._results, self._extra = [], [], []
        self._searching, self._query, self._token = False, "", 0
        self._found, self._chosen = [], {"search": {}, "installed": {}, "updates": {}}     # filtros elegidos en cada pantalla
        self._app, self._app_busy, self._app_token = {}, False, 0
        self._have = {}                     # {origen: {paquete: versión}}
        self._updates, self._updates_busy, self._updates_time = [], False, 0
        self._lang = {"id": "", "results": [], "installed": [], "busy": False, "searched": False}
        self._lang_token = 0
        self._file, self._script = {"busy": False}, {"busy": False}
        self._updater = Updater(self)
        self._pending = {}                  # acciones que esperan confirmación

    # ----- utilidades -----
    def later(self, func, *args):
        def run():
            try:
                func(*args)
            except Exception as err:  # noqa: BLE001
                print(f"[ceibo] {func.__name__}: {type(err).__name__}: {err}")
        return self.pool.submit(run)

    def ui(self, func):
        self._ui.emit(func)

    def _guard(self, key, title, text, action):
        """Ejecuta la acción, pidiendo confirmación la primera vez si hace falta."""
        if not text or key in self.settings["consents"]:
            return action()
        self._pending[key] = action
        self.askConsent.emit(key, title, text)

    @Slot(str, bool)
    def answerConsent(self, key, yes):
        action = self._pending.pop(key, None)
        if yes and action:
            if not key.startswith("once:"):
                self.settings.consent(key)
            action()
        else:
            self.sourcesChanged.emit()      # devuelve los interruptores a su sitio

    # ----- idioma -----
    def _wanted_language(self):
        """Idioma que corresponde ahora. Anota si hay que preguntarlo."""
        chosen = self.settings["language"]
        if chosen in i18n.CODES:
            self._needs_language = False
            return chosen
        code, _origin = i18n.detect(slow=False)
        self._needs_language = not code and not self.settings["asked"]
        return code or i18n.from_session() or "en"

    def _follow_system(self):
        if (fresh := ceibos.theme()) != self._system_theme:
            self._system_theme = fresh
            self.settingsChanged.emit()
        if self.settings["language"] == "system":
            self._apply_language()

    def _window_state(self, state):
        # GNOME se consulta por D-Bus: en un hilo y solo al volver a la ventana.
        if state == Qt.ApplicationActive and self.settings["language"] == "system" and i18n.desktop_name() == "GNOME":
            self.later(i18n.from_gnome)

    def _apply_language(self):
        asked, code = self._needs_language, self._wanted_language()
        if code == i18n.current():
            if asked != self._needs_language:
                self.languageChanged.emit()
            return
        i18n.use(code)
        self.languageChanged.emit()
        if self._lang["id"]:
            self._set_lang(about=tr(next(x for x in LANGS if x.id == self._lang["id"]).about))
        self._emit_installed()
        self.sourcesChanged.emit()
        if self._ready:
            self.later(self._reload_catalog, code)

    def _reload_catalog(self, code):
        """Vuelve a leer las fichas en el idioma nuevo."""
        time.sleep(0.2)
        if code == i18n.current():
            self._load_catalog(code)
        if code != i18n.current():
            return                          # se cambió otra vez mientras tanto

        def show():
            apps = self.catalog.apps
            self._updates = [{**u, "name": apps[u["key"]]["name"]} if u["key"] in apps else u for u in self._updates]
            self.updatesChanged.emit()
            self._emit_installed()
            if self._query:
                self._rank()
        self.ui(show)

    def _load_catalog(self, code=""):
        native = self.sources.native
        self.catalog.load(native.id if native else "", {b.id: b.root for b in self.sources.active() if b.kind == "system"}, code)

    strings = Property(str, lambda s: json.dumps(i18n.strings()), notify=languageChanged)
    language = Property(str, lambda s: s.settings["language"], notify=languageChanged)
    currentLanguage = Property(str, lambda s: i18n.current(), notify=languageChanged)
    needsLanguage = Property(bool, lambda s: s._needs_language, notify=languageChanged)
    allLanguages = Property("QVariantList", lambda s: [{"code": c, "name": n, "flag": f} for c, n, f in i18n.LANGUAGES], constant=True)

    @Slot(str)
    def setLanguage(self, code):
        self.settings["asked"] = True
        self.settings["language"] = code if code in i18n.CODES else "system"
        self._apply_language()
        self.languageChanged.emit()

    # ----- arranque -----
    def start(self):
        self.later(self._load)

    def _load(self):
        code = i18n.current()
        self._load_catalog(code)
        if code != i18n.current():
            self._load_catalog(i18n.current())      # eligieron otro idioma mientras cargaba
        self._refresh_installed()
        self.ui(self._set_ready)
        self._load_home()
        if "jxl" not in self.formats:
            with self.catalog.lock:
                paths = [QUrl(i).toLocalFile() for a in self.catalog.apps.values() for i in a["icons"][:1] if i.endswith(".jxl")]
            if images.convert_jxl(paths):
                self.ui(self._emit_installed)
        for backend in self.sources.active():
            if backend.kind == "system":
                backend.names()             # calienta la caché para las búsquedas
        self.ui(self._updater.auto)
        self._check_updates()

    def _set_ready(self):
        self._ready = True
        self.readyChanged.emit()
        if self._query:
            self.search(self._query)

    def _refresh_installed(self):
        have = {}
        for backend in self.sources.active():
            if backend.available() or backend.id == "aur":
                have[backend.id] = backend.installed()
                if backend.id != "flatpak":
                    self.catalog.set_installed(backend.id, have[backend.id])
        self._have = have
        images.forget_theme()
        self.ui(self._emit_installed)

    def _emit_installed(self):
        self.installedChanged.emit()
        self.homeChanged.emit()
        self.resultsChanged.emit()
        self.appChanged.emit()

    def _load_home(self):
        file = CACHE / "home.json"
        data = read_json(file, {})
        if time.time() - data.get("time", 0) > 6 * 3600:
            fresh = {"time": time.time()}
            for name in ("popular", "trending", "recently-added"):
                try:
                    hits = get_json(f"{FLATHUB_API}{name}?page=1&per_page=24", timeout=8)["hits"]
                    fresh[name] = [h["app_id"] for h in hits]
                except (OSError, ValueError, KeyError):
                    fresh[name] = data.get(name, [])
            if fresh["popular"]:
                write_json(file, fresh)
            data = fresh
        rows = [("Populares", data.get("popular") or CURATED), ("En tendencia", data.get("trending", [])),
                ("Recién llegadas", data.get("recently-added", []))]
        home = [(title, [k for k in map(str.lower, ids) if k in self.catalog.apps]) for title, ids in rows]
        self.ui(lambda: (setattr(self, "_home", [r for r in home if r[1]]), self.homeChanged.emit()))

    # ----- fichas para la interfaz -----
    def _icons(self, app):
        good = []
        for icon in list(app["icons"]):
            if icon.startswith("theme:"):
                icon = images.theme_icon(icon[6:])
            elif icon.endswith(".jxl") and "jxl" not in self.formats:
                copy = images.jxl_copy(QUrl(icon).toLocalFile())
                icon = copy.as_uri() if copy.exists() else ""
            if icon and icon not in good:
                good.append(icon)
        # Último recurso antes de la inicial: el icono instalado con el nombre del paquete.
        for bid, origin in list(app["origins"].items()):
            if not good and origin["pkg"] in self._have.get(bid, {}) and (icon := images.theme_icon(origin["pkg"])):
                good.append(icon)
        return good[:5]

    def _installed_in(self, app):
        return [b for b, o in list(app["origins"].items()) if o["pkg"] in self._have.get(b, {})]

    def _active(self):
        return {b.id for b in self.sources.active()}

    def _card(self, key, active):
        app = self.catalog.apps[key]
        return {"key": key, "name": app["name"], "summary": app["summary"], "icons": self._icons(app),
                "installed": bool(self._installed_in(app)), "dev": app["dev"],
                "sources": [self.sources.items[b].name for b in list(app["origins"]) if b in active]}

    def _cards(self, keys):
        """Fichas de una lista. Si dos programas distintos se llaman igual, muestra también su paquete."""
        active = self._active()             # una vez por lista: hay categorías con más de mil apps
        cards = [self._card(k, active) for k in keys if k in self.catalog.apps]
        repeated = Counter(c["name"].lower() for c in cards)
        for card in cards:
            app = self.catalog.apps[card["key"]]
            if repeated[card["name"].lower()] > 1 or app.get("apart"):
                card["note"] = next(iter(app["origins"].values()), {}).get("pkg", "")
        return cards

    def _visible(self, key, active=None):
        app = self.catalog.apps.get(key)
        return bool(app) and bool((self._active() if active is None else active) & set(app["origins"]))

    ready = Property(bool, lambda s: s._ready, notify=readyChanged)
    version = Property(str, lambda s: __version__, constant=True)
    distro = Property(str, lambda s: s.sources.system.name, constant=True)
    distroNote = Property(str, lambda s: _("Tu sistema es inmutable: se usan Flatpak, AppImage y lenguajes.") if
                          s.sources.system.immutable else "" if s.sources.native else
                          _("No reconozco el gestor de paquetes de tu distro. Flatpak y el resto funcionan igual."),
                          notify=languageChanged)
    jobs = Property(QObject, lambda s: s.queue, constant=True)
    style = Property(str, lambda s: s.settings["style"], notify=settingsChanged)
    updater = Property(QObject, lambda s: s._updater, constant=True)
    autoupdate = Property(bool, lambda s: s.settings["autoupdate"], notify=settingsChanged)
    technical = Property(bool, lambda s: s.settings["technical"], notify=settingsChanged)

    def _follows(self):
        """Sin un modo elegido a mano, manda el tema de CeibOS si está activado."""
        return bool(self._system_theme) and not self.settings["theme"] and self.settings["dark"] is None

    def _look(self, key):
        return (self._system_theme if self._follows() else self.settings)[key]

    def _theme(self):
        name = self._look("theme")
        return name if name in ("oled", "catppuccin") else ""

    def _dark(self):
        if self._theme():                   # OLED y Catppuccin traen su propio claro u oscuro
            return self._theme() == "oled" or self._look("flavor") != "latte"
        if self._follows():
            return self._look("theme") == "dark"
        if self.settings["dark"] is None:
            return QGuiApplication.styleHints().colorScheme() == Qt.ColorScheme.Dark
        return self.settings["dark"]
    dark = Property(bool, _dark, notify=settingsChanged)
    theme = Property(str, _theme, notify=settingsChanged)            # "", oled o catppuccin
    flavor = Property(str, lambda s: s._look("flavor"), notify=settingsChanged)
    accent = Property(str, lambda s: s._look("accent"), notify=settingsChanged)
    ownFlavor = Property(str, lambda s: s.settings["flavor"], notify=settingsChanged)       # los del usuario, aunque mande el sistema
    ownAccent = Property(str, lambda s: s.settings["accent"], notify=settingsChanged)
    systemTheme = Property("QVariantMap", lambda s: s._system_theme, notify=settingsChanged)
    followsSystem = Property(bool, _follows, notify=settingsChanged)

    @Slot(str)
    def setTheme(self, name):
        if name in ("light", "dark"):
            self.settings["dark"] = name == "dark"
        elif name == "system":
            self.settings["dark"] = None
        self.settings["theme"] = name if name in ("oled", "catppuccin") else ""
        self.settingsChanged.emit()

    @Slot(str, "QVariant")
    def setSetting(self, key, value):
        if key in ("style", "dark", "technical", "flavor", "accent", "autoupdate"):
            self.settings[key] = value
            self.settingsChanged.emit()
            if key == "technical":
                self.installedChanged.emit()

    # ----- portada y categorías -----
    @Slot(result="QVariantList")
    def home(self):
        return [{"title": _(t), "apps": self._cards([k for k in keys if self._visible(k)][:24])} for t, keys in self._home]

    categories = Property("QVariantList", lambda s: [{"id": c[0], "name": _(c[1])} for c in CATEGORIES],
                          notify=languageChanged)

    @Slot(str, result="QVariantList")
    def category(self, cid):
        active = self._active()
        return self._cards([k for k in self.catalog.category(cid) if self._visible(k, active)])

    # ----- búsqueda -----
    searching = Property(bool, lambda s: s._searching, notify=resultsChanged)
    query = Property(str, lambda s: s._query, notify=resultsChanged)
    results = Property("QVariantList", lambda s: s._cards(s._results), notify=resultsChanged)
    extraResults = Property("QVariantList", lambda s: s._cards(s._extra), notify=resultsChanged)

    # ----- filtros -----
    def _picks(self, page, rows):
        names = {b.id: b.name for b in self.sources.items.values()} | {r["backend"]: r["label"] for r in rows if "label" in r}
        states = [("installed", _("Instaladas")), ("available", _("Sin instalar")), ("pending", _("Con actualización"))]
        kinds = [("app", _("Aplicaciones")), ("lang", _("Lenguajes")), ("system", _("Sistema"))]
        fields = {"source": (_("Gestor"), sorted(names.items(), key=lambda n: n[1].lower())), "kind": (_("Tipo"), kinds),
                  "state": (_("Estado"), states[:2] if page == "search" else states[2:])}
        use = ("source", "state") if page != "updates" else ("source", "kind")
        sorts = [("za", _("Nombre (Z–A)")), ("source", _("Gestor"))]
        if page == "search":
            sorts = [("az", _("Nombre (A–Z)")), sorts[0]]
        first = _("Relevancia") if page == "search" else _("Nombre (A–Z)")
        picks = filters.picks(rows, [(f, *fields[f]) for f in use], self._chosen[page], (_("Ordenar"), [("", first), *sorts]))
        for pick in picks[:-1]:
            pick["options"].insert(0, {"id": "", "name": _("Cualquiera"), "count": -1})
        return picks

    @Slot(str, str, str)
    def setFilter(self, page, name, value):
        self._chosen[page][name] = value
        self._filtered(page)

    @Slot(str)
    def clearFilters(self, page):
        if any(self._chosen[page].values()):
            self._chosen[page] = {}
            self._filtered(page)

    def _filtered(self, page):
        if page == "search":
            self._rank()
        self.filtersChanged.emit(page)

    searchPicks = Property("QVariantList", lambda s: s._picks("search", s._found) if s._found else [], notify=resultsChanged)

    @Slot(str)
    def search(self, text):
        self._query, self._token = text.strip(), self._token + 1
        if not self._query or not self._ready:
            self._results, self._extra, self._found, self._searching = [], [], [], False
            return self.resultsChanged.emit()
        self._searching = True
        self._rank()
        self.later(self._search_backends, self._query, self._token)

    def _rank(self):
        chosen, active = self._chosen["search"], {b.id for b in self.sources.active()}
        self._found = []
        for key in self.catalog.search(self._query, 400) if self._query else []:
            app = self.catalog.apps[key]
            origins, own = [b for b in list(app["origins"]) if b in active], self._installed_in(app)
            if origins:
                # «Flatpak» + «Instaladas» quiere decir instaladas desde Flatpak.
                source = own if chosen.get("state") == "installed" else origins
                self._found.append({"key": key, "name": app["name"], "app": app["app"], "facets": {
                    "source": source, "state": ["installed" if own else "available"]}})
        rows = filters.apply(self._found, chosen)
        self._results = [r["key"] for r in rows if r["app"]][:60]
        self._extra = [r["key"] for r in rows if not r["app"]][:60]
        self.resultsChanged.emit()

    def _search_backends(self, text, token):
        time.sleep(0.25)                    # espera a que se termine de escribir
        if token != self._token:
            return
        with ThreadPoolExecutor(6) as pool:
            tasks = {pool.submit(b.search, text): b for b in self.sources.active()}
            for task in as_completed(tasks):
                backend = tasks[task]
                try:
                    found = task.result()
                except Exception as err:  # noqa: BLE001 - un origen caído no frena a los demás
                    print(f"[ceibo] búsqueda en {backend.id}: {err}")
                    continue
                if token != self._token:
                    return
                for pkg in found:
                    self.catalog.add_pkg(backend.id, pkg)
                self.ui(lambda: token == self._token and self._rank())
        self.ui(lambda: token == self._token and (setattr(self, "_searching", False), self.resultsChanged.emit()))

    # ----- ficha de una app -----
    appBusy = Property(bool, lambda s: s._app_busy, notify=appChanged)

    def _detail(self):
        app = self.catalog.apps.get(self._app.get("key"))
        if not app:
            return {}
        origins, pending = [], {(u["backend"], u["pkg"]): u for u in self._updates if u["type"] == "pkg"}
        for backend in self.sources.active():
            if origin := app["origins"].get(backend.id):
                have = self._have.get(backend.id, {})
                update = pending.get((backend.id, origin["pkg"])) if origin["pkg"] in have else None
                origins.append({"pending": bool(update),
                                "news": (update["new"] if update["new"] != update["old"] else "") if update else "",
                                "backend": backend.id, "label": self.sources.label(backend.id), "short": backend.name,
                                "pkg": origin["pkg"], "version": have.get(origin["pkg"]) or origin["version"],
                                "summary": origin["summary"] or "", "installed": origin["pkg"] in have, "repo": origin["repo"],
                                "community": backend.kind == "community" or self.sources.group(backend) == "foreign",
                                "votes": origin.get("votes", -1), "outdated": origin.get("outdated", False)})
        order = {"system": 0, "universal": 1, "community": 2, "foreign": 3}
        origins.sort(key=lambda o: order[self.sources.group(self.sources.items[o["backend"]])])
        return {**self._card(app["key"], self._active()), "desc": app["desc"] or f"<p>{html.escape(app['summary'])}</p>",
                "shots": [s for s in app["shots"] if s.startswith("https://")], "home": app["home"], "license": app["license"],
                "origins": origins, "canOpen": bool(self._launcher(app))}

    app = Property("QVariantMap", _detail, notify=appChanged)

    @Slot(str)
    def openApp(self, key):
        if key not in self.catalog.apps:
            return
        self._app, self._app_busy = {"key": key}, True
        self._app_token += 1
        self.appChanged.emit()
        self.later(self._resolve, key, self._app_token)

    def _resolve(self, key, token):
        """Busca la misma app en los orígenes activos que todavía no la mostraron."""
        app = self.catalog.apps[key]
        names = self.catalog.candidates(app) if app["app"] else [next(iter(app["origins"].values()))["pkg"]]

        def one(backend):
            origin = app["origins"].get(backend.id)
            if origin:
                if not origin["version"] and backend.kind == "system":
                    pkg = backend.lookup([origin["pkg"]])
                    if pkg:
                        origin.update(version=pkg.version, repo=pkg.repo)
                return
            if not app["app"] and backend.kind != "community":
                return
            pkg = backend.lookup(names) if names else None
            if pkg:
                app["origins"][backend.id] = {"pkg": pkg.name, "version": pkg.version, "repo": pkg.repo, "summary": pkg.summary,
                                              **{k: v for k, v in pkg.extra.items() if k in ("classic", "votes", "outdated")}}
        with ThreadPoolExecutor(6) as pool:
            for task in as_completed([pool.submit(one, b) for b in self.sources.active()]):
                if err := task.exception():
                    print(f"[ceibo] origen: {err}")
                self.ui(self.appChanged.emit)

        def finish():
            if token == self._app_token:
                self._app_busy = False
                self.appChanged.emit()
        self.ui(finish)

    @Slot(str, result=str)
    def recipe(self, pkg):
        try:
            return self.sources.items["aur"].recipe(pkg)
        except (OSError, ValueError) as err:
            return _("No pude descargar la receta: %1", err)

    # ----- instalar / quitar / actualizar -----
    def _run(self, verb, name, build, key="", icons=None, action="install", after=None):
        """Calcula los pasos en un hilo (puede consultar la red) y encola el trabajo."""
        def work():
            try:
                steps = build()
            except (Missing, ValueError, OSError, KeyError, StopIteration) as err:
                message = str(err) or _("No se pudo preparar la operación.")
                return self.ui(lambda: self.toast.emit(message, True))
            self.ui(lambda: self._enqueue(_(verb, name), steps, key, icons, action, after, name))
        self.later(work)

    def _enqueue(self, title, steps, key, icons, action, after, name=""):
        def done(ok):
            self.toast.emit(_("%1: listo", title) if ok else _("%1: no se completó", title), not ok)
            self.later(self._after_job, after if ok else None)
        self.queue.add(Job(title, steps, key, icons, action, done, self.queue, name))

    def _after_job(self, after):
        self._refresh_installed()
        if after:
            after()
        self.ui(self.sourcesChanged.emit)

    @Slot(str, str)
    def install(self, key, bid):
        app, backend = self.catalog.apps[key], self.sources.items[bid]
        origin = app["origins"][bid]

        def go():
            self._run("Instalar %1", app["name"], lambda: [*backend.prepare(self.sources.deps),
                                                           *backend.install(origin["pkg"], origin)], key, self._icons(app))
        self._guard(bid, _("Antes de usar %1", backend.name), self.sources.warning(backend), go)

    @Slot(str, str)
    def remove(self, key, bid):
        app, backend = self.catalog.apps[key], self.sources.items[bid]
        self._run("Quitar %1", app["name"], lambda: backend.remove(app["origins"][bid]["pkg"]), key, self._icons(app), "remove")

    def _launcher(self, app):
        for bid in self._installed_in(app):
            pkg = app["origins"][bid]["pkg"]
            if bid == "flatpak":
                return ["flatpak", "run", pkg]
            if bid == "snap":
                return ["snap", "run", pkg]
        if self._installed_in(app) and app["id"]:
            file = app["id"] if app["id"].endswith(".desktop") else app["id"] + ".desktop"
            for base in (USER_SHARE, *map(Path, os.environ.get("XDG_DATA_DIRS", "/usr/local/share:/usr/share").split(":"))):
                if (base / "applications" / file).exists():
                    return self._open_desktop(base / "applications" / file)
        return None

    @staticmethod
    def _open_desktop(file):
        line = common.read_desktop(file).get("Exec", "")
        try:
            return [w.replace("%%", "%") for w in shlex.split(line) if not re.fullmatch(r"%[a-zA-Z]", w)] or None
        except ValueError:
            return None

    def _launch(self, argv):
        try:
            subprocess.Popen(argv, start_new_session=True, stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL, cwd=HOME,
                             stderr=subprocess.DEVNULL, env={**os.environ, "PATH": full_path()})
        except OSError as err:
            self.toast.emit(_("No se pudo abrir: %1", err), True)

    @Slot(str)
    def launch(self, key):
        if argv := self._launcher(self.catalog.apps[key]):
            self._launch(argv)

    @Slot(str)
    def openUrl(self, url):
        if url.startswith(("https://", "http://")):
            QDesktopServices.openUrl(QUrl(url))

    # ----- instaladas -----
    def _find(self, bid, pkg):
        """Ficha de un paquete instalado, creándola si hace falta."""
        key = self.catalog.match(bid, pkg)
        app = self.catalog.apps.get(key)
        if app and app["origins"].get(bid, {}).get("pkg") == pkg:
            return key
        if app and bid not in app["origins"]:
            app["origins"][bid] = {"pkg": pkg, "version": "", "repo": "", "summary": ""}
            return key
        if bid == "flatpak" and pkg.lower() in self.catalog.apps:
            return pkg.lower()
        plain = f"{bid}:{pkg}"
        if plain not in self.catalog.apps:
            summary = self.sources.items[bid]._names or {}
            self.catalog.apps[plain] = {
                "key": plain, "id": "", "name": pkg, "summary": (summary.get(pkg) or ["", "", ""])[2], "desc": "", "dev": "",
                "home": "", "license": "", "cats": [], "words": "", "shots": [], "icons": [], "app": False,
                "origins": {bid: {"pkg": pkg, "version": "", "repo": "", "summary": ""}}}
        return plain

    @Slot(str, result="QVariantList")
    def installedList(self, text):
        rows, text = [], text.lower()
        pending = {(u["backend"], u["pkg"]) for u in self._updates if u["type"] == "pkg"}
        with self.catalog.lock:
            for bid, packages in list(self._have.items()):
                backend = self.sources.items[bid]
                for pkg, version in packages.items():
                    app = self.catalog.apps[self._find(bid, pkg)]
                    is_app = app["app"] or backend.kind != "system"
                    if (is_app or self.technical) and (text in app["name"].lower() or text in pkg.lower()):
                        rows.append({"facets": {"source": [bid],
                                                "state": ["pending"] if (bid, pkg) in pending else []}, "type": "pkg", "key": app["key"], "backend": bid, "name": app["name"], "pkg": pkg,
                                     "version": version, "summary": app["summary"], "icons": self._icons(app),
                                     "label": backend.name})
        labels = {"appimage": "AppImage", "archive": _("Archivo"), "source": _("Compilado"), "script": _("Script web")}
        for e in self.registry.all():
            if text in e["title"].lower():
                rows.append({"facets": {"source": [e["kind"]]}, "type": "own", "key": e["id"], "backend": e["kind"], "name": e["title"], "pkg": e["name"],
                             "version": "", "summary": _(e["summary"]), "label": labels[e["kind"]],
                             "icons": [QUrl.fromLocalFile(e["icon"]).toString()] if e.get("icon") else []})
        rows.sort(key=lambda r: r["name"].lower())
        return rows

    def _view(self, page, rows):
        shown = filters.apply(rows, self._chosen[page])
        return {"rows": shown, "picks": self._picks(page, rows), "total": len(rows)}

    @Slot(str, result="QVariantMap")
    def installedView(self, text):
        return self._view("installed", self.installedList(text))

    @Slot(str, result="QVariantMap")
    def updatesView(self, text):
        rows, text = [], text.lower()
        for u in self._updates:
            if text in u["name"].lower() or text in u["pkg"].lower():
                kind = "lang" if u["type"] == "lang" else "app" if u["app"] else "system"
                rows.append({**u, "facets": {"source": [u["backend"]], "kind": [kind]}})
        return self._view("updates", rows)

    @Slot(str)
    def openOwn(self, rid):
        entry = self.registry.get(rid) or {}
        if entry.get("desktop") and Path(entry["desktop"]).exists():
            self._launch(self._open_desktop(entry["desktop"]))

    @Slot(str)
    def removeOwn(self, rid):
        entry = self.registry.get(rid)
        if not entry:
            return
        if entry["kind"] != "script":
            def work(log):
                common.uninstall(entry, log)
                self.registry.drop(rid)
            return self._run("Quitar %1", entry["title"], lambda: [Step(_("Quitar %1", entry["title"]), func=work)], action="remove")

        def go():
            self._run("Quitar %1", entry["title"], lambda: script.remove_steps(entry, self.registry), action="remove")
        if entry["uninstall"].get("kind"):
            return go()
        traces = "\n".join(entry.get("traces", [])) or _("No detecté archivos nuevos en las carpetas habituales.")
        self._guard(f"once:{rid}", _("Este programa no trae desinstalador"),
                    _("Ceibo no borrará nada: solo lo quitará de esta lista. Durante la instalación aparecieron estos archivos, "
                      "por si quieres revisarlos:") + "\n\n" + traces, go)

    # ----- actualizaciones -----
    updates = Property("QVariantList", lambda s: s._updates, notify=updatesChanged)
    updatesBusy = Property(bool, lambda s: s._updates_busy, notify=updatesChanged)

    @Slot()
    def checkUpdates(self):
        """Botón «Buscar»: además refresca las listas donde el gestor lo exige."""
        steps = [s for b in self.sources.active() if b.id.split("@")[0] in ("apt", "zypper", "xbps", "eopkg", "emerge", "apk")
                 for s in b.refresh()]
        if steps:
            self._enqueue(_("Buscar actualizaciones"), steps, "", [], "refresh", self._check_updates)
        else:
            self.later(self._check_updates)

    def _check_updates(self):
        self.ui(lambda: (setattr(self, "_updates_busy", True), self.updatesChanged.emit()))
        rows = []

        def collect(backend):
            return [("pkg", backend.id, backend.name, *u) for u in backend.updates()]

        def collect_lang(lang):
            return [("lang", lang.id, lang.language, *u) for u in lang.updates()]
        with ThreadPoolExecutor(6) as pool:
            tasks = [pool.submit(collect, b) for b in self.sources.active() if b.available()]
            tasks += [pool.submit(collect_lang, lang) for lang in LANGS]
            for task in as_completed(tasks):
                if task.exception():
                    print(f"[ceibo] actualizaciones: {task.exception()}")
                else:
                    rows += task.result()
        found = []
        with self.catalog.lock:
            for kind, origin, label, name, old, new in rows:
                app = self.catalog.apps[self._find(origin, name)] if kind == "pkg" else None
                found.append({"key": app["key"] if app else "", "type": kind, "backend": origin, "pkg": name, "old": old, "new": new, "label": label,
                              "name": app["name"] if app else name, "icons": self._icons(app) if app else [],
                              "app": bool(app and app["app"]) or kind == "lang" or origin in ("flatpak", "snap", "aur")})
        found.sort(key=lambda r: (not r["app"], r["name"].lower()))
        self.ui(lambda: (setattr(self, "_updates", found), setattr(self, "_updates_busy", False), self.updatesChanged.emit(),
                         self.appChanged.emit()))

    @Slot(str, str, str)
    def updateOne(self, kind, bid, pkg):
        if kind == "lang":
            lang = next(x for x in LANGS if x.id == bid)
            return self._run("Actualizar %1", pkg, lambda: lang.update(pkg), action="update", after=self._check_updates)
        backend = self.sources.items[bid]
        with self.catalog.lock:
            app = self.catalog.apps[self._find(bid, pkg)]

        def go():
            self._run("Actualizar %1", app["name"], lambda: backend.update(pkg), app["key"], self._icons(app), "update",
                      self._check_updates)
        text = _("Arch espera que se actualice todo junto. Actualizar un solo paquete suele funcionar, pero puede dejar otros "
                "programas sin abrir hasta que actualices el resto. Lo recomendado es «Actualizar todo».") if bid.startswith("pacman") else ""
        self._guard("partial", _("Actualizar solo este paquete"), text, go)

    @Slot()
    def updateAll(self):
        names = {(u["type"], u["backend"]) for u in self._updates}

        def build(backend):
            return lambda: backend.update_all()
        for backend in self.sources.active():
            if ("pkg", backend.id) in names:
                self._run("Actualizar %1", self.sources.label(backend.id), build(backend), action="update", after=self._check_updates)
        for lang in LANGS:
            packages = [u["pkg"] for u in self._updates if (u["type"], u["backend"]) == ("lang", lang.id)]
            if packages:
                self._run("Actualizar %1", lang.language, lambda x=lang, p=packages: [s for n in p for s in x.update(n)],
                          action="update", after=self._check_updates)

    # ----- orígenes -----
    @Slot(result="QVariantList")
    def sourceList(self):
        rows = []
        for backend in self.sources.items.values():
            group = self.sources.group(backend)
            usable = self.sources.usable(backend)
            if group == "community" and not usable:
                note = _("Solo para %1 y derivadas", "Arch" if backend.id == "aur" else "Fedora")
            elif not backend.available():
                note = _("Se instalará cuando lo uses") if usable else _("No está en este sistema")
            else:
                note = _("Instalado") if not hasattr(backend, "repo_toggle") else ""
            rows.append({"id": backend.id, "name": self.sources.label(backend.id), "group": group,
                         "about": _("Gestor: %1", backend.name) if group == "system" else tr(backend.about),
                         "enabled": self.sources.enabled(backend), "usable": usable, "note": note,
                         "locked": group == "community" and not usable})
        return rows

    @Slot(str, bool)
    def toggleSource(self, bid, on):
        backend = self.sources.items[bid]
        if hasattr(backend, "repo_toggle"):
            def go():
                self._run("Activar %1" if on else "Quitar %1", backend.name, backend.enable if on else backend.disable,
                          action="source", after=lambda: self.sources.native.names(True))
        else:
            def go():
                if on and not self.sources.usable(backend):
                    self.toast.emit(_("%1 no está instalado en este sistema, así que no se puede activar.", backend.name), True)
                    return self.sourcesChanged.emit()
                self.sources.set(bid, on)
                self.sourcesChanged.emit()
                self.later(self._reload_sources, backend, on)
        if on:
            self._guard(bid, _("Antes de activar %1", backend.name), self.sources.warning(backend), go)
        else:
            go()

    def _reload_sources(self, backend, on):
        if on and backend.kind == "system":
            self._load_catalog()
        self._refresh_installed()
        self._check_updates()

    # ----- lenguajes -----
    languages = Property("QVariantList", lambda s: [{"id": x.id, "name": x.language, "about": tr(x.about)} for x in LANGS],
                         notify=languageChanged)
    lang = Property("QVariantMap", lambda s: s._lang, notify=langChanged)

    def _set_lang(self, **changes):
        self._lang = {**self._lang, **changes}
        self.langChanged.emit()

    @Slot(str)
    def openLang(self, lid):
        lang = next(x for x in LANGS if x.id == lid)
        self._lang_token += 1
        self._lang = {"id": lid, "name": lang.language, "about": tr(lang.about), "tool": lang.tool, "ready": lang.available(),
                      "results": [], "installed": [], "busy": False, "searched": False}
        self.langChanged.emit()
        self.later(self._lang_installed, lang)

    def _lang_installed(self, lang):
        have = lang.installed() if lang.available() else {}
        rows = [{"name": n, "version": v} for n, v in sorted(have.items())]

        def show():
            if self._lang["id"] == lang.id:
                self._set_lang(installed=rows, ready=lang.available(),
                               results=[{**r, "installed": r["name"] in have} for r in self._lang["results"]])
        self.ui(show)

    @Slot(str)
    def searchLang(self, text):
        lang = next(x for x in LANGS if x.id == self._lang["id"])
        self._lang_token += 1
        token = self._lang_token
        if not text.strip():
            return self._set_lang(results=[], busy=False, searched=False)
        self._set_lang(busy=True)

        def work():
            time.sleep(0.3)
            if token != self._lang_token:
                return
            try:
                found, error = lang.search(text), ""
            except (OSError, ValueError, KeyError) as err:
                found, error = [], _("No pude buscar en este momento (%1).", err)
            have = {r["name"] for r in self._lang["installed"]}
            rows = [{"name": p.name, "title": p.extra.get("title") or p.name, "version": p.version, "summary": p.summary,
                     "installed": p.name in have} for p in found]

            def show():
                if token == self._lang_token:
                    self._set_lang(results=rows, busy=False, searched=True)
                    if error:
                        self.toast.emit(error, True)
            self.ui(show)
        self.later(work)

    @Slot(str, str)
    def langAction(self, action, name):
        lang = next(x for x in LANGS if x.id == self._lang["id"])
        if action == "remove":
            return self._run("Quitar %1", name, lambda: lang.remove(name), action="remove", after=lambda: self._lang_installed(lang))

        def go():
            self._run("Instalar %1", name, lambda: [*lang.prepare(self.sources.deps), *lang.install(name)],
                      after=lambda: self._lang_installed(lang))
        self._guard("lang", _("Programas de lenguajes"), _(LANG_WARNING), go)

    # ----- archivos -----
    file = Property("QVariantMap", lambda s: s._file, notify=fileChanged)

    @Slot(str, bool)
    def openFile(self, url, only_appimage):
        path = QUrl(url).toLocalFile() if url.startswith("file:") else url
        archive.discard(self._file)
        self._file = {"busy": True, "path": path}
        self.fileChanged.emit()

        def work():
            try:
                if only_appimage or path.lower().endswith(".appimage"):
                    info = appimage.inspect(path)
                else:
                    info = archive.inspect(path, self.sources.native.id if self.sources.native else "")
                info["busy"] = False
            except (ValueError, OSError, subprocess.CalledProcessError, EOFError) as err:
                info = {"busy": False, "error": str(err)}
            self.ui(lambda: (setattr(self, "_file", info), self.fileChanged.emit()))
        self.later(work)

    @Slot()
    def closeFile(self):
        archive.discard(self._file)
        self._file = {"busy": False}
        self.fileChanged.emit()

    @Slot(str, str)
    def installFile(self, main, options):
        info, reg, deps = self._file, self.registry, self.sources.deps

        def done(entry):
            if entry.get("desktop"):
                self.ui(lambda: self.askShortcut.emit(entry["id"], entry["title"]))

        def build():
            if info["kind"] == "appimage":
                return appimage.steps(info, reg, deps, done)
            if info["kind"] != "tar":
                return archive.package_steps(info, self.sources.native, deps)
            if info["build"]:
                return archive.source_steps(info, options, reg, deps, done)
            return archive.program_steps(info, main, reg, done)
        self._run("Instalar %1", info["name"], build)
        self._file = {"busy": False}
        self.fileChanged.emit()

    @Slot(str)
    def createShortcut(self, rid):
        entry = self.registry.get(rid)
        if entry and entry.get("desktop"):
            try:
                copy = common.add_shortcut(entry["desktop"])
            except OSError as err:
                return self.toast.emit(_("No se pudo crear el acceso directo: %1", err), True)
            self.registry.update(rid, files=[*entry["files"], str(copy)])
            self.toast.emit(_("Acceso directo creado en el escritorio"), False)

    # ----- scripts -----
    script = Property("QVariantMap", lambda s: s._script, notify=scriptChanged)

    @Slot(str)
    def inspectScript(self, text):
        self._script = {"busy": True}
        self.scriptChanged.emit()

        def work():
            try:
                info = {**script.inspect(text), "busy": False}
            except (ValueError, OSError) as err:
                info = {"busy": False, "error": str(err)}
            self.ui(lambda: (setattr(self, "_script", info), self.scriptChanged.emit()))
        self.later(work)

    @Slot()
    def closeScript(self):
        self._script = {"busy": False}
        self.scriptChanged.emit()

    @Slot()
    def runScript(self):
        info = self._script

        def go():
            self._run("Instalar %1", info["name"], lambda: script.steps(info, self.registry, self.sources.deps, lambda e: None))
            self.closeScript()
        text = "" if info["uninstall"] else _(
            "No encontré un desinstalador para este programa. Si más adelante quieres quitarlo, será difícil: habrá que borrar "
            "sus archivos a mano. ¿Quieres instalarlo igualmente?")
        self._guard("once:script", _("Será difícil de desinstalar"), text, go)

    @Slot(str)
    def copy(self, text):
        QGuiApplication.clipboard().setText(text)
        self.toast.emit(_("Copiado"), False)

    def shutdown(self):
        archive.discard(self._file)
        for job in self.queue.items:
            job.cancel()
        self.pool.shutdown(wait=False, cancel_futures=True)

