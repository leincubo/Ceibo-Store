"""Distro, rutas, comandos y permisos. Nada de aquí modifica el sistema."""
import gzip
import json
import os
import platform
import re
import shutil
import ssl
import subprocess
import urllib.error
import urllib.parse
import urllib.request
from pathlib import Path

HOME = Path(os.path.expanduser("~"))


def _xdg(var, default):
    value = os.environ.get(var, "")
    return (Path(value) if value.startswith("/") else HOME / default) / "ceibo-store"


CONFIG = _xdg("XDG_CONFIG_HOME", ".config")
DATA = _xdg("XDG_DATA_HOME", ".local/share")
CACHE = _xdg("XDG_CACHE_HOME", ".cache")
USER_SHARE = DATA.parent
LOCAL_BIN = HOME / ".local/bin"
OPT = HOME / ".local/opt/ceibo"
ARCH = platform.machine()
MUSL = bool(list(Path("/lib").glob("ld-musl-*")))

# Las herramientas instaladas por el usuario no siempre están en el PATH gráfico.
EXTRA_PATH = [LOCAL_BIN, HOME / ".cargo/bin", HOME / "go/bin", HOME / ".config/composer/vendor/bin",
              HOME / ".luarocks/bin", Path("/usr/local/bin"), Path("/usr/bin"), Path("/bin"),
              Path("/usr/sbin"), Path("/sbin"), Path("/snap/bin"), Path("/bedrock/bin")]


def full_path():
    parts = os.environ.get("PATH", "").split(":")
    return ":".join(dict.fromkeys([p for p in parts if p] + [str(p) for p in EXTRA_PATH]))


def which(cmd):
    return shutil.which(cmd, path=full_path())


def out(argv, timeout=60, env=None):
    """Salida de un comando de consulta. Si falla o no existe devuelve lo que haya."""
    environ = {**os.environ, "PATH": full_path(), "LC_ALL": "C.UTF-8", "LANGUAGE": "C", "NO_COLOR": "1",
               **(env or {})}
    try:
        run = subprocess.run(argv, stdin=subprocess.DEVNULL, stdout=subprocess.PIPE, stderr=subprocess.DEVNULL,
                             timeout=timeout, env=environ)
    except (OSError, subprocess.TimeoutExpired):
        return ""
    return run.stdout.decode("utf-8", "replace")


def os_release(root="/"):
    data = {}
    try:
        text = (Path(root) / "etc/os-release").read_text(errors="replace")
    except OSError:
        return data
    for line in text.splitlines():
        key, sep, value = line.partition("=")
        if sep:
            data[key.strip()] = value.strip().strip("\"'")
    return data


class System:
    def __init__(self, root="/"):
        self.release = os_release(root)
        self.id = self.release.get("ID", "linux").lower()
        self.like = {self.id, *self.release.get("ID_LIKE", "").lower().split()}
        self.name = self.release.get("PRETTY_NAME") or self.release.get("NAME", "Linux")
        self.version = self.release.get("VERSION_ID", "")
        self.bedrock = Path("/bedrock/etc/bedrock-release").exists()
        self.immutable = Path("/run/ostree-booted").exists()

    def is_like(self, *names):
        return bool(self.like & set(names)) or any(self.id.startswith(n + "-") for n in names)

    def strata(self):
        """Estratos de Bedrock Linux disponibles: {nombre: ruta}."""
        if not self.bedrock:
            return {}
        names = out(["brl", "list"], 10).split()
        return {n: Path("/bedrock/strata") / n for n in names if n != "bedrock"}


def elevate(argv):
    """Antepone el método de elevación. La app nunca corre como root por sí misma."""
    if os.geteuid() == 0:
        return list(argv)
    for tool in ("pkexec", "sudo", "doas"):
        if path := which(tool):
            return [path, *argv]
    import shlex
    return ["su", "-c", shlex.join(argv)]


def desktop_dir():
    if path := out(["xdg-user-dir", "DESKTOP"], 5).strip():
        if Path(path) != HOME:
            return Path(path)
    return HOME / "Desktop"


# ---------- red ----------
UA = "CeiboStore/0.3"
CERTS = ("/etc/ssl/certs/ca-certificates.crt", "/etc/pki/tls/certs/ca-bundle.crt", "/etc/ssl/ca-bundle.pem", "/etc/ssl/cert.pem")
_tls = None


def tls():
    """Certificados del sistema: el Python portátil no sabe dónde los guarda cada distro."""
    global _tls
    if _tls is None:
        context = ssl.create_default_context()
        if file := next((c for c in CERTS if os.path.exists(c)), None):
            context.load_verify_locations(file)
        _tls = context
    return _tls


def http(url, timeout=15, data=None, headers=None, limit=80 << 20):
    if not url.startswith(("https://", "http://")):
        raise ValueError("http / https")
    head = {"User-Agent": UA, "Accept-Encoding": "gzip", **(headers or {})}
    if data is not None:
        data = json.dumps(data).encode()
        head["Content-Type"] = "application/json"
    with urllib.request.urlopen(urllib.request.Request(url, data, head), timeout=timeout, context=tls()) as res:
        body = res.read(limit + 1)
        if len(body) > limit:
            from .i18n import _
            raise ValueError(_("La descarga es demasiado grande"))
        if res.headers.get("Content-Encoding") == "gzip":
            body = gzip.decompress(body)
        return body, res


def get_json(url, **kw):
    return json.loads(http(url, **kw)[0])


def quote(text):
    return urllib.parse.quote(text, safe="")


def slug(text):
    return re.sub(r"[^a-z0-9._-]+", "-", text.lower()).strip("-._") or "programa"


def norm(text):
    """Forma comparable de un nombre: «Visual Studio Code» y «visual-studio-code» coinciden."""
    import unicodedata
    text = unicodedata.normalize("NFKD", text or "")
    return "".join(c for c in text.lower() if c.isalnum() or c == "+")


def write_json(path, data):
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_suffix(f".tmp{os.getpid()}")
    tmp.write_text(json.dumps(data, ensure_ascii=False, indent=1))
    tmp.replace(path)


def read_json(path, default):
    try:
        return json.loads(Path(path).read_text())
    except (OSError, ValueError):
        return default
