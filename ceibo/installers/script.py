"""Instaladores «curl | bash»: completar, comprobar, mostrar y recién entonces ejecutar."""
import re
import shlex
import subprocess
import time
import uuid
from pathlib import Path
from urllib.parse import urljoin, urlparse

from ..core.i18n import _
from ..core.steps import Step
from ..core.system import CACHE, DATA, HOME, LOCAL_BIN, http, slug, which

LIMIT = 4 << 20
SHELLS = ("bash", "sh", "zsh", "dash", "ksh")
GUESSES = ("install.sh", "install", "get.sh", "get", "setup.sh", "installer.sh", "scripts/install.sh")
WATCH = [HOME, HOME / ".config", HOME / ".local/share", LOCAL_BIN, HOME / ".local/opt", Path("/usr/local/bin"), Path("/opt")]


def parse(text):
    """Interpreta un link o un comando completo.

    Devuelve {url, shell, args, env, sudo} o {raw} si no es una forma conocida.
    """
    text = text.strip().lstrip("$ ").strip()
    if not text:
        raise ValueError(_("Pega un link o un comando."))
    if re.fullmatch(r"(https?://)?[\w-]+(\.[\w-]+)+(:\d+)?(/\S*)?", text):
        return {"url": text if "://" in text else "https://" + text, "shell": "", "args": [], "env": {}, "sudo": False}
    url = r"""["']?(https?://[^\s"')|]+)["']?"""
    fetch = rf"(?:curl|wget)(?:\s+-[^\s|]+(?:\s+(?!-|[\"']?https?:)[\"']?[\w=.,:/-]+[\"']?)?)*\s+{url}(?:\s+-[^\s|]+)*"
    shells = "|".join(SHELLS)
    forms = [
        rf"^{fetch}\s*\|\s*(?P<pre>(?:sudo\s+(?:-E\s+)?)?(?:env\s+)?(?:\w+=\S+\s+)*)(?P<sh>{shells})(?P<rest>(?:\s+[^|;&<>`$]*)?)$",
        rf"^(?P<pre>(?:sudo\s+)?(?:\w+=\S+\s+)*)(?:/bin/|/usr/bin/)?(?P<sh>{shells})\s+-c\s+\"\$\({fetch}\)\"(?P<rest>[^|;&<>`$]*)$",
        rf"^(?P<pre>(?:sudo\s+)?(?:\w+=\S+\s+)*)(?P<sh>{shells})\s+<\(\s*{fetch}\s*\)(?P<rest>[^|;&<>`$]*)$",
    ]
    for form in forms:
        if match := re.match(form, text):
            link = next(g for g in match.groups() if g and g.startswith("http"))
            words = shlex.split(match["pre"])
            args = shlex.split(match["rest"])
            if "-c" not in form:
                while args and args[0] in ("-s", "-", "-x", "-e", "-ex"):
                    args.pop(0)
            elif args and args[0] in ("--", "_"):
                args.pop(0)
            if args[:1] == ["--"]:
                args.pop(0)
            return {"url": link, "shell": match["sh"], "args": args, "sudo": "sudo" in words,
                    "env": dict(w.split("=", 1) for w in words if "=" in w)}
    return {"raw": text}


def looks_like_script(body, content_type=""):
    head = body[:2000].decode("utf-8", "replace").lstrip("\ufeff\n\r\t ")
    if b"\x00" in body[:4000] or re.match(r"<(!doctype|html|\?xml|head|body|svg)", head, re.I):
        return ""
    first = head.split("\n", 1)[0]
    if first.startswith("#!"):
        return next((s for s in SHELLS if re.search(rf"\b{s}\b", first)), "")
    if "html" in content_type or "json" in content_type or head.startswith(("{", "[")):
        return ""
    # Sin «#!»: solo si bash lo entiende y tiene pinta de script (`bash -n` no ejecuta nada).
    if not re.search(r"^\s*(set -|if \[|echo |export |function |\w+\(\)\s*\{|curl |[A-Z_]+=)", body.decode("utf-8", "replace"), re.M):
        return ""
    check = subprocess.run([which("bash") or "bash", "-n"], input=body, capture_output=True, timeout=10)
    return "bash" if check.returncode == 0 else ""


def candidates(url):
    parts = urlparse(url)
    path = parts.path.strip("/").split("/")
    if parts.hostname in ("github.com", "www.github.com") and len(path) >= 2:
        owner, repo = path[0], path[1].removesuffix(".git")
        raw = f"https://raw.githubusercontent.com/{owner}/{repo}/"
        if path[2:3] in (["blob"], ["raw"]):
            return [raw + "/".join(path[3:])]
        return [f"{raw}HEAD/{g}" for g in ("install.sh", "scripts/install.sh", "script/install.sh", "tools/install.sh",
                                           "get.sh", "setup.sh", "installer.sh", "install")]
    if parts.hostname == "gitlab.com" and "/-/blob/" in url:
        return [url.replace("/-/blob/", "/-/raw/")]
    base = url.split("?")[0].split("#")[0]
    urls = [url]
    if not re.search(r"\.(sh|bash)$", base):
        urls += [base.rstrip("/") + "/" + g for g in GUESSES]
        urls += [f"{parts.scheme}://{parts.netloc}/{g}" for g in GUESSES[:4]]
    return list(dict.fromkeys(urls))


def _get(url):
    try:
        body, res = http(url, timeout=12, limit=LIMIT, headers={"User-Agent": "curl/8.0", "Accept": "*/*"})
        return body, res.headers.get("Content-Type", ""), res.url
    except (OSError, ValueError):
        return None


def find_uninstaller(url, final, body):
    """Busca un uninstall.sh junto al instalador, o una opción --uninstall dentro de él."""
    text = body.decode("utf-8", "replace")
    links = []
    for base in dict.fromkeys((url, final)):
        name = urlparse(base).path.rsplit("/", 1)[-1]
        if "install" in name:
            links.append(urljoin(base, name.replace("install", "uninstall", 1)))
        links.append(urljoin(base, "uninstall.sh"))
    links += re.findall(r"https://[^\s\"'$`)<>]+uninstall[^\s\"'$`)<>]*", text)
    for link in list(dict.fromkeys(links))[:6]:
        got = _get(link)
        # Hay servidores que responden lo mismo a cualquier dirección: ese no vale.
        if got and got[0] != body and looks_like_script(got[0], got[1]) and re.search(rb"\brm\b|uninstall|remove", got[0], re.I):
            return {"kind": "script", "url": link, "text": got[0].decode("utf-8", "replace"),
                    "shell": looks_like_script(got[0], got[1])}
    if match := re.search(r"^[^#\n]*(?<![\w-])(--uninstall|--remove)\)", text, re.M):
        return {"kind": "flag", "flag": match[1]}
    return {}


def inspect(text):
    """Descarga y revisa sin ejecutar nada."""
    plan = parse(text)
    if "raw" in plan:
        name = re.search(r"https?://(?:www\.)?([\w.-]+)", plan["raw"])
        return {**plan, "name": name[1] if name else _("Comando"), "script": "", "command": plan["raw"], "tried": [],
                "uninstall": {}, "insecure": "http://" in plan["raw"], "url": ""}
    urls = [plan["url"]] if plan["shell"] else candidates(plan["url"])
    tried = []
    for url in urls:
        tried.append(url)
        got = _get(url)
        shell = looks_like_script(got[0], got[1]) if got else ""
        if not shell:
            continue
        body, _type, final = got
        run = plan["shell"] or shell
        command = f"curl -fsSL {shlex.quote(url)} | " + ("sudo " if plan["sudo"] else "") + "".join(
            f"{k}={shlex.quote(v)} " for k, v in plan["env"].items()) + run + (
            " -s -- " + shlex.join(plan["args"]) if plan["args"] else "")
        return {**plan, "url": url, "shell": run, "script": body.decode("utf-8", "replace"), "command": command,
                "name": _name(url), "tried": tried, "uninstall": find_uninstaller(url, final, body),
                "insecure": final.startswith("http://") or url.startswith("http://")}
    raise ValueError(_("No encontré un instalador en ese link. Probé %1 direcciones. Copia el comando completo que indica la "
                       "página del programa.", len(tried)))


def _name(url):
    parts = urlparse(url)
    path = [p for p in parts.path.split("/") if p]
    if parts.hostname == "raw.githubusercontent.com" and len(path) > 1:
        return path[1]
    labels = [p for p in parts.hostname.split(".") if p not in ("www", "get", "install", "sh", "raw", "cdn", "dl", "download")]
    return labels[0] if labels else parts.hostname


def _snapshot():
    found = set()
    for folder in WATCH:
        try:
            found |= {str(p) for p in folder.iterdir()}
        except OSError:
            pass
    return found


def steps(info, registry, deps, done):
    """Ejecuta exactamente el texto que se mostró, no una segunda descarga."""
    before, folder = set(), DATA / "scripts" / slug(info["name"])

    def prepare(log):
        before.update(_snapshot())
        folder.mkdir(parents=True, exist_ok=True)
        if info["script"]:
            (folder / "install.sh").write_text(info["script"])
        if info["uninstall"].get("text"):
            (folder / "uninstall.sh").write_text(info["uninstall"]["text"])
            log(_("Guardé el desinstalador para usarlo más adelante."))

    if info["script"]:
        argv = [info["shell"], str(folder / "install.sh"), *info["args"]]
        argv = ["sudo", *(f"{k}={v}" for k, v in info["env"].items()), *argv] if info["sudo"] else argv
        run = Step(_("Ejecutar el instalador de %1", info["name"]), argv, env={} if info["sudo"] else info["env"])
    else:
        run = Step(_("Ejecutar"), ["bash", "-c", info["raw"]])

    def finish(log):
        time.sleep(0.2)
        # Pistas para quien quiera limpiar a mano; no se borran solas.
        traces = sorted(p for p in _snapshot() - before if str(CACHE.parent) not in p and str(DATA) not in p)
        kind = info["uninstall"].get("kind", "")
        done(registry.add(kind="script", name=info["name"], title=info["name"], icon="", summary="Instalado con un script web",
                          command=info["command"], desktop="", run="", files=[], traces=traces[:40], shell=info.get("shell", ""),
                          uninstall={"kind": kind, "flag": info["uninstall"].get("flag", ""), "folder": str(folder),
                                     "shell": info["uninstall"].get("shell", "bash")}))
    need = deps.need("curl") if "curl" in (info.get("raw") or info["script"]) else []
    return [*need, Step(_("Preparar"), func=prepare), run, Step(_("Anotar la instalación"), func=finish)]


def remove_steps(entry, registry):
    how = entry.get("uninstall", {})
    folder = Path(how.get("folder") or "/nada")
    drop = Step(_("Quitar de la lista"), func=lambda log: registry.drop(entry["id"]))
    if how.get("kind") == "script":
        return [Step(_("Quitar %1", entry["name"]), [how["shell"], str(folder / "uninstall.sh")]), drop]
    if how.get("kind") == "flag":
        return [Step(_("Quitar %1", entry["name"]), [entry["shell"] or "bash", str(folder / "install.sh"), how["flag"]]), drop]
    return [drop]
