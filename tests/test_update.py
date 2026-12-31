"""Actualizador de Ceibo con la versión de dist/ instalada en un HOME falso y un servidor de este equipo como GitHub.

Uso: tests/test_update.py [rules|failures|chain|legacy|system|ui]   (sin nada: todo)
"""
import hashlib, json, os, shutil, subprocess, sys, tarfile, time, unittest
from pathlib import Path
import util
sys.path.insert(0, str(util.ROOT / "tools"))
from update_demo import VERSION, fake_env, release, serve
from ceibo.core import update

SOURCE = util.ROOT / f"dist/CeiboStore-{VERSION}-x86_64"


def next_version(n):
    head, last = VERSION.rsplit(".", 1)
    return f"{head}.{int(last) + n}"


def item(name, digest="sha256:" + "0" * 64, **extra):
    return {"draft": False, "prerelease": True, "html_url": "p", "assets": [{"name": name, "size": 5, "digest": digest, "state": "uploaded", "browser_download_url": name}], **extra}


class Rules(unittest.TestCase):
    A, B = "a" * 12, "b" * 12

    def pick(self, *releases, current="0.3.2", runtime=A, arch="x86_64"):
        found = update.choose(releases, current, runtime, arch)
        return found and (found["version"], found["url"])

    def test_highest_number_wins(self):
        files = [f"CeiboStore-{v}-x86_64.tar.gz" for v in ("0.3.9", "0.3.10", "0.3.3")]
        self.assertEqual(self.pick(*map(item, files)), ("0.3.10", files[1]))

    def test_never_goes_down_or_repeats(self):
        self.assertIsNone(self.pick(item("CeiboStore-0.3.1-x86_64.tar.gz"), item("CeiboStore-0.3.2-x86_64.tar.gz")))

    def test_ignores_what_does_not_belong(self):
        self.assertIsNone(self.pick(item("CeiboStore-0.4.0-x86_64.AppImage"), item("CeiboStore-0.4.0-aarch64.tar.gz"),
                                    item("CeiboStore-0.4.0-x86_64.tar.gz", draft=True), item("otra-9.9.9-x86_64.tar.gz")))

    def test_small_only_with_the_same_runtime(self):
        full, small = "CeiboStore-0.3.3-x86_64.tar.gz", f"CeiboStore-0.3.3-update-{self.B}.tar.gz"
        both = {**item(full), "assets": item(full)["assets"] + item(small)["assets"]}
        self.assertEqual(self.pick(both), ("0.3.3", full))
        self.assertEqual(self.pick(both, runtime=self.B), ("0.3.3", small))
        self.assertEqual(self.pick(both, runtime=""), ("0.3.3", small))         # Python de la distro
        self.assertIsNone(self.pick(item(small)))

    def test_stable_replaces_prereleases(self):
        beta, stable = item("CeiboStore-0.9.0-x86_64.tar.gz"), item("CeiboStore-1.0.0-x86_64.tar.gz", prerelease=False)
        canary = item("CeiboStore-1.1.0-x86_64.tar.gz")
        self.assertEqual(self.pick(beta)[0], "0.9.0")
        self.assertEqual(self.pick(beta, stable, canary)[0], "1.0.0")
        self.assertEqual(self.pick(beta, canary)[0], "0.9.0")

    def test_today_on_github(self):
        now = item("CeiboStore-0.3.0-x86_64.tar.gz", tag_name="pre-release")
        self.assertIsNone(self.pick(now))
        self.assertEqual(self.pick(now, current="0.2.1")[0], "0.3.0")


class Installed(unittest.TestCase):
    """Base: instala dist/ en su propio HOME."""
    before = None

    def setUp(self):
        self.assertTrue(SOURCE.is_dir(), "falta tools/package.py")
        self.top = util.FAKE / self.id().rsplit(".", 1)[1]
        self.home, self.files = self.top / "home", self.top / "files"
        self.home.mkdir(parents=True), self.files.mkdir()
        self.root = self.home / ".local/share/ceibo-store"
        self.releases = []
        self.server, url = serve(self.files, self.releases)
        self.env = {**fake_env(self.home, url), "PATH": "/usr/bin:/bin", "QT_QPA_PLATFORM": "offscreen"}
        if self.before:
            self.before()
        self.sh(SOURCE / "install.sh")

    def tearDown(self):
        self.server.shutdown()

    def sh(self, *argv):
        run = subprocess.run(list(map(str, argv)), env=self.env, capture_output=True, text=True, timeout=100)
        self.assertEqual(run.returncode, 0, run.stdout + run.stderr)
        return run.stdout.strip()

    def version(self):
        return self.sh(self.home / ".local/bin/ceibo-store", "--version")

    def drive(self, code, version=None):
        """Ejecuta código con el Python y el Ceibo instalados."""
        here = self.root / "versions" / version if version else (self.root / "current").resolve()
        python = here / "python/bin/python3"
        text = f"import sys; sys.path.insert(0, {str(here)!r})\nfrom ceibo.core import update as u\n" + code
        run = subprocess.run([str(python) if python.exists() else "python3", "-s", "-c", text], env=self.env, cwd=here, capture_output=True, text=True, timeout=100)
        return (run.stdout + run.stderr).strip()

    def tree(self):
        return sorted(p.name for p in (self.root / "versions").iterdir()), sorted(p.name for p in (self.root / "runtime").iterdir())

    INSTALL = "f = u.find(True)\ntry: u.install(f); print('bien', f['version'], f['runtime'] != '')\nexcept Exception as e: print(type(e).__name__, e)"


class Failures(Installed):
    def test_failures(self):
        clean, new = self.tree(), next_version(1)

        def same(result, text):
            self.assertIn(text, result)
            self.assertEqual((self.version(), self.tree()), (VERSION, clean), text)
            self.assertFalse((self.root / "previous").is_symlink())
        good = release(SOURCE, self.files, new)
        file = self.files / good["assets"][0]["name"]
        self.releases[:] = [good]
        whole = file.read_bytes()
        file.write_bytes(whole[:len(whole) // 2])
        same(self.drive(self.INSTALL), "La descarga se cortó")
        file.write_bytes(whole + b"x")
        same(self.drive(self.INSTALL), "llegó dañada")
        self.releases[:] = [release(SOURCE, self.files, new, damaged=True)]
        same(self.drive(self.INSTALL), "llegó dañada")
        self.releases[:] = [release(SOURCE, self.files, new, broken=True)]
        same(self.drive(self.INSTALL), "no pudo abrirse")
        self.releases[:] = [release(SOURCE, self.files, new)]
        same(self.drive("import shutil, collections\nu.shutil.disk_usage = lambda p: collections.namedtuple('d', 'free')(1000)\n" + self.INSTALL), "No queda espacio")
        same(self.drive("f = u.find(True)\ntry: u.install(f, canceled=lambda: True)\nexcept u.Canceled: print('cancelada')"), "cancelada")
        same(self.drive("import fcntl\nl = open(u.DATA / 'update.lock', 'w'); fcntl.flock(l, fcntl.LOCK_EX)\n" + self.INSTALL), "se está actualizando")
        same(self.drive("f = u.find(True); f['url'] = 'https://example.com/x.tar.gz'\ntry: u.install(f)\nexcept ValueError as e: print(e)"), "llegó dañada")
        # un paquete que intenta escribir fuera de su carpeta
        evil = self.files / file.name
        with tarfile.open(evil, "w:gz") as tar:
            info = tarfile.TarInfo("../../../fuera"); tar.addfile(info)
        asset = self.releases[0]["assets"][0]
        asset.update(size=evil.stat().st_size, digest="sha256:" + hashlib.sha256(evil.read_bytes()).hexdigest())
        same(self.drive(self.INSTALL), "llegó dañada")
        self.assertFalse(list(self.home.rglob("fuera")))
        # sin conexión
        self.server.shutdown(); self.server.server_close()
        same(self.drive("try: u.find(True)\nexcept OSError as e: print('sin conexión')"), "sin conexión")


class Chain(Installed):
    def test_chain(self):
        v1, v2, v3 = map(next_version, (1, 2, 3))
        ident = (SOURCE / "runtime.id").read_text().strip()
        window = subprocess.Popen([str(self.home / ".local/bin/ceibo-store")], env=self.env, stdout=subprocess.DEVNULL, stderr=subprocess.PIPE, text=True)
        time.sleep(4)
        self.releases[:] = [release(SOURCE, self.files, v1)]
        self.assertEqual(self.drive(self.INSTALL), f"bien {v1} True")           # pequeña, con la app abierta
        self.assertIsNone(window.poll())
        self.assertEqual(Path(os.readlink(f"/proc/{window.pid}/cwd")).name, VERSION)
        window.terminate(); self.assertNotIn("Error", window.communicate()[1].replace("TypeError", ""))
        self.assertEqual((self.version(), self.tree()), (v1, ([VERSION, v1], [ident])))
        # completa con el mismo Python: no se duplica, y se va la versión que ya no hace falta
        self.releases[:] = [release(SOURCE, self.files, v2, small=False)]
        self.assertEqual(self.drive(self.INSTALL), f"bien {v2} False")
        self.assertEqual((self.version(), self.tree()), (v2, ([v1, v2], [ident])))
        # volver y avanzar sin descargar otra vez
        self.assertEqual(self.drive("u.back(); print('volvió')"), "volvió")
        self.assertEqual(self.version(), v1)
        for file in self.files.iterdir(): file.unlink()
        self.assertEqual(self.drive(self.INSTALL), f"bien {v2} False")
        self.assertEqual(self.version(), v2)
        # rescate desde la terminal
        self.assertEqual(self.sh(self.home / ".local/bin/ceibo-store", "--previous", "--version"), v1)
        self.assertEqual(self.version(), v1)
        self.assertEqual(self.sh(self.home / ".local/bin/ceibo-store", "--previous", "--version"), v2)
        # cambia el Python incluido: conviven mientras la anterior lo use
        other = self.top / "otra"
        shutil.copytree(SOURCE, other, symlinks=True)
        (other / "runtime.id").write_text("c" * 12 + "\n")
        self.releases[:] = [release(other, self.files, v3), release(other, self.files, v3, small=False)]
        self.assertEqual(self.drive(self.INSTALL), f"bien {v3} False")
        self.assertEqual((self.version(), self.tree()), (v3, ([v2, v3], sorted([ident, "c" * 12]))))
        # reinstalar a mano la misma versión no rompe nada
        self.sh(SOURCE / "install.sh")
        self.assertEqual(self.version(), VERSION)


class Legacy(Installed):
    """Quien viene de la 0.3.1, con la carpeta «app» y la app abierta."""
    def before(self):
        self.sh(util.ROOT / "dist/CeiboStore-0.3.1-x86_64/install.sh")
        (self.home / ".config/ceibo-store").mkdir(parents=True)
        (self.home / ".config/ceibo-store/config.json").write_text(json.dumps({"style": "win", "theme": "oled"}))
        (self.root / "registry.json").write_text('[{"id": "x"}]')
        self.window = subprocess.Popen([str(self.home / ".local/bin/ceibo-store")], env=self.env, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        time.sleep(4)

    def test_legacy(self):
        self.assertIsNone(self.window.poll()); self.window.terminate(); self.window.wait()
        self.assertEqual(self.version(), VERSION)
        self.assertTrue((self.root / "app/ceibo-store").exists())
        self.assertIn("/current/ceibo-store", (self.home / ".local/share/applications/ceibo-store.desktop").read_text())
        self.assertEqual((self.root / "registry.json").read_text(), '[{"id": "x"}]')
        self.assertEqual(self.drive("from ceibo.core.store import Settings; s = Settings(); print(s['style'], s['theme'], s['autoupdate'], u.kind())"), "win oled True own")


class SystemPython(Installed):
    """Sin Python incluido, como al instalar desde el código."""
    def setUp(self):
        self.real, full = SOURCE, globals()["SOURCE"]
        light = util.FAKE / "sin-python"
        shutil.copytree(full, light, ignore=lambda d, names: {"python", "runtime.id"} & set(names) if d == str(full) else set())
        globals()["SOURCE"] = light
        try:
            super().setUp()
        finally:
            globals()["SOURCE"] = self.real

    def test_system(self):
        self.assertTrue((self.root / "venv/bin/python").exists())
        self.releases[:] = [release(SOURCE, self.files, next_version(1))]
        code = self.INSTALL
        here = (self.root / "current").resolve()
        run = subprocess.run([str(here / ".venv/bin/python"), "-s", "-c", f"import sys; sys.path.insert(0, {str(here)!r})\nfrom ceibo.core import update as u\n" + code], env=self.env, cwd=here, capture_output=True, text=True, timeout=100)
        self.assertEqual((run.stdout + run.stderr).strip(), f"bien {next_version(1)} True")
        self.assertEqual(self.version(), next_version(1))
        self.assertFalse((self.root / "runtime").exists())


class Window(Installed):
    def test_window(self):
        """Clics reales en Ajustes de la versión instalada, hasta reiniciar en la nueva."""
        self.releases[:] = [release(SOURCE, self.files, next_version(1))]
        script = (util.ROOT / "tests/update_window.py").read_text()
        out = self.drive(script.replace("@SHOTS@", str(util.ROOT / ".sandbox/shots")).replace("@NEW@", next_version(1)).replace("@OLD@", VERSION))
        print(out)
        self.assertNotIn("FALLA", out); self.assertIn("ok    fin", out)
        self.assertEqual(self.version(), VERSION)            # la última acción fue volver a la anterior


if __name__ == "__main__":
    names = {"rules": "Rules", "failures": "Failures", "chain": "Chain", "legacy": "Legacy", "system": "SystemPython", "ui": "Window"}
    unittest.main(argv=[sys.argv[0], *(names[a] for a in sys.argv[1:])] if len(sys.argv) > 1 else None)
