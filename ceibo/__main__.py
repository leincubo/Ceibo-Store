import os
import signal
import sys
from pathlib import Path

QML = Path(__file__).resolve().parent.parent / "qml"


def create():
    """Crea la ventana. Devuelve (app, motor, controlador)."""
    os.environ.setdefault("QT_QUICK_CONTROLS_STYLE", "Basic")
    from PySide6.QtCore import QUrl
    from PySide6.QtGui import QFontDatabase, QIcon
    from PySide6.QtQml import QQmlApplicationEngine
    from PySide6.QtWidgets import QApplication
    from .controller import Controller
    from .core import fonts
    from .core.i18n import _

    app = QApplication(sys.argv[:1])
    app.setApplicationName("ceibo-store")
    app.setApplicationDisplayName("Ceibo Store")
    app.setDesktopFileName("ceibo-store")
    app.setWindowIcon(QIcon(str(QML.parent / "data/ceibo-store.png")))
    signal.signal(signal.SIGINT, signal.SIG_DFL)
    fonts.load()
    have = set(QFontDatabase.families())

    def font(*names):
        return next((n for n in names if n in have), app.font().family())
    engine = QQmlApplicationEngine()
    ceibo = Controller()
    context = engine.rootContext()
    context.setContextProperty("ceibo", ceibo)
    context.setContextProperty("fontMac", font("SF Pro Display", "Inter", "Inter Variable", "Adwaita Sans", "Noto Sans"))
    context.setContextProperty("fontWin", font("Segoe UI Variable", "Segoe UI", "Selawik", "Open Sans", "Noto Sans"))
    context.setContextProperty("fontMono", QFontDatabase.systemFont(QFontDatabase.FixedFont).family())
    engine.load(QUrl.fromLocalFile(str(QML / "Main.qml")))
    if not engine.rootObjects():
        sys.exit(_("No se pudo cargar la interfaz (¿faltan módulos QML de Qt?)."))
    return app, engine, ceibo


def main():
    if "--version" in sys.argv:
        from . import __version__
        return print(__version__)
    if os.geteuid() == 0 and "--check" not in sys.argv:
        from .core import i18n
        i18n.use(i18n.detect()[0] or i18n.from_session() or "en")
        sys.exit(i18n._("No abras Ceibo Store como administrador: pedirá permiso solo cuando haga falta."))
    app, engine, ceibo = create()
    if "--check" in sys.argv:
        return print("ok")
    ceibo.start()
    code = app.exec()
    ceibo.shutdown()
    del engine
    os._exit(code)          # no espera a consultas de red pendientes


if __name__ == "__main__":
    main()
