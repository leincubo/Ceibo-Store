"""Prueba el actualizador sin publicar nada: tools/update_demo.py [small|full|damaged|broken]

Instala la versión de dist/ en un HOME falso (.sandbox/demo-…), crea una versión siguiente inventada y la ofrece
desde un servidor de este equipo que hace de GitHub. Tu Ceibo instalada y tus ajustes no se tocan.

  small     actualización pequeña, sin Python ni Qt (por defecto)
  full      descarga completa
  damaged   la descarga llega alterada: debe avisar y no cambiar nada
  broken    la versión nueva no abre: debe avisar y no cambiar nada
"""
import hashlib, http.server, json, os, re, shutil, subprocess, sys, tarfile, tempfile, threading
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
VERSION = re.search(r'"([\d.]+)"', (ROOT / "ceibo/__init__.py").read_text())[1]
NEXT = ".".join([*VERSION.split(".")[:-1], str(int(VERSION.split(".")[-1]) + 1)])


def release(source, folder, version, small=True, broken=False, damaged=False, prerelease=True):
    """Empaqueta «source» como si fuera otra versión y devuelve su ficha, igual a la de GitHub."""
    ident = (source / "runtime.id").read_text().strip()
    name = f"CeiboStore-{version}-update-{ident}.tar.gz" if small else f"CeiboStore-{version}-x86_64.tar.gz"
    top, extra = f"CeiboStore-{version}-x86_64", {"python", "licencias"} if small else set()
    with tempfile.TemporaryDirectory(dir=folder) as tmp, tarfile.open(folder / name, "w:gz", compresslevel=1) as tar:
        init = Path(tmp) / "init"
        init.write_text((source / "ceibo/__init__.py").read_text().replace(f'"{VERSION}"', f'"{version}"') + ("import no_existe\n" if broken else ""))
        for item in sorted(source.iterdir()):
            if item.name not in extra:
                tar.add(item, f"{top}/{item.name}", filter=lambda t: None if t.name.endswith("/ceibo/__init__.py") or "__pycache__" in t.name else t)
        tar.add(init, f"{top}/ceibo/__init__.py")
    file = folder / name
    digest = "sha256:" + hashlib.sha256(file.read_bytes()).hexdigest()
    if damaged:
        with open(file, "r+b") as out:
            out.seek(file.stat().st_size // 2)
            out.write(b"ceibo")
    return {"draft": False, "prerelease": prerelease, "html_url": "https://github.com/leincubo/Ceibo-Store/releases",
            "assets": [{"name": name, "size": file.stat().st_size, "digest": digest, "state": "uploaded", "browser_download_url": name}]}


def serve(folder, releases):
    """Servidor en este equipo: en / la lista de versiones, y al lado los archivos."""
    class Handler(http.server.SimpleHTTPRequestHandler):
        def __init__(self, *args):
            super().__init__(*args, directory=str(folder))

        def do_GET(self):
            if self.path != "/":
                return super().do_GET()
            base = f"http://127.0.0.1:{self.server.server_port}/"
            body = json.dumps([{**r, "assets": [{**a, "browser_download_url": base + a["browser_download_url"]} for a in r["assets"]]} for r in releases]).encode()
            self.send_response(200)
            self.send_header("Content-Length", str(len(body)))
            self.end_headers()
            self.wfile.write(body)

        def log_message(self, *args):
            pass
    server = http.server.ThreadingHTTPServer(("127.0.0.1", 0), Handler)
    threading.Thread(target=server.serve_forever, daemon=True).start()
    return server, f"http://127.0.0.1:{server.server_port}/"


def fake_env(home, url):
    env = {k: v for k, v in os.environ.items() if k not in ("XDG_CONFIG_HOME", "XDG_DATA_HOME", "XDG_CACHE_HOME", "CEIBO_UPDATE_TEST")}
    return {**env, "HOME": str(home), "CEIBO_UPDATE_TEST": url}


def main():
    mode = sys.argv[1] if len(sys.argv) > 1 else "small"
    if mode not in ("small", "full", "damaged", "broken"):
        sys.exit(__doc__)
    source = ROOT / f"dist/CeiboStore-{VERSION}-x86_64"
    if not source.is_dir():
        sys.exit(f"Falta {source}. Créala con: .venv/bin/python tools/package.py")
    folder = Path(tempfile.mkdtemp(prefix="demo-", dir=ROOT / ".sandbox"))
    try:
        home, files = folder / "home", folder / "files"
        home.mkdir(), files.mkdir()
        print(f"Preparando {VERSION} instalada y {NEXT} de mentira…", flush=True)
        server, url = serve(files, [release(source, files, NEXT, mode != "full", mode == "broken", mode == "damaged")])
        env = fake_env(home, url)
        subprocess.run([source / "install.sh"], env=env, check=True, stdout=subprocess.DEVNULL)
        print("Abierta. Ve a Ajustes. Al terminar, cierra la ventana y pulsa Intro aquí.", flush=True)
        subprocess.Popen([home / ".local/bin/ceibo-store"], env=env, stderr=subprocess.DEVNULL)
        input()
        server.shutdown()
        now = subprocess.run([home / ".local/bin/ceibo-store", "--version"], env=env, capture_output=True, text=True).stdout.strip()
        print("Versión que quedó instalada en la prueba:", now)
    finally:
        shutil.rmtree(folder, ignore_errors=True)


if __name__ == "__main__":
    main()
