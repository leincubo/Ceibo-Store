# Lo ejecuta test_update.py dentro de la versión instalada, en un HOME falso.
import os, time
os.environ["CEIBO_LANG"] = "es"
from PySide6.QtQuick import QQuickWindow
from PySide6.QtCore import QPoint, QPointF, Qt
from PySide6.QtTest import QTest
from ceibo.__main__ import create
app, engine, c = create(); w = engine.rootObjects()[0]; up = c._updater
def wait(cond=lambda: False, limit=2.0):
    end = time.time() + limit
    while time.time() < end and not cond(): app.processEvents(); time.sleep(0.01)
    return cond()
def texts(item=None):
    for i in (item or w.contentItem()).childItems():
        if i.isVisible():
            if isinstance(t := i.property("text"), str) and t: yield t, i
            yield from texts(i)
def shows(text): return any(t == text for t, _ in texts())
def click(text):
    item = [i for t, i in texts() if t == text][-1]; p = item.mapToScene(QPointF(item.width() / 2, item.height() / 2))
    QTest.mouseClick(w, Qt.LeftButton, Qt.NoModifier, QPoint(int(p.x()), int(p.y()))); wait(limit=0.3)
def check(name, ok): print("ok   " if ok else "FALLA", name, "" if ok else [t for t, _ in texts()][18:40])
def shot(name): wait(limit=0.4); w.grabWindow().save(f"@SHOTS@/update-{name}.png")
opened, quits = [], []
u.restart = lambda: opened.append(1)
import ceibo.updater as m
m.QGuiApplication = type("Q", (), {"quit": staticmethod(lambda: quits.append(1))})
c.setSetting("dark", False)
wait(limit=0.5); click("Ajustes"); shot("antes"); check("muestra la versión", shows("Versión @OLD@") and shows("Licencia GPL 3.0"))
up.auto(); check("avisa al abrir", wait(lambda: up._state == "available", 10)); wait(limit=0.4)
check("versión disponible", shows("Versión @NEW@ disponible") and shows("Tienes la @OLD@. Descarga de 6 MB.")); shot("disponible")
states = []; up.changed.connect(lambda: states.append((up._state, round(up._progress, 2))))
click("Actualizar"); check("actualiza", wait(lambda: up._state == "ready", 40)); wait(limit=0.4)
check("progreso", any(0 < p < 1 for s, p in states if s == "working") and ("working", -1.0) in states)
check("lista para reiniciar", shows("Versión @NEW@ lista") and not up._error); shot("lista")
from ceibo.core.jobs import Job
from ceibo.core.steps import sh
c.queue.add(Job("larga", [sh("x", "sleep 1")])); click("Reiniciar"); check("no reinicia durante una instalación", not opened)
wait(lambda: not c.queue.activeCount, 6); click("Reiniciar"); check("reinicia", opened == [1] and quits == [1])
# otra búsqueda con la nueva ya activa, y vuelta atrás desde la pantalla
check("no ofrece «volver» a una más nueva", up._older() == ""); m.__version__ = "@NEW@"
up._state = "latest"; u.link("previous", "versions/@OLD@"); up.changed.emit(); wait(limit=0.3)
check("ofrece volver", shows("Volver a la versión @OLD@")); shot("volver"); click("Volver a la versión @OLD@")
check("vuelve", wait(lambda: up._state == "ready", 20) and u.target_of("current") == "@OLD@" and u.target_of("previous") == "@NEW@")
c.setLanguage("ar"); m.__version__ = "@OLD@"; up._state = "available"; up.changed.emit(); check("tras volver, solo ofrece actualizar", up._older() == ""); shot("arabe"); c.setSetting("style", "win"); w.resize(860, 560); c.setLanguage("de"); shot("chica")
print("ok    fin", flush=True); os._exit(0)
