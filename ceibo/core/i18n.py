"""Idiomas de la interfaz.

Con el ajuste «system» (el inicial) el idioma sale, en este orden, de:
  1. la distro: CEIBOS_LANG en /etc/ceibos/system.conf (CeibOS), la variable de entorno CEIBO_LANG
     o el archivo /etc/ceibo-store/language (otras distros)
  2. el escritorio: KDE Plasma o GNOME
Si no aparece ninguno, la app muestra la pantalla para elegir. Un idioma elegido a mano manda
siempre y no cambia aunque cambie el del sistema.
"""
import configparser
import os
import re
from pathlib import Path

from . import ceibos
from .system import HOME, out, read_json

# código, nombre propio, bandera (data/flags)
LANGUAGES = [("es", "Español", "es"), ("en", "English", "gb"), ("pt", "Português", "br"), ("fr", "Français", "fr"),
             ("de", "Deutsch", "de"), ("it", "Italiano", "it"), ("pl", "Polski", "pl"), ("sv", "Svenska", "se"),
             ("nb", "Norsk", "no"), ("fi", "Suomi", "fi"), ("ru", "Русский", "ru"), ("ja", "日本語", "jp"),
             ("zh", "中文", "cn"), ("ko", "한국어", "kr"), ("hi", "हिन्दी", "in"), ("ar", "العربية", "ar")]
CODES = [code for code, _, _ in LANGUAGES]
# Variantes que usan las fichas AppStream, de la más a la menos precisa.
VARIANTS = {"nb": ["nb", "nb_no", "no", "no_no", "nn"], "zh": ["zh_cn", "zh_hans_cn", "zh_hans", "zh", "zh_sg"],
            "pt": ["pt_br", "pt", "pt_pt"], "en": ["en", "en_us", "en_gb"]}
FOLDER = Path(__file__).resolve().parent.parent / "i18n"
_state = {"code": "es", "strings": {}}
_gnome = {}         # última respuesta de AccountsService; se refresca aparte porque usa D-Bus


def distro_file():
    return Path(os.environ.get("CEIBO_ETC") or "/etc/ceibo-store") / "language"


def normalize(text):
    """«es_AR.UTF-8» → «es». Vacío si no está disponible."""
    code = re.split(r"[._@-]", (text or "").strip().lower())[0]
    code = {"no": "nb", "nn": "nb"}.get(code, code)
    return code if code in CODES else ""


def first(text):
    """Primer idioma disponible de una lista «es:en_US»."""
    return next((c for c in map(normalize, (text or "").split(":")) if c), "")


def from_distro():
    if code := first(ceibos.language()):
        return code
    if code := first(os.environ.get("CEIBO_LANG")):
        return code
    try:
        return first(distro_file().read_text().strip())
    except OSError:
        return ""


def desktop_name():
    names = os.environ.get("XDG_CURRENT_DESKTOP", "").upper().split(":")
    return "KDE" if "KDE" in names else "GNOME" if "GNOME" in names else ""


def from_kde():
    base = Path(os.environ.get("XDG_CONFIG_HOME") or HOME / ".config")
    config = configparser.RawConfigParser(strict=False)
    try:
        config.read(base / "plasma-localerc")
        translations = config.get("Translations", "LANGUAGE", fallback="")
        # Un idioma puesto en KDE que Ceibo no tiene no debe tapar los siguientes de su lista.
        return first(translations) or (first(config.get("Formats", "LANG", fallback="")) if not translations else "")
    except (configparser.Error, OSError, UnicodeDecodeError):
        return ""


def from_gnome():
    path = f"/org/freedesktop/Accounts/User{os.getuid()}"
    text = out(["gdbus", "call", "--system", "--dest", "org.freedesktop.Accounts", "--object-path", path, "--method",
                "org.freedesktop.DBus.Properties.Get", "org.freedesktop.Accounts.User", "Language"], 2)
    match = re.search(r"<'([^']+)'>", text)
    _gnome["code"] = first(match[1]) if match else ""
    return _gnome["code"]


def from_session():
    return first(os.environ.get("LANGUAGE")) or first(os.environ.get("LC_ALL") or os.environ.get("LC_MESSAGES")
                                                      or os.environ.get("LANG"))


def detect(slow=True):
    """(código, de dónde salió). ('', '') si hay que preguntar. slow=False usa lo último que dijo GNOME."""
    if code := from_distro():
        return code, "distro"
    desktop = desktop_name()
    if desktop == "KDE":
        code = from_kde() or from_session()
    elif desktop == "GNOME":
        code = (from_gnome() if slow or "code" not in _gnome else _gnome["code"]) or from_session()
    else:
        code = ""
    return (code, desktop) if code else ("", "")


def use(code):
    _state["code"] = code if code in CODES else "en"
    _state["strings"] = {} if _state["code"] == "es" else read_json(FOLDER / f"{_state['code']}.json", {})


def current():
    return _state["code"]


def strings():
    return _state["strings"]


def _(text, *args):
    text = _state["strings"].get(text, text)
    if args:
        text = re.sub(r"%([1-9])", lambda m: str(args[int(m[1]) - 1]) if int(m[1]) <= len(args) else m[0], text)
    return text


def tr(value):
    """Traduce «texto» o («texto con %1», valor)."""
    return _(*value) if isinstance(value, tuple) else _(value)


def variants(lang):
    return VARIANTS.get(lang, [lang])


def choose(codes, lang):
    """Cuál de los idiomas disponibles en una ficha usar; None es el texto original."""
    plain = {}
    for code in codes:
        if code:
            plain.setdefault(code.lower().replace("-", "_").split(".")[0], code)
    for want in variants(lang):
        if want in plain:
            return plain[want]
    # «es_AR» sirve para «es»; en chino no, porque mezclaría escrituras.
    return next((raw for low, raw in plain.items() if lang != "zh" and low.split("_")[0] == lang), None)
