"""Catálogo único: funde las fichas AppStream de la distro y Flathub, y les suma los paquetes.

Orden para nombre, descripción y logo: distro/Flathub → Snap → logo genérico.
"""
import gzip
import html
import io
import re
import threading
import time
import xml.etree.ElementTree as ET
from pathlib import Path
from urllib.parse import urlparse

from .i18n import choose, current
from .system import ARCH, CACHE, HOME, http, norm, read_json, write_json

FLATHUB = "https://dl.flathub.org/repo/appstream"
FLATHUB_ARCH = ARCH if ARCH in ("x86_64", "aarch64") else "x86_64"
TYPES = {"desktop", "desktop-application", "console-application", "web-application"}
VERSION = 8
XML_LANG = "{http://www.w3.org/XML/1998/namespace}lang"
# Identificador, nombre visible y categorías de AppStream que reúne.
CATEGORIES = [
    ("juegos", "Juegos", {"Game"}), ("internet", "Internet", {"Network"}),
    ("multimedia", "Música y video", {"AudioVideo", "Audio", "Video"}), ("graficos", "Fotos y diseño", {"Graphics"}),
    ("oficina", "Productividad", {"Office"}), ("desarrollo", "Desarrollo", {"Development"}),
    ("educacion", "Educación y ciencia", {"Education", "Science"}), ("utilidades", "Utilidades", {"Utility"}),
    ("sistema", "Sistema", {"System", "Settings"}),
]
# Paquetes conocidos cuyo nombre no se parece al de la aplicación.
ALIASES = {
    "visual-studio-code": "com.visualstudio.code", "code": "com.visualstudio.code", "google-chrome": "com.google.chrome",
    "google-chrome-stable": "com.google.chrome", "discord": "com.discordapp.discord", "spotify": "com.spotify.client",
    "spotify-client": "com.spotify.client", "steam": "com.valvesoftware.steam", "steam-installer": "com.valvesoftware.steam",
    "telegram-desktop": "org.telegram.desktop", "obs-studio": "com.obsproject.studio", "libreoffice": "org.libreoffice.libreoffice",
    "libreoffice-fresh": "org.libreoffice.libreoffice", "libreoffice-still": "org.libreoffice.libreoffice",
    "brave": "com.brave.browser", "brave-browser": "com.brave.browser", "microsoft-edge-stable": "com.microsoft.edge",
    "vscodium": "com.vscodium.codium", "codium": "com.vscodium.codium", "gimp": "org.gimp.gimp", "vlc": "org.videolan.vlc",
    "zen-browser": "app.zen_browser.zen", "firefox-esr": "org.mozilla.firefox", "firefox": "org.mozilla.firefox",
    "mozillafirefox": "org.mozilla.firefox", "thunderbird": "org.mozilla.thunderbird", "signal-desktop": "org.signal.signal",
}
VARIANT = re.compile(r"-(bin|git|appimage|stable|latest|nightly|beta|electron|native|desktop|flatpak)$")
GENERIC = {"app", "application", "desktop", "client", "gui", "main", "browser", "studio", "player", "editor", "viewer",
           "manager", "launcher", "gtk", "qt", "linux", "tool", "tools", "code", "platform", "game", "core", "software"}


def base_id(cid):
    cid = cid.strip().lower()
    return cid[:-8] if cid.endswith(".desktop") else cid


def tail(cid):
    """Último tramo del ID: «org.mozilla.firefox» y «firefox.desktop» → «firefox»."""
    return norm(base_id(cid).split(".")[-1])


def host(url):
    name = (urlparse(url or "").hostname or "").removeprefix("www.")
    # En sitios compartidos el dominio no identifica al proyecto.
    if name in ("github.com", "gitlab.com", "codeberg.org", "sourceforge.net", "launchpad.net", "apps.kde.org", ""):
        path = urlparse(url or "").path.strip("/").lower()
        return f"{name}/{path}" if path else ""
    return name


def _pick(node, tag, lang):
    """El hijo en el idioma pedido o, si no está, el original."""
    found = {}
    for child in node.findall(tag):
        found.setdefault(child.get(XML_LANG), child)
    want = choose(found, lang) if lang else None
    return found.get(want, found.get(None))


def _text(node, tag, lang):
    found = _pick(node, tag, lang)
    return " ".join("".join(found.itertext()).split()) if found is not None else ""


def _description(node, lang):
    """HTML mínimo y seguro: se rescribe desde el texto, sin conservar etiquetas ajenas."""
    if node is None:
        return ""
    lang = choose({c.get(XML_LANG) for c in node.iter()}, lang)
    parts, best = [], lang is not None and any(c.get(XML_LANG) == lang for c in node)
    for child in node:
        code = child.get("{http://www.w3.org/XML/1998/namespace}lang")
        if child.tag == "p" and code == (lang if best else None):
            parts.append(f"<p>{html.escape(' '.join(''.join(child.itertext()).split()))}</p>")
        elif child.tag in ("ul", "ol"):
            items = [li for li in child if li.get("{http://www.w3.org/XML/1998/namespace}lang") in (lang, None)]
            local = [li for li in items if li.get("{http://www.w3.org/XML/1998/namespace}lang") == lang]
            lis = "".join(f"<li>{html.escape(' '.join(''.join(li.itertext()).split()))}</li>" for li in (local or items))
            parts.append(f"<ul>{lis}</ul>")
    return "".join(parts)


def clean_html(text):
    """Para descripciones que ya llegan como HTML (DEP-11): solo sobreviven párrafos y listas."""
    text = html.escape(html.unescape(re.sub(r"<(?!/?(p|ul|ol|li)\s*>)[^>]*>", "", text or "")), quote=False)
    return re.sub(r"&lt;(/?(?:p|ul|ol|li))\s*&gt;", r"<\1>", text)


def parse_xml(stream, lang):
    comps, origin = [], ""
    root = None
    for event, node in ET.iterparse(stream, events=("start", "end")):
        if event == "start":
            if root is None:
                root, origin = node, node.get("origin", "")
            continue
        if node.tag != "component":
            continue
        if node.get("type") in TYPES:
            kw = node.find("keywords")
            kw = [] if kw is None else kw
            local = choose({k.get(XML_LANG) for k in kw}, lang)
            shots = []
            for shot in node.iterfind("screenshots/screenshot"):
                images = shot.findall("image")
                best = max((i for i in images if i.get("type") == "thumbnail" and int(i.get("width", 0)) <= 800),
                           key=lambda i: int(i.get("width", 0)), default=None)
                best = best if best is not None else (images[0] if images else None)
                if best is not None and best.text and best.text.strip().startswith("https://"):
                    shots.append(best.text.strip())
            dev = node.find("developer")
            comps.append({
                "id": (node.findtext("id") or "").strip(), "pkg": node.findtext("pkgname") or "",
                "name": _text(node, "name", lang), "orig": _text(node, "name", ""),
                "summary": _text(node, "summary", lang),
                "desc": _description(_pick(node, "description", lang), lang),
                "icons": [[int(i.get("width", 0) or 0), i.get("type"), (i.text or "").strip()] for i in node.findall("icon")
                          if i.get("type") in ("cached", "remote", "stock")],
                "cats": [c.text.strip() for c in node.iterfind("categories/category") if c.text],
                "words": " ".join(k.text for k in kw if k.text and k.get(XML_LANG) in (None, local)).lower(),
                "dev": (_text(dev, "name", lang) if dev is not None else "") or _text(node, "developer_name", lang),
                "home": next((u.text for u in node.findall("url") if u.get("type") == "homepage"), "") or "",
                "license": node.findtext("project_license") or "", "shots": shots[:6], "origin": origin,
            })
        node.clear()
        if root is not None and len(root) > 200:
            root.clear()
    return [c for c in comps if c["id"] and c["name"]]


def parse_dep11(stream, lang):
    """Formato YAML de Debian y Ubuntu."""
    try:
        import yaml
    except ImportError:
        return []
    loader = getattr(yaml, "CSafeLoader", yaml.SafeLoader)
    comps, origin, media = [], "", ""

    def pick(value):
        if not isinstance(value, dict):
            return value or ""
        return value.get(choose(value, lang)) or value.get("C") or next(iter(value.values()), "")
    for doc in yaml.load_all(stream, loader):
        if not isinstance(doc, dict):
            continue
        if "File" in doc:
            origin, media = doc.get("Origin", ""), doc.get("MediaBaseUrl", "")
            continue
        if doc.get("Type") not in TYPES or not doc.get("ID"):
            continue
        icons = [[i.get("width", 0), "cached", i["name"]] for i in (doc.get("Icon") or {}).get("cached", []) if "name" in i]
        icons += [[i.get("width", 0), "remote", f"{media}/{i['url']}" if "://" not in i["url"] else i["url"]]
                  for i in (doc.get("Icon") or {}).get("remote", []) if i.get("url")]
        shots = []
        for shot in doc.get("Screenshots") or []:
            image = next((t for t in shot.get("thumbnails") or [] if t.get("width", 0) >= 600), shot.get("source-image") or {})
            if url := image.get("url"):
                shots.append(url if "://" in url else f"{media}/{url}")
        words = doc.get("Keywords") or {}
        comps.append({
            "id": str(doc["ID"]), "pkg": doc.get("Package", ""), "name": str(pick(doc.get("Name"))),
            "orig": str((doc.get("Name") or {}).get("C") or pick(doc.get("Name"))),
            "summary": str(pick(doc.get("Summary"))), "desc": clean_html(str(pick(doc.get("Description")))), "icons": icons,
            "cats": doc.get("Categories") or [], "words": " ".join(map(str, pick(words) or [])).lower(),
            "dev": str(pick((doc.get("Developer") or {}).get("name") or doc.get("DeveloperName"))),
            "home": (doc.get("Url") or {}).get("homepage", ""), "license": str(doc.get("ProjectLicense") or ""),
            "shots": shots[:6], "origin": origin})
    return [c for c in comps if c["name"]]


def distro_files(root=Path("/")):
    found = {}
    for folder in ("usr/share/swcatalog", "var/lib/swcatalog", "var/cache/swcatalog", "usr/share/app-info",
                   "var/lib/app-info", "var/cache/app-info"):
        for sub in ("xml", "xmls", "yaml"):
            base = root / folder / sub
            if base.is_dir():
                for file in sorted(base.iterdir()):
                    if re.search(r"\.(xml|ya?ml)(\.gz)?$", file.name) and "pwa-list" not in file.name:
                        found.setdefault(file.name, file)
    lists = root / "var/lib/apt/lists"
    if lists.is_dir() and not any(".yml" in n for n in found):
        for file in lists.glob("*dep11*Components*.yml*"):
            if file.suffix in (".gz", ".yml"):
                found[file.name] = file
    return list(found.values())


def load_files(files, tag, lang):
    """Lee fichas y guarda el resultado: abrir la app otra vez es inmediato."""
    stamp = [VERSION, lang, [[str(f), int(f.stat().st_mtime), f.stat().st_size] for f in files]]
    cache = CACHE / f"appstream-{tag}.json"
    saved = read_json(cache, {})
    if saved.get("stamp") == stamp:
        return saved["comps"]
    comps = []
    for file in files:
        try:
            raw = file.read_bytes()
            raw = gzip.decompress(raw) if raw[:2] == b"\x1f\x8b" else raw
            stream = io.BytesIO(raw)
            comps += parse_dep11(stream, lang) if re.search(r"\.ya?ml", file.name) else parse_xml(stream, lang)
        except (OSError, ET.ParseError, ValueError):
            continue
    write_json(cache, {"stamp": stamp, "comps": comps})
    return comps


def flathub_file(refresh=False):
    """Fichas de Flathub: las de Flatpak si existen; si no, una copia descargada (dura 2 días)."""
    copy = CACHE / "flathub.xml.gz"
    if copy.exists() and not refresh and time.time() - copy.stat().st_mtime < 2 * 86400:
        return copy
    for base in (HOME / ".local/share/flatpak", Path("/var/lib/flatpak")):
        file = base / "appstream/flathub" / FLATHUB_ARCH / "active/appstream.xml.gz"
        if file.exists() and time.time() - file.stat().st_mtime < 7 * 86400 and not refresh:
            return file
    try:
        data, _ = http(f"{FLATHUB}/{FLATHUB_ARCH}/appstream.xml.gz", timeout=60, headers={"Accept-Encoding": "identity"})
        copy.parent.mkdir(parents=True, exist_ok=True)
        tmp = copy.with_suffix(".tmp")
        tmp.write_bytes(data)
        tmp.replace(copy)
    except (OSError, ValueError):
        pass
    return copy if copy.exists() else None


class Catalog:
    def __init__(self):
        self.apps, self.by_pkg, self.by_name, self.by_home = {}, {}, {}, {}
        self.lock, self.loading = threading.RLock(), threading.Lock()
        self.local_icons, self.have = {}, {}        # have: {gestor: paquetes instalados}

    # ----- carga -----
    def load(self, native="", roots=None, lang=""):
        with self.loading:                  # una carga a la vez
            return self._load(native, roots, lang or current())

    def _load(self, native, roots, lang):
        file = flathub_file()
        flathub = load_files([file], "flathub", lang) if file else []
        new = Catalog()                     # se arma aparte: la interfaz nunca ve un catálogo a medias
        for base in (Path("/var/lib/flatpak"), HOME / ".local/share/flatpak"):
            folder = base / "appstream/flathub" / FLATHUB_ARCH / "active/icons/128x128"
            if folder.is_dir():         # logos que Flatpak ya descargó: no hace falta Internet
                new.local_icons.update((f.name, f.as_uri()) for f in folder.iterdir())
        for comp in flathub:
            new._add_flathub(comp)
        for backend, root in (roots or {native: Path("/")}).items():
            if backend:
                tag = re.sub(r"\W", "_", backend)
                # Las ediciones ESR al final: si está también la normal, es ella la que se une a la ficha de Flathub.
                for comp in sorted(load_files(distro_files(Path(root)), tag, lang), key=lambda c: c["pkg"].lower().endswith("-esr")):
                    new._add_distro(comp, backend, Path(root))
        with self.lock:
            # Al recargar (otro idioma u otro origen) se conserva lo que ya aportaron los gestores.
            for key, old in self.apps.items():
                app = new.apps.setdefault(key, old)
                for backend, origin in old["origins"].items():
                    app["origins"].setdefault(backend, origin)
                app["icons"] += [i for i in old["icons"] if i not in app["icons"]]
            self.apps, self.by_pkg, self.by_name = new.apps, new.by_pkg, new.by_name
            self.by_home, self.local_icons = new.by_home, new.local_icons
        return len(self.apps)

    def _new(self, key, comp):
        app = {k: comp.get(k, "") for k in ("name", "summary", "desc", "dev", "home", "license")}
        app.update(key=key, id=comp["id"], cats=list(comp["cats"]), words=comp["words"], shots=list(comp["shots"]),
                   icons=[], origins={}, app=True)
        self.apps[key] = app
        app["orig"] = comp.get("orig") or app["name"]
        for name in dict.fromkeys((norm(app["orig"]), norm(app["name"]))):
            self.by_name.setdefault(name, []).append(key)
        if web := host(app["home"]):
            self.by_home.setdefault(web, []).append(key)
        return app

    def _add_flathub(self, comp):
        key = base_id(comp["id"])
        if key in self.apps:
            return
        cid = comp["id"].removesuffix(".desktop") if not comp["id"].count(".") > 3 else comp["id"]
        cached = next((i[2] for i in sorted(comp["icons"], reverse=True) if i[1] == "cached"), "")
        app = self._new(key, comp)
        if cached in self.local_icons:
            app["icons"].append(self.local_icons[cached])
        if cached:
            app["icons"].append(f"{FLATHUB}/{FLATHUB_ARCH}/icons/128x128/{cached}")
            app["icons"].append(f"{FLATHUB}/{FLATHUB_ARCH}/icons/64x64/{cached}")
            cid = cached.rsplit(".", 1)[0]
        app["origins"]["flatpak"] = {"pkg": cid, "version": "", "repo": "Flathub", "summary": comp["summary"]}

    def _add_distro(self, comp, backend, root):
        key = base_id(comp["id"])
        icons, stock = [], []
        for _, kind, value in sorted(comp["icons"], reverse=True):
            if kind == "remote" and value.startswith("https://"):
                icons.append(value)
            elif kind == "stock":
                stock = [f"theme:{value}"]
            elif kind == "cached":
                for base in ("usr/share/swcatalog", "var/lib/swcatalog", "var/cache/swcatalog", "usr/share/app-info",
                             "var/lib/app-info", "var/cache/app-info"):
                    for size in ("128x128", "64x64", "48x48"):
                        file = root / base / "icons" / comp["origin"] / size / value
                        if file.exists():
                            icons.append(file.as_uri())
                            break
        icons += stock
        app, apart = self.apps.get(key), False
        if not app and (app := self._same(comp)) and app["origins"].get(backend, {}).get("pkg", comp["pkg"]) != comp["pkg"]:
            app, apart = None, True                      # otro paquete de la misma distro ya ocupa ese lugar: no se esconde ninguno
        if app:
            app["icons"] += [i for i in icons if i not in app["icons"]]
            app["shots"] = app["shots"] or comp["shots"]
            app["desc"] = app["desc"] or comp["desc"]
            app["cats"] = app["cats"] or list(comp["cats"])
        else:
            app = self._new(key, comp)
            app["icons"] = icons
            app["apart"] = apart            # la tarjeta muestra su paquete para distinguirla
            if apart and comp["pkg"].lower().endswith("-esr") and "esr" not in app["name"].lower():
                app["name"] += " ESR"
        if comp["pkg"] and backend not in app["origins"]:
            app["origins"][backend] = {"pkg": comp["pkg"], "version": "", "repo": "", "summary": comp["summary"]}
            # Un paquete puede traer varias fichas (hugin y sus ayudantes): lo representa la que se llama como él.
            if (backend, comp["pkg"]) not in self.by_pkg or tail(comp["id"]) == norm(comp["pkg"]):
                self.by_pkg[(backend, comp["pkg"])] = app["key"]

    def _same(self, comp):
        """Misma app con otro ID. Nunca basta con que los nombres se parezcan: hace falta una segunda prueba."""
        web, pkg, end = host(comp["home"]), norm(comp["pkg"]), tail(comp["id"])
        for key in self.by_name.get(norm(comp.get("orig") or comp["name"]), []):
            app = self.apps[key]
            if (web and web == host(app["home"])) or pkg in (norm(app["orig"]), tail(app["id"])):
                return app
        # openSUSE llama «Firefox Web Browser» (ID firefox) a Firefox: misma web y mismo final de ID.
        for key in self.by_home.get(web, []):
            app = self.apps[key]
            if end in (tail(app["id"]), norm(app["orig"])):
                return app
        app = self.apps.get(ALIASES.get(comp["pkg"].lower()))
        return app if app and end in (tail(app["id"]), pkg) else None

    # ----- unir paquetes sueltos -----
    def match(self, backend, name, title="", home=""):
        """Clave de la app a la que pertenece un paquete, o None si no es claro."""
        if key := self.by_pkg.get((backend, name)):
            return key
        plain = name.split("/")[-1].lower()
        while VARIANT.search(plain):
            plain = VARIANT.sub("", plain)
        for alias in (name.lower(), plain):
            if (key := ALIASES.get(alias)) in self.apps:
                return key
        for text in dict.fromkeys((norm(title), norm(name.split("/")[-1]), norm(plain))):
            keys = self.by_name.get(text, []) if len(text) > 2 else []
            if len(keys) > 1 and home:
                keys = [k for k in keys if host(self.apps[k]["home"]) == host(home)]
            if len(keys) == 1:
                theirs, ours = host(home), host(self.apps[keys[0]]["home"])
                # Nombres cortos o corrientes: solo si la web no lo contradice.
                if text in GENERIC and theirs != ours:
                    continue
                return keys[0]
        return None

    def _keeps(self, key, backend, old, name, votes=0):
        """Entre dos variantes (firefox, firefox-bin…), ¿sigue la que estaba? Manda la ficha oficial, luego la
        instalada, luego los votos; al final, la edición normal antes que la ESR y el nombre corto."""
        have = self.have.get(backend, ())
        if self.by_pkg.get((backend, old["pkg"])) == key:
            return True
        if (old["pkg"] in have) != (name in have):
            return old["pkg"] in have
        if old.get("votes", 0) or votes:
            return old.get("votes", 0) >= votes
        return (old["pkg"].endswith("-esr"), len(old["pkg"])) <= (name.endswith("-esr"), len(name))

    def set_installed(self, backend, names):
        """Une lo instalado con su app aunque la distro no publique fichas: así no se ofrece «Obtener»."""
        with self.lock:
            self.have[backend] = set(names)
            for name in names:
                key = self.match(backend, name)
                if not key:
                    continue
                origins = self.apps[key]["origins"]
                old = origins.get(backend)
                if old and (old["pkg"] == name or self._keeps(key, backend, old, name)):
                    continue
                if old:
                    self._technical(backend, old["pkg"], old["summary"])["origins"][backend] = old
                origins[backend] = {"pkg": name, "version": "", "repo": "", "summary": ""}

    def add_pkg(self, backend, pkg):
        """Suma un paquete como origen de su app, o crea una ficha técnica si no hay app."""
        with self.lock:
            key = self.match(backend, pkg.name, pkg.extra.get("title", ""), pkg.extra.get("url", ""))
            if key:
                app = self.apps[key]
                old = app["origins"].get(backend)
                if old and old["pkg"] != pkg.name:
                    if self._keeps(key, backend, old, pkg.name, pkg.extra.get("votes", 0)):
                        key = None
                    else:
                        self._technical(backend, old["pkg"], old["summary"])["origins"][backend] = old
            if not key:
                key = f"{backend}:{pkg.name}"
                self._technical(backend, pkg.name, pkg.summary, pkg.extra)
            app = self.apps[key]
            app["origins"][backend] = {"pkg": pkg.name, "version": pkg.version, "repo": pkg.repo, "summary": pkg.summary,
                                       **{k: v for k, v in pkg.extra.items() if k in ("classic", "votes", "outdated", "copr")}}
            if icon := pkg.extra.get("icon"):
                if icon not in app["icons"]:
                    app["icons"].append(icon)
            app["summary"] = app["summary"] or pkg.summary
            app["desc"] = app["desc"] or pkg.extra.get("desc", "")
            app["shots"] = app["shots"] or pkg.extra.get("shots", [])
            return key

    def _technical(self, backend, name, summary, extra=None):
        extra = extra or {}
        return self.apps.setdefault(f"{backend}:{name}", {
            "key": f"{backend}:{name}", "id": "", "name": extra.get("title") or name, "summary": summary, "desc": "",
            "dev": extra.get("dev", ""), "home": extra.get("url", ""), "license": "", "cats": [], "words": "", "shots": [],
            "icons": [], "origins": {}, "app": bool(extra.get("icon"))})

    # ----- consulta -----
    def search(self, query, limit=80):
        q, words = norm(query), query.lower().split()
        if not q:
            return []
        scored = []
        with self.lock:
            for key, app in self.apps.items():
                name, orig = norm(app["name"]), norm(app.get("orig", ""))
                if q in (name, orig):
                    score = 100
                elif name.startswith(q) or orig.startswith(q):
                    score = 80
                elif q in name or q in orig:
                    score = 55
                elif words and all(w in app["words"] or w in app["name"].lower() for w in words):
                    score = 30
                elif words and all(w in f"{app['name']} {app['summary']}".lower() for w in words):
                    score = 20
                elif any(q == norm(o["pkg"]) for o in app["origins"].values()):
                    score = 90
                else:
                    continue
                score += (3 if app["app"] else -15) + min(len(app["origins"]), 3) * 2 - min(len(app["name"]), 40) / 40
                scored.append((score, key))
        scored.sort(key=lambda s: -s[0])
        return [k for _, k in scored[:limit]]

    def category(self, cid):
        """Apps de una categoría: primero las que están en más orígenes y después por nombre."""
        wanted = next((c[2] for c in CATEGORIES if c[0] == cid), set())
        with self.lock:
            found = [a for a in self.apps.values() if a["app"] and wanted & set(a["cats"])]
        found.sort(key=lambda a: (-len(a["origins"]), a["name"].lower()))
        return [a["key"] for a in found]

    def candidates(self, app):
        """Nombres de paquete probables de una app, del más al menos fiable."""
        names = [o["pkg"] for b, o in app["origins"].items() if b not in ("flatpak", "copr") and "/" not in o["pkg"]]
        names += [n for n, key in ALIASES.items() if key == app["key"]]
        words = re.sub(r"[^a-z0-9+ -]", "", app.get("orig", app["name"]).lower()).split()
        names += ["-".join(words), "".join(words)]
        last = app["id"].removesuffix(".desktop").split(".")[-1].lower() if app["id"] else ""
        if last not in GENERIC and norm(last) == norm(app.get("orig", app["name"])):
            names.append(last)
        return [n for n in dict.fromkeys(names) if len(n) > 1 and n not in GENERIC or n in ALIASES]
