import io, os, shutil, subprocess, tarfile, threading, unittest
from http.server import BaseHTTPRequestHandler, HTTPServer
from pathlib import Path
from util import FAKE, NoDeps, run_steps
from ceibo.core.store import Registry
from ceibo.core.system import HOME, LOCAL_BIN, OPT
from ceibo.installers import appimage, archive, common, script

assert HOME == FAKE
PNG = bytes.fromhex("89504e470d0a1a0a0000000d4948445200000040000000400806000000aa6971de") + b"\0" * 30
MAIN = 'int puts(const char*); int main(void){ puts("hola ceibo"); return 0; }\n'


def compile_c(target):
    src = FAKE / "m.c"
    src.write_text(MAIN)
    subprocess.run(["cc", str(src), "-o", str(target)], check=True)


def tar(path, files, mode="w:gz"):
    with tarfile.open(path, mode) as out:
        for name, (data, perm) in files.items():
            info = tarfile.TarInfo(name)
            info.size, info.mode = len(data), perm
            out.addfile(info, io.BytesIO(data))
    return path


class Base(unittest.TestCase):
    def setUp(self):
        self.reg, self.entries = Registry(), []
        self.box = FAKE / "descargas"
        shutil.rmtree(self.box, True)
        self.box.mkdir()

    def run_ok(self, steps, **kw):
        r = run_steps(steps, **kw)
        self.assertEqual(r["state"], "done", r["text"][-1500:])
        return r

    def remove(self, entry):
        common.uninstall(entry, print if os.environ.get("V") else lambda t: None)
        self.reg.drop(entry["id"])
        for file in [*entry["files"], *entry.get("dirs", [])]:
            self.assertFalse(os.path.lexists(file), file)


class AppImages(Base):
    def make(self, name="Mi_App-1.2-x86_64.AppImage"):
        root = self.box / "raiz"
        root.mkdir()
        (root / "miapp.desktop").write_text("[Desktop Entry]\nName=Mi App\nName[es]=Mi Aplicación\nExec=miapp --no-sandbox %F\nIcon=miapp\nCategories=Office;\n[Desktop Action x]\nExec=mal\n")
        (root / "miapp.png").write_bytes(PNG)
        os.symlink("miapp.png", root / ".DirIcon")
        subprocess.run(["mksquashfs", str(root), str(self.box / "fs"), "-quiet", "-no-progress"], check=True, capture_output=True)
        compile_c(self.box / "rt")
        head = bytearray((self.box / "rt").read_bytes())
        size = appimage.elf_size(self.box / "rt")
        self.assertLessEqual(size, len(head) + 64)
        head[8:11] = b"AI\x02"
        file = self.box / name
        file.write_bytes(bytes(head[:size]) + (self.box / "fs").read_bytes())
        return file

    def test_full_cycle(self):
        file = self.make()
        info = appimage.inspect(file)
        self.assertEqual(info["name"], "Mi_App")
        self.run_ok(appimage.steps(info, self.reg, NoDeps(), self.entries.append))
        entry, target = self.entries[0], FAKE / "Applications/Mi_App-1.2-x86_64.AppImage"
        self.assertFalse(file.exists())
        self.assertTrue(os.access(target, os.X_OK))
        text = Path(entry["desktop"]).read_text()
        self.assertEqual(Path(entry["desktop"]).parent, FAKE / ".local/share/applications")
        self.assertIn(f'Exec="{target}" --no-sandbox %F', text)
        self.assertIn("Name[es]=Mi Aplicación", text)
        self.assertNotIn("mal", text)
        self.assertTrue(Path(entry["icon"]).read_bytes().startswith(b"\x89PNG"))
        copy = common.add_shortcut(entry["desktop"])
        self.assertEqual(copy.parent, FAKE / "Desktop")
        self.reg.update(entry["id"], files=[*entry["files"], str(copy)])
        self.remove(self.reg.get(entry["id"]))

    def test_never_overwrites_foreign_file(self):
        file = self.make("Otra-2.0.AppImage")
        (FAKE / "Applications").mkdir(exist_ok=True)
        other = FAKE / "Applications/Otra-2.0.AppImage"
        other.write_text("ajeno")
        r = run_steps(appimage.steps(appimage.inspect(file), self.reg, NoDeps(), self.entries.append))
        self.assertEqual(r["state"], "error")
        self.assertEqual(other.read_text(), "ajeno")
        self.assertTrue(file.exists())
        other.unlink()

    def test_rejects_other_files(self):
        (self.box / "x.AppImage").write_text("no soy")
        with self.assertRaises(ValueError):
            appimage.inspect(self.box / "x.AppImage")


class Archives(Base):
    def program(self):
        compile_c(self.box / "bin")
        return {"foo-1.0/bin/foo": ((self.box / "bin").read_bytes(), 0o755), "foo-1.0/foo.png": (PNG, 0o644),
                "foo-1.0/install.sh": (b"#!/bin/sh\nexit 9\n", 0o755)}

    def test_program_cycle_and_upgrade(self):
        for version in ("1.0", "1.1"):
            info = archive.inspect(tar(self.box / f"foo-{version}-linux-x86_64.tar.gz", self.program()))
            self.assertEqual((info["name"], info["programs"], info["build"]), ("foo", ["bin/foo"], ""))
            self.run_ok(archive.program_steps(info, "bin/foo", self.reg, self.entries.append))
            self.assertFalse(Path(info["work"]).exists())
        self.assertEqual(len(self.reg.all()), 1)
        self.assertEqual(subprocess.check_output([str(LOCAL_BIN / "foo")]), b"hola ceibo\n")
        self.remove(self.entries[-1])

    def test_nested_and_all_formats(self):
        plain = tar(self.box / "foo.tar", self.program(), "w")
        subprocess.run(["gzip", "-k", plain], check=True)
        subprocess.run(["zstd", "-q", f"{plain}.gz"], check=True)
        subprocess.run(["zstd", "-q", plain], check=True)
        subprocess.run(["xz", "-k", plain], check=True)
        subprocess.run(["bzip2", "-k", plain], check=True)
        for ext in ("", ".gz", ".gz.zst", ".zst", ".xz", ".bz2"):
            info = archive.inspect(f"{plain}{ext}")
            self.assertEqual((ext, info["programs"]), (ext, ["bin/foo"]))
            archive.discard(info)

    def test_path_traversal_blocked(self):
        with self.assertRaises(ValueError):
            archive.inspect(tar(self.box / "malo.tar.gz", {"../../fuera": (b"x", 0o644)}))
        self.assertFalse((FAKE / "fuera").exists())

    def test_cmake(self):
        info = archive.inspect(tar(self.box / "holac-2.0.tar.gz", {
            "holac-2.0/CMakeLists.txt": (b"cmake_minimum_required(VERSION 3.10)\nproject(holac C)\nadd_executable(holac m.c)\ninstall(TARGETS holac DESTINATION bin)\n", 0o644),
            "holac-2.0/m.c": (MAIN.encode(), 0o644)}))
        self.assertEqual(info["build"], "cmake")
        self.run_ok(archive.source_steps(info, "-DX=1", self.reg, NoDeps(), self.entries.append))
        self.assertEqual(subprocess.check_output([str(LOCAL_BIN / "holac")]), b"hola ceibo\n")
        self.remove(self.entries[0])

    def test_autotools_from_configure_ac(self):
        info = archive.inspect(tar(self.box / "holaa-1.0.tar.gz", {
            "holaa-1.0/configure.ac": (b"AC_INIT([holaa],[1.0])\nAM_INIT_AUTOMAKE([foreign])\nAC_PROG_CC\nAC_CONFIG_FILES([Makefile])\nAC_OUTPUT\n", 0o644),
            "holaa-1.0/Makefile.am": (b"bin_PROGRAMS = holaa\nholaa_SOURCES = m.c\n", 0o644), "holaa-1.0/m.c": (MAIN.encode(), 0o644)}))
        self.assertEqual(info["build"], "autotools")
        self.run_ok(archive.source_steps(info, "", self.reg, NoDeps(), self.entries.append))
        self.assertTrue((OPT / "holaa/bin/holaa").exists())
        self.remove(self.entries[0])

    def test_foreign_folder_is_kept(self):
        (OPT / "foo").mkdir(parents=True)
        (OPT / "foo/mio").write_text("x")
        info = archive.inspect(tar(self.box / "foo-1.0.tar.gz", self.program()))
        self.assertEqual(run_steps(archive.program_steps(info, "bin/foo", self.reg, print))["state"], "error")
        self.assertTrue((OPT / "foo/mio").exists())
        shutil.rmtree(OPT / "foo")

    def test_wrong_distro_package(self):
        (self.box / "x_1.0_amd64.deb").write_bytes(b"!<arch>\n")
        self.assertTrue(archive.inspect(self.box / "x_1.0_amd64.deb", "pacman")["blocked"])
        self.assertFalse(archive.inspect(self.box / "x_1.0_amd64.deb", "apt")["blocked"])


FILES = {"/app/install.sh": '#!/usr/bin/env bash\nmkdir -p ~/.local/bin\nread -p "Nombre: " n\necho "arg=$1 var=$V n=$n"\ntouch ~/.local/bin/deweb\n',
         "/app/uninstall.sh": "#!/bin/sh\nrm -f ~/.local/bin/deweb\necho borrado\n", "/solo": "#!/bin/sh\necho solo\n",
         "/flag/install.sh": '#!/bin/sh\ncase "$1" in\n  --uninstall) echo fuera ;;\nesac\n', "/": "<!DOCTYPE html><html></html>"}


class Handler(BaseHTTPRequestHandler):
    def do_GET(self):
        body = FILES.get(self.path)
        self.send_response(200 if body else 404)
        self.send_header("Content-Type", "text/plain")
        self.end_headers()
        self.wfile.write((body or "no").encode())

    def log_message(self, *a):
        pass


class Scripts(Base):
    @classmethod
    def setUpClass(cls):
        cls.server = HTTPServer(("127.0.0.1", 0), Handler)
        cls.url = f"http://127.0.0.1:{cls.server.server_port}"
        threading.Thread(target=cls.server.serve_forever, daemon=True).start()

    def test_parse_forms(self):
        for text, want in {
            "ejemplo.com/x": ("https://ejemplo.com/x", "", [], False),
            "curl -fsSL https://a.io/i.sh | bash": ("https://a.io/i.sh", "bash", [], False),
            "$ curl https://a.io | sh": ("https://a.io", "sh", [], False),
            "curl --proto '=https' --tlsv1.2 -sSf https://sh.rustup.rs | sh": ("https://sh.rustup.rs", "sh", [], False),
            "curl -sSL https://a.io | sudo bash -s -- --yes -x 1": ("https://a.io", "bash", ["--yes", "-x", "1"], True),
            '/bin/bash -c "$(curl -fsSL https://a.io/i.sh)"': ("https://a.io/i.sh", "bash", [], False),
            'sh -c "$(curl -fsSL https://a.io/i.sh)" -- --all': ("https://a.io/i.sh", "sh", ["--all"], False),
            "bash <(curl -s https://a.io/i.sh) --v": ("https://a.io/i.sh", "bash", ["--v"], False),
            "wget -qO- https://a.io/i.sh | bash": ("https://a.io/i.sh", "bash", [], False),
        }.items():
            p = script.parse(text)
            self.assertEqual((p.get("url"), p.get("shell"), p.get("args"), p.get("sudo")), want, text)
        self.assertEqual(script.parse("curl https://a.io | V=1 bash")["env"], {"V": "1"})
        for text in ("curl https://a.io | bash; rm -rf x", "echo hola && ls", "curl https://a.io | bash && otra"):
            self.assertIn("raw", script.parse(text), text)

    def test_guess_run_uninstall(self):
        info = script.inspect(self.url + "/app")
        self.assertTrue(info["url"].endswith("/app/install.sh"))
        self.assertEqual(info["uninstall"]["kind"], "script")
        info.update(args=["uno"], env={"V": "2"}, name="deweb")
        r = self.run_ok(script.steps(info, self.reg, NoDeps(), self.entries.append), answers=["Ana"])
        self.assertIn("arg=uno var=2 n=Ana", r["text"])
        self.assertIn(str(LOCAL_BIN / "deweb"), self.entries[0]["traces"])
        self.run_ok(script.remove_steps(self.entries[0], self.reg))
        self.assertFalse((LOCAL_BIN / "deweb").exists())
        self.assertEqual(self.reg.all(), [])

    def test_no_uninstaller_and_flag(self):
        self.assertEqual(script.inspect(self.url + "/solo")["uninstall"], {})
        self.assertEqual(script.inspect(self.url + "/flag")["uninstall"], {"kind": "flag", "flag": "--uninstall"})

    def test_html_is_an_error(self):
        with self.assertRaises(ValueError):
            script.inspect(self.url + "/nada/aqui")


if __name__ == "__main__":
    unittest.main()
