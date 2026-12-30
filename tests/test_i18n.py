"""Traducciones completas, textos sin traducir y detección del idioma."""
import ast, json, os, re, unittest
from pathlib import Path
import util
from ceibo.core import i18n

FILES = {p.stem: json.loads(p.read_text()) for p in (util.ROOT / "ceibo/i18n").glob("*.json")}
KEYS = set(FILES["en"])


class Texts(unittest.TestCase):
    def test_every_language_is_complete(self):
        self.assertEqual(set(FILES) | {"es"}, set(i18n.CODES))
        for code, table in FILES.items():
            self.assertEqual(set(table), KEYS, code)
            for key, text in table.items():
                self.assertTrue(text.strip(), (code, key))
                self.assertEqual(sorted(re.findall(r"%\d", key)), sorted(re.findall(r"%\d", text)), (code, key))

    def test_flags_exist(self):
        for _, _, flag in i18n.LANGUAGES:
            self.assertTrue((util.ROOT / f"data/flags/{flag}.svg").exists(), flag)

    def test_code_and_translations_match(self):
        used, strings = set(), set()
        for file in (util.ROOT / "ceibo").rglob("*.py"):
            for node in ast.walk(ast.parse(file.read_text())):
                if isinstance(node, ast.Constant) and isinstance(node.value, str):
                    strings.add(node.value)
                if isinstance(node, ast.Call) and getattr(node.func, "id", getattr(node.func, "attr", "")) == "_" and node.args:
                    for sub in ast.walk(node.args[0]):
                        if isinstance(sub, ast.Constant) and isinstance(sub.value, str) and isinstance(node.args[0], (ast.Constant, ast.IfExp)):
                            used.add(sub.value)
        for file in (util.ROOT / "qml").glob("*.qml"):
            text = file.read_text()
            used |= set(re.findall(r'Theme\.t\("([^"]*)"', text))
            loose = re.sub(r"//.*", "", re.sub(r'Theme\.t\("[^"]*"', "", text))
            for value in re.findall(r'"([^"\n]*)"', loose):
                self.assertNotRegex(value, r"[áéíóúñ¿«]|[a-z]{3,} [a-z]{2,} [a-z]{2,}", f"{file.name}: sin traducir")
        self.assertEqual(used - KEYS, set(), "se usan sin traducción")
        self.assertEqual(KEYS - used - strings, set(), "traducciones que nadie usa")


class Detect(unittest.TestCase):
    NAMES = ("CEIBO_LANG", "CEIBO_ETC", "XDG_CURRENT_DESKTOP", "LANGUAGE", "LC_ALL", "LC_MESSAGES", "LANG")

    def setUp(self):
        self.old = {n: os.environ.pop(n, None) for n in self.NAMES}
        self.etc = util.FAKE / "etc"
        self.etc.mkdir(exist_ok=True)
        (self.etc / "language").unlink(missing_ok=True)
        os.environ.update(CEIBO_ETC=str(self.etc), LANG="fr_FR.UTF-8")
        self.kde = i18n.HOME / ".config/plasma-localerc"
        self.kde.parent.mkdir(exist_ok=True)
        self.kde.unlink(missing_ok=True)
        i18n._gnome.clear()

    def tearDown(self):
        for name, value in self.old.items():
            os.environ.pop(name, None)
            if value is not None:
                os.environ[name] = value

    def test_normalize(self):
        for text, code in {"es_AR.UTF-8": "es", "pt-BR": "pt", "no": "nb", "nn_NO": "nb", "zh_TW": "zh", "C.UTF-8": "", "ar_EG.UTF-8": "ar", "tr": "", "": ""}.items():
            self.assertEqual(i18n.normalize(text), code, text)

    def test_order(self):
        self.assertEqual(i18n.detect(), ("", ""))                       # sin distro ni escritorio: se pregunta
        os.environ["XDG_CURRENT_DESKTOP"] = "KDE"
        self.assertEqual(i18n.detect(), ("fr", "KDE"))                  # KDE sin elección propia: la de la sesión
        self.kde.write_text("[Formats]\nLANG=es_AR.UTF-8\n\n[Translations]\nLANGUAGE=tr:de:en_US\n")
        self.assertEqual(i18n.detect(), ("de", "KDE"))
        (self.etc / "language").write_text("ja\n")
        self.assertEqual(i18n.detect(), ("ja", "distro"))               # la distro manda sobre el escritorio
        os.environ["CEIBO_LANG"] = "pl_PL.UTF-8"
        self.assertEqual(i18n.detect(), ("pl", "distro"))
        os.environ["CEIBO_LANG"] = "tr"                                 # idioma que no existe: se ignora
        self.assertEqual(i18n.detect(), ("ja", "distro"))

    def test_gnome(self):
        os.environ["XDG_CURRENT_DESKTOP"] = "ubuntu:GNOME"
        real, i18n.out = i18n.out, lambda *a: "(<'sv_SE.UTF-8'>,)\n"
        try:
            self.assertEqual(i18n.detect(), ("sv", "GNOME"))
            i18n.out = lambda *a: "(<''>,)\n"
            self.assertEqual(i18n.detect(slow=False), ("sv", "GNOME"))  # sin consultar otra vez
            self.assertEqual(i18n.detect(), ("fr", "GNOME"))
        finally:
            i18n.out = real

    def test_choose(self):
        self.assertEqual(i18n.choose([None, "pt", "pt_BR"], "pt"), "pt_BR")
        self.assertEqual(i18n.choose([None, "es_AR"], "es"), "es_AR")
        self.assertEqual(i18n.choose([None, "zh_TW"], "zh"), None)
        self.assertEqual(i18n.choose([None, "no"], "nb"), "no")
        self.assertEqual(i18n.choose(["C", "en"], "ko"), None)

    def test_values(self):
        i18n.use("de")
        self.assertEqual(i18n._("Instalar %1 con %2", "a%2", "npm"), "a%2 mit npm installieren")
        i18n.use("es")
        self.assertEqual(i18n.tr(("Programas de %1", "npm")), "Programas de npm")


if __name__ == "__main__":
    unittest.main()
