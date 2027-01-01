"""Recorrido con la ventana real en un HOME falso. Uso: tests/e2e.py flatpak|local|origins|stress|ui|language|filters|categories|looks|system|sizes|huge"""
import os, shutil, sys, time, threading
from pathlib import Path
import util
MODE = sys.argv[1]
os.environ.pop("CEIBO_LANG", None); os.environ.pop("LANGUAGE", None)
os.environ.update(LANG="es_AR.UTF-8", XDG_CURRENT_DESKTOP="Hyprland", CEIBO_ETC=str(util.FAKE / "etc")); (util.FAKE / "etc").mkdir()
if MODE != "language": os.environ["CEIBO_LANG"] = "es"
saved = util.ROOT / ".sandbox/flathub.xml.gz"        # evita descargar el catálogo en cada recorrido
if saved.exists(): (util.FAKE / ".cache/ceibo-store").mkdir(parents=True); shutil.copyfile(saved, util.FAKE / ".cache/ceibo-store/flathub.xml.gz")
from PySide6.QtQuick import QQuickWindow
from ceibo.__main__ import create
from ceibo.core.system import HOME
from ceibo.core import ceibos
ceibos.FILE, ceibos.OWNER = util.FAKE / "etc/system.conf", os.getuid()       # nunca el del equipo
assert str(HOME).startswith(str(util.ROOT)), "¡HOME real!"
app, engine, ceibo = create()
win = engine.rootObjects()[0]
shots = util.ROOT / ".sandbox/shots"; shots.mkdir(exist_ok=True)
toasts = []; ceibo.toast.connect(lambda t, bad: (toasts.append((t, bad))))
def wait(cond=lambda: False, limit=2.0):
    end = time.time() + limit
    while time.time() < end and not cond():
        app.processEvents(); time.sleep(0.01)
    return cond()
def js(code):
    from PySide6.QtQml import QQmlExpression, qmlContext
    e = QQmlExpression(qmlContext(win), win, code); r = e.evaluate()
    if e.hasError(): raise SystemExit("JS: " + e.error().toString())
    return r[0] if isinstance(r, tuple) else r      # PySide devuelve (valor, es_indefinido)
def texts(item=None, out=None):
    """Todos los textos visibles de la ventana: [(texto, elemento)]."""
    out = [] if out is None else out
    for child in (item or win.contentItem()).childItems():
        if child.isVisible():
            text = child.property("text")
            if isinstance(text, str) and text: out.append((text, child))
            texts(child, out)
    return out
def shows(text): return any(text == t for t, _ in texts())
def click(text, last=False, dx=None):
    """Clic real de ratón sobre el texto indicado."""
    from PySide6.QtCore import QPoint, QPointF, Qt
    from PySide6.QtTest import QTest
    found = [i for t, i in texts() if t == text]
    if not found: raise SystemExit(f"FALLA no se ve «{text}»: {[t for t, _ in texts()][:60]}")
    item = found[-1 if last else 0]
    p = item.mapToScene(QPointF(item.width() / 2 if dx is None else dx, item.height() / 2))
    QTest.mouseClick(win, Qt.LeftButton, Qt.NoModifier, QPoint(int(p.x()), int(p.y()))); wait(limit=0.4)
def shot(name): wait(limit=0.5); win.grabWindow().save(str(shots / f"e2e-{name}.png"))
def check(name, ok, extra=""):
    print("ok   " if ok else "FALLA", name, extra, flush=True)
    if not ok: check.bad = True
check.bad = False
def idle(limit): return wait(lambda: ceibo.queue.items and not any(j.active for j in ceibo.queue.items), limit)
ceibo.setSetting("dark", False); ceibo.start(); check("catálogo", wait(lambda: ceibo._ready, 40))
import faulthandler; faulthandler.dump_traceback_later(int(os.environ.get("DUMP", "95")), exit=True)
mode = sys.argv[1]
if mode == "flatpak":
    key = "org.gnome.characters"
    js(f'win.showApp("{key}")'); wait(lambda: not ceibo._app_busy, 15)
    ceibo.install(key, "flatpak")
    wait(lambda: ceibo.queue.items and ceibo.queue.items[0].progress > 0.05, 40); shot("flatpak-progreso")
    check("instalar", idle(100) and ceibo.queue.items[0].state == "done", ceibo.queue.items[0].tail)
    check("detectada", wait(lambda: "org.gnome.Characters" in ceibo._have.get("flatpak", {}), 10) and ceibo._detail()["installed"])
    check("dentro del HOME falso", (HOME / ".local/share/flatpak/app/org.gnome.Characters").is_dir())
    wait(limit=1); shot("flatpak-listo")
    ceibo.remove(key, "flatpak"); wait(limit=0.5)
    check("quitar", idle(60) and ceibo.queue.items[0].state == "done" and not (HOME / ".local/share/flatpak/app/org.gnome.Characters").exists())
elif mode == "local":
    import test_installers as T
    t = T.AppImages("test_full_cycle"); t.setUp(); file = t.make()
    js('win.go("appimage")'); ceibo.openFile(file.as_uri(), True); wait(lambda: ceibo._file.get("kind"), 10); shot("appimage")
    asked = []; ceibo.askShortcut.connect(lambda r, n: asked.append(r))
    ceibo.installFile("", ""); check("appimage", idle(20) and wait(lambda: asked, 5)); shot("acceso-directo")
    ceibo.createShortcut(asked[0]); check("acceso directo", any((HOME / "Desktop").glob("*.desktop")))
    row = next(r for r in ceibo.installedList("mi ") if r["type"] == "own"); check("en Instaladas", row["label"] == "AppImage")
    ceibo.removeOwn(row["key"]); wait(limit=0.4); idle(20); wait(limit=0.5)
    check("quitar borra todo", not any((HOME / "Desktop").iterdir()) and not any((HOME / "Applications").iterdir()))
    T.Scripts.setUpClass(); js('win.go("script")'); js('Theme' if False else '0')
    ceibo.inspectScript(T.Scripts.url + "/solo"); wait(lambda: ceibo._script.get("command"), 15)
    consents = []; ceibo.askConsent.connect(lambda k, t, x: consents.append((k, t)))
    ceibo.runScript(); wait(limit=0.5); check("avisa sin desinstalador", consents and consents[0][0] == "once:script"); shot("sin-desinstalador")
    n = len(ceibo.queue.items); js('consent.close()'); wait(limit=0.5); check("cancelar no ejecuta", len(ceibo.queue.items) == n)
    ceibo.inspectScript(T.Scripts.url + "/app"); wait(lambda: ceibo._script.get("command"), 15)
    check("no avisa si lo tiene", ceibo._script["uninstall"]["kind"] == "script"); ceibo.runScript()
    wait(lambda: ceibo.queue.items[0].wantsInput, 15); wait(limit=0.4)
    check("abre la terminal sola", js("term.visible")); shot("terminal")
    from PySide6.QtTest import QTest
    from PySide6.QtCore import Qt
    for c in "Ana": QTest.keyClick(win, c)
    QTest.keyClick(win, Qt.Key_Return); check("teclado llega al programa", idle(15) and "n=Ana" in ceibo.queue.items[0].plainText())
elif mode == "origins":
    seen = []; ceibo.askConsent.connect(lambda k, t, x: seen.append(k))
    for s in ("aur", "snap"):
        ceibo.toggleSource(s, True); wait(limit=0.3)
        check(f"{s} pide confirmación", s in seen and not ceibo.sources.enabled(ceibo.sources.items[s]))
        js("consent.answered = true; consent.close()"); wait(limit=0.5); check(f"{s} activado", ceibo.sources.enabled(ceibo.sources.items[s]))
    ceibo.toggleSource("aur", False); ceibo.toggleSource("aur", True); wait(limit=0.3); check("no repite el aviso", seen.count("aur") == 1)
    ceibo.toggleSource("apt", True); wait(limit=0.3); js("consent.answered = true; consent.close()"); wait(limit=0.4)
    check("apt en Arch da error claro", toasts and toasts[-1][1] and "no está instalado" in toasts[-1][0], str(toasts[-1:]))
    js('win.find("firefox")'); wait(limit=0.5); wait(lambda: not ceibo._searching, 20)
    first = ceibo.property("results")[0]; check("un solo Firefox con 4 orígenes", first["name"] == "Firefox" and len(first["sources"]) >= 3, str(first["sources"]))
    for q in ("visual studio code", "spotify", "discord"):
        ceibo.search(q); wait(limit=0.5); wait(lambda: not ceibo._searching, 20); r = ceibo.property("results")[0]
        check(q, bool(r["icons"]), f'{r["name"]} {r["sources"]}')
    ceibo.openApp("com.visualstudio.code"); js("win.choose()"); wait(lambda: not ceibo._app_busy, 20); shot("origenes")
    print([(o["label"], o["pkg"], o["version"], o["votes"]) for o in ceibo._detail()["origins"]])
    text = ceibo.recipe("visual-studio-code-bin"); check("PKGBUILD", "pkgname" in text)
elif mode == "stress":
    # Navegación rápida con búsquedas solapadas: busca cierres inesperados entre hilos.
    for s in ("aur", "snap"): ceibo.settings.consent(s); ceibo.toggleSource(s, True)
    end, n = time.time() + 40, 0
    while time.time() < end:
        js('win.go("home")'); wait(limit=0.25)
        js(f'win.find("{["firefox", "steam", "code", "music", "gimp"][n % 5]}")'); wait(limit=0.3)
        js('win.go("installed")'); wait(limit=0.25); js('win.showApp("org.mozilla.firefox")'); wait(limit=0.1)
        if n % 4 == 0: ceibo.setSetting("style", "win" if n % 8 else "mac")
        if n % 6 == 0: ceibo.later(ceibo._refresh_installed)
        n += 1
    check("aguanta", True, f"{n} vueltas")
elif mode == "ui":
    from PySide6.QtTest import QTest
    from PySide6.QtCore import Qt
    from ceibo.core.steps import Step
    wait(lambda: ceibo._home, 15); wait(lambda: not ceibo._updates_busy, 30)
    # --- actualizaciones: abrir la ficha y actualizar desde ella
    ran = []; flat = ceibo.sources.items["flatpak"]
    flat.installed = lambda: {"org.gnome.Characters": "49.0"}
    flat.updates = lambda: [] if ran else [("org.gnome.Characters", "49.0", "50.0")]
    flat.update = lambda pkg: [Step("prueba", func=lambda log: ran.append(pkg))]
    ceibo.sources.native.updates = lambda: [("bash", "5.2", "5.3")]
    ceibo._refresh_installed(); ceibo._check_updates(); wait(limit=1)
    js('win.go("updates")'); wait(limit=0.6)
    name = ceibo.catalog.apps["org.gnome.characters"]["name"]; shot("updates")
    click(name); check("clic en una actualización abre su ficha", js("win.page") == "app" and ceibo._app["key"] == "org.gnome.characters")
    wait(lambda: not ceibo._app_busy, 15); shot("ficha-actualizar")
    check("la ficha avisa", shows("Hay una actualización: 50.0") and shows("Actualizar"))
    js("win.back()"); wait(limit=0.5); n = len(ceibo.queue.items)
    click("Actualizar", last=True); check("el botón Actualizar no abre la ficha", js("win.page") == "updates")
    check("y sí actualiza", wait(lambda: ran, 5) == ["org.gnome.Characters"], str(ran)); idle(10); wait(limit=1); ran.clear()
    ceibo._check_updates(); wait(limit=0.8); js('win.showApp("org.gnome.characters")'); wait(lambda: not ceibo._app_busy, 15); wait(limit=0.4)
    click("Actualizar", last=True); check("actualizar desde la ficha", wait(lambda: ran, 5) == ["org.gnome.Characters"]); idle(10); wait(limit=1.2)
    check("después ya no lo ofrece", not shows("Hay una actualización: 50.0") and not ceibo._detail()["origins"][0]["pending"])
    # --- buscador
    js("win.go('home')"); wait(limit=0.4); click("Buscar apps")
    for c in "gimp": QTest.keyClick(win, c)
    wait(limit=0.6); wait(lambda: not ceibo._searching, 20); check("buscar", js("win.page") == "search")
    click("Instaladas"); check("cambiar de menú", js("win.page") == "installed")
    click("gimp"); check("clic en la barra devuelve los resultados", js("win.page") == "search" and len(ceibo.property("results")) > 0)
    click("Ajustes"); QTest.keyClick(win, Qt.Key_Return); wait(limit=0.4); check("Intro también", js("win.page") == "search" and shows("Resultados para «gimp»"))
    # --- atrás y adelante: teclado (también escribiendo en la barra) y botones laterales del mouse
    from PySide6.QtCore import QPoint
    def side(button): QTest.mouseClick(win, button, Qt.NoModifier, QPoint(700, 400)); wait(limit=0.4)
    def alt(key): QTest.keyClick(win, key, Qt.AltModifier); wait(limit=0.4)
    js("trail = []"); js("ahead = []"); js("win.go('home')"); js("win.find('gimp')"); wait(limit=0.5); wait(lambda: not ceibo._searching, 20)
    js('win.showApp("org.gimp.gimp")'); js("win.go('settings')"); wait(limit=0.4)
    for how, prev, next_ in (("Alt+flechas", lambda: alt(Qt.Key_Left), lambda: alt(Qt.Key_Right)), ("botones laterales", lambda: side(Qt.BackButton), lambda: side(Qt.ForwardButton))):
        seen = []
        for step in (prev, prev, prev, next_, next_, next_, next_): step(); seen.append(js("win.page"))
        check(f"{how} van atrás y adelante", seen == ["app", "search", "home", "search", "app", "settings", "settings"], str(seen))
    side(Qt.BackButton); check("al volver, la ficha es la correcta", ceibo._app["key"] == "org.gimp.gimp" and ceibo.query == "gimp")
    js("win.go('updates')"); side(Qt.ForwardButton); check("abrir otra página descarta el «adelante»", js("win.page") == "updates")
    click("gimp"); wait(limit=0.3); alt(Qt.Key_Left); a = js("win.page"); alt(Qt.Key_Right); check("también con el cursor en la barra", [a, js("win.page")] == ["updates", "search"], a)
    n = js("win.page"); QTest.mouseClick(win, Qt.LeftButton, Qt.NoModifier, QPoint(5, 795)); click("Ajustes"); check("el clic normal sigue llegando", js("win.page") == "settings")
    check("nombres de los estilos", shows("Clásico") and shows("Compacto")); shot("estilos")
    # --- nombres repetidos
    js('win.find("gpu screen recorder")'); wait(limit=0.6); wait(lambda: not ceibo._searching, 20)
    twins = [c for c in ceibo.property("results") if c["name"] == "GPU Screen Recorder"]; print(len(twins), [c.get("note") for c in twins])
    check("los que se llaman igual muestran su paquete", len(twins) < 2 or len({c["note"] for c in twins}) == len(twins)); shot("repetidos")
    # --- avisos
    js('win.go("sources")'); ceibo.toggleSource("aur", True); wait(limit=0.5); shot("aviso-aur")
    check("aviso del AUR sin triángulo", js("consent.glyph") == "" and "mantenido por la comunidad" in js("consent.text")); print(js("consent.text"))
elif mode == "filters":
    from PySide6.QtTest import QTest
    from PySide6.QtCore import Qt
    def names(): return [c["name"] for c in ceibo.property("results")]
    def open_pick(label, option): click(label); wait(limit=0.3); click(option, last=True); wait(limit=0.3)
    wait(lambda: not ceibo._updates_busy, 30)
    js('win.find("editor")'); wait(limit=0.5); wait(lambda: not ceibo._searching, 20); before = names()
    check("la búsqueda sigue igual sin filtros", len(before) > 5 and shows("Gestor") and shows("Ordenar") and not shows("Quitar filtros"))
    open_pick("Gestor", "Flatpak"); check("filtrar por gestor", shows("Gestor: Flatpak") and all("Flatpak" in c["sources"] for c in ceibo.property("results")))
    open_pick("Estado", "Sin instalar"); check("sumar otro filtro", not any(c["installed"] for c in ceibo.property("results")) and names()); shot("filtros-busqueda")
    open_pick("Ordenar", "Nombre (A–Z)"); check("ordenar", names() == sorted(names(), key=str.lower) and len(names()) > 5)
    n = names()[0]; js(f'win.showApp("{ceibo.property("results")[0]["key"]}")'); wait(limit=0.5); js("win.back()"); wait(limit=0.5); check("volver de una ficha conserva los filtros", shows("Gestor: Flatpak") and names()[0] == n)
    click("Quitar filtros"); check("quitar filtros devuelve todo", names() == before)
    open_pick("Gestor", "Flatpak"); js('win.go("home")'); js('win.find("music")'); wait(limit=0.5); check("una búsqueda nueva empieza sin filtros", not shows("Gestor: Flatpak"))
    # teclado: abrir, bajar, Intro
    from PySide6.QtQuick import QQuickItem
    pick = next(i for t, i in texts() if t == "Ordenar" and i.metaObject().className().startswith("Pick"))
    pick.forceActiveFocus(); QTest.keyClick(win, Qt.Key_Space); wait(limit=0.4); QTest.keyClick(win, Qt.Key_Down); QTest.keyClick(win, Qt.Key_Return); wait(limit=0.4)
    check("también con el teclado", shows("Ordenar: Nombre (A–Z)"))
    # --- instaladas
    flat = ceibo.sources.items["flatpak"]; flat.installed = lambda: {"org.gnome.Characters": "49.0", "org.gimp.GIMP": "3"}
    ceibo.sources.native.installed = lambda: {"bash": "5.2", "gimp": "3.0", "firefox": "140"}
    flat.updates = lambda: [("org.gnome.Characters", "49.0", "50.0")]; ceibo.sources.native.updates = lambda: [("bash", "5.2", "5.3"), ("firefox", "140", "141")]
    ceibo._refresh_installed(); ceibo._check_updates(); wait(lambda: len(ceibo._updates) == 3, 40); js('win.go("installed")'); wait(limit=0.5)
    def rows(page="installed"): return [(r["pkg"], r["backend"]) for r in js("JSON.stringify(view.item.view.rows)") and __import__("json").loads(js("JSON.stringify(view.item.view.rows)"))]
    total = rows(); native = ceibo.sources.native; open_pick("Gestor", native.name); check("Instaladas por gestor", rows() and {b for _p, b in rows()} == {native.id} and len(rows()) < len(total), str(rows()))
    open_pick("Estado", "Con actualización"); check("Instaladas con actualización", rows() == [("firefox", native.id)], str(rows())); shot("filtros-instaladas")
    click("Quitar filtros"); check("Instaladas sin filtros", rows() == total); open_pick("Ordenar", "Nombre (Z–A)"); z = [r["name"].lower() for r in __import__("json").loads(js("JSON.stringify(view.item.view.rows)"))]; check("Instaladas de la Z a la A", z == sorted(z, reverse=True) and len(z) == len(total), str(z))
    # --- actualizaciones
    js('win.go("updates")'); wait(limit=0.5); check("Actualizaciones completas", len(rows()) == 3, str(rows())); open_pick("Gestor", "Flatpak"); check("Actualizaciones por gestor", rows() == [("org.gnome.Characters", "flatpak")]); shot("filtros-actualizaciones")
    click("Quitar filtros"); open_pick("Tipo", "Sistema"); check("Actualizaciones del sistema, ya desplegadas", rows() == [("bash", native.id)] and shows("bash")); click("Quitar filtros")
    click("Filtrar"); [QTest.keyClick(win, c) for c in "zzz"]; wait(limit=0.3); check("sin coincidencias lo dice", shows("Nada coincide con estos filtros.")); check("el contador no cambia al filtrar", len(ceibo.property("updates")) == 3)
elif mode == "looks":
    def dots(): return [i for i in find_all("HalfDot") if i.isVisible()]
    def find_all(name, item=None):
        for i in (item or win.contentItem()).childItems():
            if i.metaObject().className().startswith(name): yield i
            yield from find_all(name, i)
    def color(name): return js(f"String(Theme.{name})")
    js('win.go("settings")'); wait(limit=0.6); js("view.item.contentY = 200"); wait(limit=0.3); check("las variantes están ocultas", not dots() and shows("OLED") and shows("Catppuccin"))
    click("OLED"); check("OLED es negro puro", color("bg") == "#000000" and color("side") == "#000000" and ceibo.property("dark") and not dots())
    click("Catppuccin"); check("Catppuccin muestra 4 variantes y 14 colores", len(dots()) == 18 and color("bg") == "#1e1e2e", str(len(dots())))
    js("view.item.contentY = 420"); wait(limit=0.4)
    click("Latte"); check("Latte es claro", color("bg") == "#eff1f5" and not ceibo.property("dark"))
    for flavor in ("latte", "frappe", "macchiato", "mocha"):
        ceibo.setSetting("flavor", flavor); low = []
        for accent in js("JSON.stringify(Theme.accents)").strip("[]").replace('"', "").split(","):
            ceibo.setSetting("accent", accent); wait(limit=0.02)
            for a, b, need in (("link", "button", 4.3), ("accentInk", "accent", 4), ("text", "card", 4.5), ("soft", "card", 4.4)):
                if (c := js(f"Theme.contrast(Theme.{a}, Theme.{b})")) < need: low.append((accent, a, round(c, 2)))
        check(f"{flavor}: los textos se leen con los 14 colores", not low, str(low))
    from ceibo.core.store import Settings
    ceibo.setSetting("accent", "teal"); s = Settings(); check("queda guardado", (s["theme"], s["flavor"], s["accent"]) == ("catppuccin", "mocha", "teal")); shot("catppuccin")
    click("Claro") if shows("Claro") else None; check("volver a Claro oculta las variantes", not dots() and color("bg") == "#ffffff")
    # --- árabe: todo reflejado, nada fuera de la ventana ni encimado
    from PySide6.QtCore import QRectF
    def box(i): return i.mapRectToScene(QRectF(0, 0, i.width(), i.height()))
    for style in ("mac", "win"):
        ceibo.setSetting("style", style); ceibo.setLanguage("ar"); wait(limit=0.6)
        for page, arg in (("home", ""), ("category", "juegos"), ("installed", ""), ("updates", ""), ("sources", ""), ("settings", ""), ("appimage", ""), ("files", ""), ("script", ""), ("lang", "")):
            js(f'win.go("{page}", {{id: "{arg}"}})' if arg else f'win.go("{page}")'); wait(limit=0.5); bad = []
            found = [(t, box(i)) for t, i in texts() if i.metaObject().className().startswith("T_") and i.property("opacity") > 0]
            bad += [t for t, b in found if b.left() < -1 or b.right() > win.width() + 1]
            for n, (t, a) in enumerate(found):
                for u, b in found[n + 1:]:
                    both = a.intersected(b)
                    if both.width() > 6 and both.height() > 6 and a != b: bad.append((t[:20], u[:20]))
            menu = next(b for t, b in found if t == "Ceibo Store"); check(f"árabe {style} {page}", menu.left() > win.width() * 0.6 and not bad, str(bad[:4]))
    ceibo.setLanguage("es"); wait(limit=0.4); check("al volver al español se endereza", box(next(i for t, i in texts() if t == "Ceibo Store")).left() < 200)
elif mode == "system":
    def master(**v): ceibos.FILE.write_text("".join(f"CEIBOS_{k}={x}\n" for k, x in v.items())); ceibos.FILE.chmod(0o644)
    def bg(): return js("String(Theme.page)")
    def label(): return [c for c in ("Tema del sistema", "Claro", "Oscuro", "OLED", "Catppuccin") if js(f'(function f(i) {{ if (i.visible && i.label === "{c}" && i.on === true) return true; for (var n = 0; n < i.children.length; n++) if (f(i.children[n])) return true; return false }})(view.item.contentItem)')]
    ceibo.setSetting("dark", None); js('win.go("settings")'); wait(limit=0.5); check("sin CeibOS no existe la opción", not shows("Tema del sistema"))
    master(SYSTEM_THEME="off", THEME="oled"); wait(limit=3.5); check("apagado tampoco", not shows("Tema del sistema") and bg() != "#000000")
    master(LANG="es", SYSTEM_THEME="on", THEME="oled"); check("al encenderlo aparece y se aplica solo", wait(lambda: bg() == "#000000", 5) and shows("Tema del sistema") and label() == ["Tema del sistema"], str(label()))
    for t, color in (("light", "#ffffff"), ("dark", "#1c1c1e")): master(SYSTEM_THEME="on", THEME=t); check(f"cambia en vivo a {t}", wait(lambda: bg() == color, 5) and label() == ["Tema del sistema"], bg())
    for f, color in (("latte", "#eff1f5"), ("frappe", "#303446"), ("macchiato", "#24273a"), ("mocha", "#1e1e2e")): master(SYSTEM_THEME="on", THEME="catppuccin", CATPPUCCIN_FLAVOR=f, CATPPUCCIN_ACCENT="teal"); check(f"Catppuccin {f}", wait(lambda: bg() == color, 5) and ceibo.property("accent") == "teal")
    check("las variantes no se ofrecen si manda el sistema", not shows("Variante")); js("view.item.contentY = 560"); shot("tema-sistema"); win.resize(1900, 1000); js("view.item.contentY = 300"); shot("tema-sistema-ancho")
    click("Catppuccin"); check("Catppuccin a mano usa los del usuario", label() == ["Catppuccin"] and shows("Variante") and ceibo.property("accent") == "mauve")
    click("Claro"); master(SYSTEM_THEME="on", THEME="oled"); wait(limit=3.5); check("elegido a mano: el sistema no lo cambia", bg() == "#ffffff" and label() == ["Claro"])
    click("Tema del sistema"); check("volver al del sistema", bg() == "#000000" and label() == ["Tema del sistema"])
    ceibo.setSetting("style", "win"); wait(limit=0.3); shot("tema-sistema-compacto"); check("también en Compacto", bg() == "#000000"); ceibo.setSetting("style", "mac")
    ceibos.FILE.chmod(0o666); check("si cualquiera puede escribirlo, se ignora", wait(lambda: not shows("Tema del sistema"), 5) and bg() != "#000000")
    master(LANG="ja", SYSTEM_THEME="off"); check("el idioma sale del mismo archivo", wait(lambda: ceibo.property("currentLanguage") == "ja", 5))
elif mode == "categories":
    wait(lambda: ceibo._home, 15); shot("explorar")
    check("Explorar muestra las categorías", shows("Categorías") and all(shows(c["name"]) for c in ceibo.property("categories")))
    for c in ceibo.property("categories"):
        t = time.time(); found = ceibo.category(c["id"]); check(f"hay apps en {c['name']}", len(found) > 5, f"{len(found)} en {time.time() - t:.2f}s")
    t = time.time(); click("Juegos"); check("clic en Juegos abre la categoría", js("win.page") == "category" and shows("Juegos"), f"{time.time() - t:.2f}s"); shot("categoria")
    keys = [a["key"] for a in ceibo.category("juegos")]; check("solo hay juegos", all("Game" in ceibo.catalog.apps[k]["cats"] for k in keys))
    ceibo.setLanguage("en"); wait(limit=0.5); wait(lambda: ceibo._ready, 60); check("el título sigue al idioma", shows("Games")); ceibo.setLanguage("es"); wait(limit=0.5); wait(lambda: ceibo._ready, 60)
    name = js("view.item.apps[0].name"); click(name, last=True); check("clic en un juego abre su ficha", js("win.page") == "app")
    click("Volver"); check("Volver regresa a la categoría", js("win.page") == "category" and shows("Juegos"))
    click("Volver"); check("Volver otra vez regresa a Explorar", js("win.page") == "home")
elif mode in ("sizes", "huge"):
    # De ventana chica a 8K: las listas llegan al borde derecho, los formularios quedan centrados y nada se encima.
    from PySide6.QtCore import QRectF
    def box(i): return i.mapRectToScene(QRectF(0, 0, i.width(), i.height()))
    def every(names, item=None):
        for i in (item or win.contentItem()).childItems():
            if i.isVisible():
                if i.metaObject().className().split("_")[0] in names: yield i
                yield from every(names, i)
    wait(lambda: ceibo._home, 15); wait(lambda: not ceibo._updates_busy, 30)
    ceibo.sources.native.updates = lambda: [(f"paquete-{n}", "1", "2") for n in range(60)]; ceibo._check_updates(); wait(limit=0.8)
    js('win.find("editor")'); wait(limit=0.6); wait(lambda: not ceibo._searching, 20); js('win.showApp("org.gimp.gimp")'); wait(lambda: not ceibo._app_busy, 15)
    from PySide6.QtCore import Qt
    from PySide6.QtTest import QTest
    for w, h in ((860, 560), (1220, 800), (1920, 1080), (2560, 1440)) if mode == "sizes" else ((3440, 1440), (3840, 2160), (7680, 4320)):
        for style in ("mac", "win"):
            win.resize(w, h); ceibo.setSetting("style", style); bad = []
            for page in ("home", "category", "search", "installed", "updates", "app", "sources", "settings", "script", "files", "lang"):
                js(f'win.go("{page}", {{key: "org.gimp.gimp"}})' if page == "app" else 'win.go("category", {id: "juegos"})' if page == "category" else f'win.go("{page}")'); wait(limit=0.35)
                if page == "updates": js("view.item.open = true"); wait(limit=0.2)
                left = js("side.width"); boxes = [box(i) for i in every({"Row1", "AppCard"})]
                if page in ("home", "category", "search", "installed", "updates", "lang") and boxes and (gap := w - max(b.right() for b in boxes)) > 60 * js("Theme.zoom"): bad.append((page, "hueco a la derecha", round(gap)))
                if page in ("app", "sources", "settings", "script", "files"):
                    a, b = js("view.item.offset"), js("view.item.width - view.item.inner - 2 * Theme.pad - view.item.offset")
                    if abs(a - b) > 2: bad.append((page, "descentrado", a, b))
                found = [(t, box(i)) for t, i in texts() if i.metaObject().className().startswith("T_")]
                bad += [(page, "fuera", t[:20]) for t, b in found if b.right() > w + 1 or b.left() < -1]
                for n, (t, a) in enumerate(found[:150]):
                    for u, b in found[n + 1:150]:
                        both = a.intersected(b)
                        if both.width() > 6 and both.height() > 6 and a != b: bad.append((page, t[:20], u[:20]))
                if w in (1920, 3840, 7680) and style == "mac" and page in ("home", "search", "installed", "app", "settings", "sources"): win.grabWindow().scaledToWidth(1500).save(str(shots / f"ancho-{w}-{page}.png"))
            check(f"{w}×{h} {style}", not bad, str(bad[:5]))
            if style == "mac" and w in (1220, 7680):    # menús y diálogos: del mismo tamaño que el resto y dentro de la ventana
                zoom = js("Theme.zoom"); js("win.go('installed')"); wait(limit=0.4); click("Ordenar"); wait(limit=0.4)
                menu = max((box(i) for t, i in texts() if t == "Nombre (Z–A)"), key=lambda b: b.width()); check(f"menú a {w}", menu.height() > 12 * zoom and menu.right() < w); shot(f"menu-{w}")
                click("Nombre (Z–A)", last=True); check(f"clic en el menú a {w}", shows("Ordenar: Nombre (Z–A)")); click("Quitar filtros")
                js('win.confirmRemove("Prueba", null)'); wait(limit=0.5); ask = next(box(i) for t, i in texts() if t == "¿Quitar Prueba?"); check(f"diálogo centrado a {w}", abs(ask.center().x() - w / 2) < 40 * zoom and ask.height() > 20 * zoom); shot(f"dialogo-{w}"); js("removal.close()"); wait(limit=0.4)
                ceibo.setLanguage("ar"); wait(limit=0.6); js("win.go('installed')"); wait(limit=0.5)
                pick = min((i for i in every({"Pick"})), key=lambda i: box(i).left()); area = box(pick)
                QTest.mouseClick(win, Qt.LeftButton, Qt.NoModifier, area.center().toPoint()); wait(limit=0.5)
                panel = [box(i) for i in every({"QQuickPopupItem"})]
                check(f"menú en árabe a {w}", len(panel) == 1 and abs(panel[0].right() - area.right()) < 12 * zoom and panel[0].left() >= 0, f"{panel} {area}"); shot(f"menu-ar-{w}")
                QTest.keyClick(win, Qt.Key_Escape); ceibo.setLanguage("es"); wait(limit=0.5)
elif mode == "language":
    conf = HOME / ".config"; etc = util.FAKE / "etc/language"
    wait(limit=1); shot("idioma-primera-vez")
    check("sin distro ni KDE/GNOME pregunta", ceibo.property("needsLanguage") and shows("Elige tu idioma") and ceibo.property("currentLanguage") == "es")
    click("Deutsch"); check("elegir cierra la pantalla y traduce", not ceibo.property("needsLanguage") and shows("Entdecken") and not shows("Explorar"))
    german = wait(lambda: ceibo.catalog.apps["org.gnome.characters"]["name"] == "Zeichen", 25); check("las fichas también", german, ceibo.catalog.apps["org.gnome.characters"]["name"])
    wait(limit=0.5); shot("idioma-de")
    etc.write_text("ja"); wait(limit=4); check("elegido a mano: ignora el cambio del sistema", ceibo.property("currentLanguage") == "de")
    js('win.go("settings")'); wait(limit=0.5); click("Systemsprache"); check("volver a «sistema» toma el de la distro", ceibo.property("currentLanguage") == "ja" and ceibo.settings["language"] == "system")
    shot("ajustes-ja"); etc.write_text("pl_PL.UTF-8\n"); check("la distro cambia: cambia solo", wait(lambda: ceibo.property("currentLanguage") == "pl", 5) and shows("Ustawienia"))
    etc.unlink(); check("sin nada, usa LANG y no vuelve a preguntar", wait(lambda: ceibo.property("currentLanguage") == "es", 5) and not ceibo.property("needsLanguage"))
    os.environ["XDG_CURRENT_DESKTOP"] = "KDE"; conf.mkdir(exist_ok=True); (conf / "plasma-localerc").write_text("[Translations]\nLANGUAGE=sv\n")
    check("KDE cambia: cambia solo", wait(lambda: ceibo.property("currentLanguage") == "sv", 5))
    from ceibo.core import i18n
    os.environ["XDG_CURRENT_DESKTOP"] = "GNOME"; i18n._gnome["code"] = "ko"; check("GNOME cambia: cambia solo", wait(lambda: ceibo.property("currentLanguage") == "ko", 5))
    for code in i18n.CODES: ceibo.setLanguage(code); wait(limit=0.25)
    check("cambios rápidos por los 16", wait(lambda: ceibo.property("currentLanguage") == "ar" and shows("الإعدادات"), 5)); wait(limit=5)
    check("el catálogo sigue entero", len(ceibo.catalog.apps) > 1000 and bool(ceibo.home()))
sys.stdout.flush()
import shutil; shutil.rmtree(util.FAKE, True)
os._exit(check.bad)
