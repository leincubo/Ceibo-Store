"""Estado del actualizador para la pantalla de Ajustes."""
import threading

from PySide6.QtCore import Property, QObject, QTimer, QUrl, Signal, Slot
from PySide6.QtGui import QDesktopServices, QGuiApplication

from . import __version__
from .core import update
from .core.i18n import _


class Updater(QObject):
    changed = Signal()

    def __init__(self, ceibo):
        super().__init__(ceibo)
        self.ceibo = ceibo
        self._kind = update.kind()
        self._state, self._found, self._progress, self._error, self._ready = "idle", None, -1.0, "", ""
        self._cancel = threading.Event()
        self._pending()
        self.timer = QTimer(self, interval=6 * 3600 * 1000, timeout=self.auto)      # por si queda abierta varios días
        self.timer.start()

    def _pending(self):
        """Otra ventana, o un intento anterior, pudo dejar otra versión lista."""
        if self._kind == "own" and (active := update.target_of("current")) and active != __version__:
            self._state, self._ready = "ready", active

    kind = Property(str, lambda s: s._kind, constant=True)
    # idle · checking · latest · available · working · ready (falta reiniciar)
    state = Property(str, lambda s: s._state, notify=changed)
    version = Property(str, lambda s: s._ready if s._state == "ready" else s._found["version"] if s._found else "", notify=changed)
    size = Property(int, lambda s: max(1, round(s._found["size"] / 1e6)) if s._found else 0, notify=changed)
    progress = Property(float, lambda s: s._progress, notify=changed)
    error = Property(str, lambda s: s._error, notify=changed)
    def _older(self):
        """Versión a la que se puede volver. Si la otra es más nueva, ya aparece como actualización."""
        other = update.target_of("previous") if self._kind == "own" and self._state != "ready" else ""
        return other if other and update.number(other) < update.number(__version__) else ""

    previous = Property(str, _older, notify=changed)
    waiting = Property(bool, lambda s: s._state in ("available", "ready"), notify=changed)

    def _set(self, **values):
        def apply():
            for name, value in values.items():
                setattr(self, "_" + name, value)
            self.changed.emit()
        self.ceibo.ui(apply)

    def auto(self):
        if self._kind != "system" and self.ceibo.settings["autoupdate"]:
            self._look(False)

    @Slot()
    def check(self):
        self._look(True)

    def _look(self, force):
        if self._state in ("checking", "working", "ready"):
            return
        self._state, self._error = "checking", ""
        self.changed.emit()

        def run():
            try:
                found = update.find(force)
                self._set(found=found, state="available" if found else "latest")
            except Exception as err:  # noqa: BLE001 - sin conexión, límite de GitHub o respuesta rara
                print(f"[ceibo] actualización: {type(err).__name__}: {err}")
                self._set(state="available" if self._found else "idle",
                          error=_("No se pudo buscar. Revisa tu conexión a Internet.") if force else "")
        self.ceibo.later(run)

    @Slot()
    def install(self):
        if self._state != "available" or self._kind != "own":
            return
        self._cancel.clear()
        self._state, self._progress, self._error, found, last = "working", 0.0, "", self._found, [0]
        self.changed.emit()

        def progress(value):
            if value < 0 or value - last[0] >= 0.01:
                last[0] = value
                self._set(progress=float(value))

        def run():
            try:
                update.install(found, progress, self._cancel.is_set)
                self._set(state="ready", ready=found["version"])
            except update.Canceled:
                self._set(state="available")
            except Exception as err:  # noqa: BLE001 - se muestra en la interfaz
                self._set(state="available", error=str(err) or type(err).__name__)
        self.ceibo.later(run)

    @Slot()
    def cancel(self):
        self._cancel.set()

    @Slot()
    def back(self):
        if self._state in ("working", "checking", "ready") or not (version := update.target_of("previous")):
            return
        self._state, self._progress, self._error, before = "working", -1.0, "", self._state
        self.changed.emit()

        def run():
            try:
                update.back()
                self._set(state="ready", ready=version)
            except Exception as err:  # noqa: BLE001 - se muestra en la interfaz
                self._set(state=before, error=str(err))
        self.ceibo.later(run)

    @Slot()
    def restart(self):
        if self.ceibo.queue.activeCount:
            return self.ceibo.toast.emit(_("Hay instalaciones en curso. Reinicia cuando terminen."), True)
        update.restart()
        QGuiApplication.quit()

    @Slot()
    def openPage(self):
        QDesktopServices.openUrl(QUrl(self._found["page"] if self._found else update.PAGE))
