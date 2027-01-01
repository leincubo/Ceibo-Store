import io, tempfile, unittest
from pathlib import Path
import util  # noqa: F401
from ceibo.backends.base import Pkg
from ceibo.backends.langs import parse_sdkman
from ceibo.backends.native import Emerge, Eopkg, parse_emerge
from ceibo.core.catalog import Catalog, clean_html, parse_dep11, parse_xml
from ceibo.core.system import System

XML = b"""<components origin="d"><component type="desktop-application"><id>org.x.Foo.desktop</id><name>Foo</name>
<name xml:lang="es">Fu</name><summary>S</summary><pkgname>foo</pkgname><description><p>Hi &lt;b&gt;</p><p xml:lang="es">Hola</p></description>
<categories><category>Game</category><category>Qt</category></categories><url type="homepage">https://foo.org</url><icon type="cached" width="64">foo.png</icon></component><component type="font"><id>f</id><name>F</name></component></components>"""
YML = b"""---
File: DEP-11
Origin: d
MediaBaseUrl: https://m.org/pool
---
Type: desktop-application
ID: org.x.Foo
Package: foo
Name: {C: Foo, es: Fu}
Summary: {C: S}
Categories: [Game, Qt]
Description: {C: '<p>Hi <a href="x">l</a><script>bad</script></p>'}
Icon: {remote: [{url: o/foo.png, width: 128}]}
"""


def comp(cid, name, home="", pkg="", icon="x.png", cats=()):
    return {"id": cid, "name": name, "summary": "s", "desc": "", "dev": "", "home": home, "license": "", "cats": list(cats), "words": "",
            "shots": [], "icons": [[128, "cached", icon]], "pkg": pkg, "origin": "o"}


class Parse(unittest.TestCase):
    def test_xml(self):
        rows = parse_xml(io.BytesIO(XML), "es")
        self.assertEqual(len(rows), 1)
        self.assertEqual((rows[0]["name"], rows[0]["desc"], rows[0]["home"]), ("Fu", "<p>Hola</p>", "https://foo.org"))
        self.assertEqual(rows[0]["cats"], ["Game", "Qt"])
        self.assertEqual(parse_xml(io.BytesIO(XML), "fr")[0]["desc"], "<p>Hi &lt;b&gt;</p>")

    def test_description_repeated_per_language(self):
        body = (b'<components><component type="desktop"><id>a</id><name>A</name><description xml:lang="ab"><p>mal</p></description>'
                b'<description><p>base</p></description><description xml:lang="es"><p>bien</p></description></component></components>')
        self.assertEqual(parse_xml(io.BytesIO(body), "es")[0]["desc"], "<p>bien</p>")
        self.assertEqual(parse_xml(io.BytesIO(body), "fr")[0]["desc"], "<p>base</p>")

    def test_language_variants(self):
        body = b'''<components><component type="desktop"><id>a.b.C</id><name>Files</name><name xml:lang="pt_BR">Arquivos</name>
            <name xml:lang="pt">Ficheiros</name><name xml:lang="zh_TW">TW</name><summary>s</summary></component></components>'''
        names = {code: parse_xml(io.BytesIO(body), code)[0]["name"] for code in ("pt", "zh", "de")}
        self.assertEqual(names, {"pt": "Arquivos", "zh": "Files", "de": "Files"})

    def test_reload_keeps_what_backends_added(self):
        from ceibo.core import catalog as module
        real, module.flathub_file = module.flathub_file, lambda: None
        try:
            c = Catalog()
            c.add_pkg("aur", Pkg("raro-git", "1", "x"))
            c.load("", {}, "de")
            self.assertIn("aur:raro-git", c.apps)
        finally:
            module.flathub_file = real

    def test_dep11(self):
        row = parse_dep11(io.BytesIO(YML), "es")[0]
        self.assertEqual((row["name"], row["pkg"], row["icons"][0][2]), ("Fu", "foo", "https://m.org/pool/o/foo.png"))
        self.assertEqual(row["cats"], ["Game", "Qt"])
        self.assertNotIn("<script", row["desc"])
        self.assertNotIn("<a", row["desc"])

    def test_clean_html(self):
        self.assertEqual(clean_html("<p>a</p><img src=x><ul><li>b</li></ul>"), "<p>a</p><ul><li>b</li></ul>")
        self.assertNotIn("<img", clean_html("&lt;img src=x&gt;"))

    def test_sdkman(self):
        text = "-" * 80 + "\nGradle (8.1)      https://gradle.org\n\nBuild tool.\n\n     $ sdk install gradle\n" + "-" * 80
        self.assertEqual([(p.name, p.version, p.summary) for p in parse_sdkman(text)], [("gradle", "8.1", "Build tool.")])


class Merge(unittest.TestCase):
    def setUp(self):
        self.c = Catalog()
        for row in (comp("org.mozilla.firefox", "Firefox", "https://www.mozilla.org"), comp("com.visualstudio.code", "Visual Studio Code"),
                    comp("a.b.Clocks", "Clocks", "https://one.org"), comp("c.d.Clocks", "Clocks", "https://two.org"), comp("x.y.Editor", "Editor", "https://e.org")):
            self.c._add_flathub(row)

    def test_variants_join(self):
        for name in ("firefox", "firefox-bin", "firefox-esr"):
            self.assertEqual(self.c.match("aur", name), "org.mozilla.firefox", name)
        self.assertEqual(self.c.match("aur", "visual-studio-code-bin"), "com.visualstudio.code")
        self.assertEqual(self.c.match("emerge", "www-client/firefox"), "org.mozilla.firefox")

    def test_doubtful_stay_apart(self):
        self.assertIsNone(self.c.match("pacman", "clocks"))
        self.assertEqual(self.c.match("pacman", "clocks", home="https://two.org"), "c.d.clocks")
        self.assertIsNone(self.c.match("pacman", "editor", home="https://otra.org"))
        self.assertIsNone(self.c.match("pacman", "firefox-i18n-es-ar"))

    def test_one_result_several_origins(self):
        self.c._add_distro(comp("firefox.desktop", "Firefox", pkg="firefox"), "pacman", Path("/"))
        self.c.add_pkg("aur", Pkg("firefox-bin", "1", "x"))
        self.c.add_pkg("snap", Pkg("firefox", "2", "y", "", {"title": "Firefox", "icon": "https://i/x.png"}))
        found = [k for k in self.c.search("firefox") if self.c.apps[k]["app"]]
        self.assertEqual(found, ["org.mozilla.firefox"])
        self.assertEqual(set(self.c.apps[found[0]]["origins"]), {"flatpak", "pacman", "aur", "snap"})
        self.assertIn("flathub", self.c.apps[found[0]]["icons"][0])

    def test_opensuse_firefox(self):
        """openSUSE usa otro ID, otro nombre y otro paquete; además ofrece la edición ESR aparte."""
        self.c._add_distro(comp("firefox", "Firefox Web Browser", "https://www.mozilla.org/", "MozillaFirefox"), "zypper", Path("/"))
        self.c._add_distro(comp("firefox-esr", "Firefox Web Browser", "https://www.mozilla.org/", "firefox-esr"), "zypper", Path("/"))
        app = self.c.apps["org.mozilla.firefox"]
        self.assertEqual(app["origins"]["zypper"]["pkg"], "MozillaFirefox")
        self.assertEqual(self.c.match("zypper", "MozillaFirefox"), "org.mozilla.firefox")
        self.assertNotIn("firefox", self.c.apps)
        self.assertTrue(self.c.apps["firefox-esr"]["apart"])
        self.assertEqual(self.c.apps["firefox-esr"]["name"], "Firefox Web Browser ESR")

    def test_installed_wins_without_distro_data(self):
        """Sin fichas de la distro: MozillaFirefox instalado no queda tapado por firefox-esr."""
        app = self.c.apps["org.mozilla.firefox"]
        self.c.add_pkg("zypper", Pkg("firefox-esr", "1", "x"))
        self.c.set_installed("zypper", {"MozillaFirefox": "162", "MozillaFirefox-branding-openSUSE": "68"})
        self.assertEqual(app["origins"]["zypper"]["pkg"], "MozillaFirefox")
        self.c.add_pkg("zypper", Pkg("firefox-esr", "1", "x"))
        self.assertEqual(app["origins"]["zypper"]["pkg"], "MozillaFirefox")
        self.c.set_installed("zypper", {"firefox-esr": "140"})
        self.assertEqual(app["origins"]["zypper"]["pkg"], "firefox-esr")

    def test_same_web_is_not_enough(self):
        self.c._add_distro(comp("org.mozilla.vpn", "Mozilla VPN", "https://www.mozilla.org/", "mozillavpn"), "zypper", Path("/"))
        self.assertIn("org.mozilla.vpn", self.c.apps)

    def test_package_with_helpers(self):
        for cid, name in (("ptbatcher", "Hugin Batch"), ("hugin", "Hugin")):
            self.c._add_distro(comp(cid, name, "https://hugin.org", "hugin"), "zypper", Path("/"))
        self.assertEqual(self.c.match("zypper", "hugin"), "hugin")

    def test_most_voted_variant_wins(self):
        for name, votes in (("code-git", 16), ("visual-studio-code-bin", 1500), ("code-stable", 3)):
            self.c.add_pkg("aur", Pkg(name, "1", "x", "AUR", {"votes": votes}))
        self.assertEqual(self.c.apps["com.visualstudio.code"]["origins"]["aur"]["pkg"], "visual-studio-code-bin")
        self.assertIn("aur:code-git", self.c.apps)

    def test_categories(self):
        self.c._add_flathub(comp("g.a.Zeta", "Zeta", cats=["Game"]))
        self.c._add_flathub(comp("g.a.Alfa", "Alfa", cats=["Game", "Education"]))
        self.c._add_distro(comp("g.a.Zeta", "Zeta", pkg="zeta", cats=["Game"]), "pacman", Path("/"))
        self.c._add_distro(comp("x.y.Editor", "Editor", pkg="editor", cats=["Utility"]), "pacman", Path("/"))
        self.c.add_pkg("aur", Pkg("raro-git", "1", "x"))
        self.assertEqual(self.c.category("juegos"), ["g.a.zeta", "g.a.alfa"])      # la que está en más orígenes, primero
        self.assertEqual(self.c.category("educacion"), ["g.a.alfa"])
        self.assertEqual(self.c.category("utilidades"), ["x.y.editor"])             # Flathub no la traía; la distro sí
        self.assertEqual(self.c.category("inventada"), [])

    def test_unknown_is_technical(self):
        key = self.c.add_pkg("pacman", Pkg("libfoo", "1", "lib"))
        self.assertFalse(self.c.apps[key]["app"])


class FileBackends(unittest.TestCase):
    """Gentoo y Solus: sin imagen para probar, se comprueba la lectura con archivos de ejemplo."""
    def test_gentoo(self):
        with tempfile.TemporaryDirectory() as tmp:
            cache = Path(tmp, "var/db/repos/gentoo/metadata/md5-cache/www-client")
            cache.mkdir(parents=True)
            for v in ("9.0", "10.0-r1", "9999"):
                (cache / f"firefox-{v}").write_text(f"DESCRIPTION=Web {v}\nEAPI=8\n")
            Path(tmp, "var/db/pkg/www-client/firefox-9.0").mkdir(parents=True)
            b = Emerge(System(), root=tmp)
            self.assertEqual(b.fetch_names(), {"www-client/firefox": ["10.0-r1", "gentoo", "Web 10.0-r1"]})
            self.assertEqual(b.installed(), {"www-client/firefox": "9.0"})
        text = "[ebuild     U  ] www-client/firefox-10.0-r1 [9.0] USE=x\n[ebuild  N     ] dev-libs/foo-1.0\n"
        self.assertEqual(parse_emerge(text), [("www-client/firefox", "9.0", "10.0-r1")])

    def test_solus(self):
        with tempfile.TemporaryDirectory() as tmp:
            Path(tmp, "var/lib/eopkg/package/gtk-4-4.12.1-33").mkdir(parents=True)
            self.assertEqual(Eopkg(System(), root=tmp).installed(), {"gtk-4": "4.12.1"})


if __name__ == "__main__":
    unittest.main()
