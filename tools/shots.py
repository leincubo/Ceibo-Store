"""Capturas de la interfaz en un HOME falso: tools/shots.py ESTILO MODO guion…  (no instala nada)"""
import os, sys, time
from pathlib import Path
ROOT = Path(__file__).resolve().parent.parent
style, mode, *plan = sys.argv[1:]
home = ROOT / ".sandbox" / f"home-{style}-{mode}"
home.mkdir(parents=True, exist_ok=True)
os.environ.update(HOME=str(home), QT_QPA_PLATFORM="offscreen")
for v in ("XDG_CONFIG_HOME", "XDG_DATA_HOME", "XDG_CACHE_HOME"):
    os.environ.pop(v, None)
sys.path.insert(0, str(ROOT))
from PySide6.QtQuick import QQuickWindow
from ceibo.__main__ import create
from PySide6.QtCore import QMetaObject, Q_ARG
app, engine, ceibo = create()
win = engine.rootObjects()[0]
ceibo.setSetting("style", style); ceibo.setTheme(mode)
out = ROOT / ".sandbox/shots"; out.mkdir(exist_ok=True)

def wait(cond=lambda: False, limit=2.0):
    end = time.time() + limit
    while time.time() < end and not cond():
        app.processEvents(); time.sleep(0.01)

def shot(name):
    wait(limit=0.4); win.grabWindow().save(str(out / f"{style}-{mode}-{name}.png"))

t = time.time(); ceibo.start(); wait(lambda: ceibo._ready, 40); print(f"catálogo listo en {time.time()-t:.1f}s: {len(ceibo.catalog.apps)} apps")
wait(lambda: bool(ceibo._home), 15); wait(limit=2.5)
def js(code):
    from PySide6.QtQml import QQmlExpression, qmlContext
    e = QQmlExpression(qmlContext(win), win, code); e.evaluate()
    if e.hasError(): print("JS:", e.error().toString())
for item in plan:
    name, _, code = item.partition("=")
    if code: js(code)
    wait(limit=0.5); wait(lambda: not (ceibo._searching or ceibo._app_busy or ceibo._lang["busy"] or ceibo._script.get("busy")), 14); wait(limit=1.5)
    shot(name)
print("recorrido:", [(r["name"], r["sources"]) for r in ceibo.property("results")[:4]])
os._exit(0)
