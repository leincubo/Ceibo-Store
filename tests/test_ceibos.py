"""Archivo maestro de CeibOS: lectura, permisos, y paleta igual a la de la interfaz."""
import os, re, unittest
from pathlib import Path
import util
from ceibo.core import ceibos, i18n

FULL = "CEIBOS_LANG=ja\nCEIBOS_SYSTEM_THEME=on\nCEIBOS_THEME=catppuccin\nCEIBOS_CATPPUCCIN_FLAVOR=latte\nCEIBOS_CATPPUCCIN_ACCENT=teal\n"


class Master(unittest.TestCase):
    def setUp(self):
        self.old = ceibos.FILE, ceibos.OWNER
        ceibos.FILE, ceibos.OWNER = util.FAKE / "system.conf", os.getuid()
        self.write(FULL)

    def tearDown(self):
        ceibos.FILE, ceibos.OWNER = self.old

    def write(self, text, mode=0o644):
        ceibos.FILE.write_bytes(text if isinstance(text, bytes) else text.encode())
        ceibos.FILE.chmod(mode)

    def test_values(self):
        self.assertEqual(ceibos.theme(), {"theme": "catppuccin", "flavor": "latte", "accent": "teal"})
        self.assertEqual(i18n.detect(), ("ja", "distro"))
        self.write("# nota\n\nCEIBOS_LANG = 'es_AR.UTF-8'\r\nCEIBOS_SYSTEM_THEME=\"ON\"\nCEIBOS_THEME=OLED\nsin igual\nOTRA=1\n")
        self.assertEqual((i18n.from_distro(), ceibos.theme()["theme"]), ("es", "oled"))

    def test_wrong_values(self):
        for text in ("", "CEIBOS_THEME=dark\n", FULL.replace("=on", "=off"), FULL.replace("=on", "=1"), FULL.replace("=catppuccin", "=rojo"), b"\xff\xfe\x00"):
            self.write(text)
            self.assertEqual(ceibos.theme(), {}, text)
        self.write(FULL.replace("latte", "x").replace("teal", "y").replace("=ja", "=klingon"))
        self.assertEqual(ceibos.theme(), {"theme": "catppuccin", "flavor": "mocha", "accent": "mauve"})
        self.assertNotEqual(i18n.detect()[1], "distro")
        ceibos.FILE.unlink()
        self.assertEqual(ceibos.read(), {})

    def test_only_root(self):
        for mode in (0o664, 0o646, 0o666):
            self.write(FULL, mode)
            self.assertEqual(ceibos.read(), {}, oct(mode))
        self.write(FULL)
        ceibos.OWNER = os.getuid() + 1              # de otra persona
        self.assertEqual(ceibos.read(), {})
        for name in ("CEIBOS_THEME", "CEIBOS_SYSTEM_THEME", "CEIBOS_LANG"):     # las de entorno no cuentan
            os.environ[name] = "on"
        self.assertEqual((ceibos.theme(), ceibos.language()), ({}, ""))
        for name in ("CEIBOS_THEME", "CEIBOS_SYSTEM_THEME", "CEIBOS_LANG"):
            del os.environ[name]

    def test_before_the_old_ways(self):
        os.environ["CEIBO_LANG"] = "de"
        self.assertEqual(i18n.from_distro(), "ja")
        self.write(FULL.replace("=ja", "="))
        self.assertEqual(i18n.from_distro(), "de")
        del os.environ["CEIBO_LANG"]


class Palette(unittest.TestCase):
    def test_same_palette(self):
        text = (util.ROOT / "qml/Palettes.js").read_text()
        self.assertEqual(tuple(re.findall(r'"(\w+)"', re.search(r"accents = \[(.*?)\]", text)[1])), ceibos.ACCENTS)
        self.assertEqual(tuple(re.findall(r"^    (\w+): \{ name", text, re.M)), ceibos.FLAVORS)


if __name__ == "__main__":
    unittest.main()
