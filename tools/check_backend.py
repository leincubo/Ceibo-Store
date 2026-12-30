"""Se ejecuta DENTRO de una distro aislada: prueba el gestor propio de punta a punta."""
import os, subprocess, sys, time
sys.path.insert(0, "/ceibo")
from ceibo.backends.native import NATIVE
from ceibo.backends.deps import Deps, SPECIAL
from ceibo.core.steps import group
from ceibo.core.system import System

if not os.path.exists("/.dockerenv") and not os.path.isdir("/ceibo"):
    sys.exit("Esto solo se ejecuta dentro del entorno aislado.")
PKG = sys.argv[1] if len(sys.argv) > 1 else "hello"
system = System()
backend = next(b(system) for b in NATIVE if system.is_like(*b.distros) and b(system).available())
print(f"[{system.name}] gestor: {backend.id}")
fails = 0


def run(steps):
    for step in group(steps):
        res = subprocess.run(step.argv, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, env={**os.environ, **step.env})
        if res.returncode and not step.optional:
            print("   FALLO", step.shown(), "\n", res.stdout.decode(errors="replace")[-900:])
            return False
    return True


def check(name, ok, detail=""):
    global fails
    fails += not ok
    print(f"   {'ok   ' if ok else 'FALLA'} {name} {detail}")


t = time.time()
if backend.id in ("apt", "zypper", "apk", "xbps", "pacman"):
    check("refrescar", run(backend.refresh()))
names = backend.names()
check("lista", len(names) > 3000, f"{len(names)} paquetes, ejemplo {next(iter(names.items()), None)}")
found = backend.search("firefox")
check("buscar firefox", bool(found), str([(p.name, p.version, p.summary[:30]) for p in found[:3]]))
check("lookup", bool(backend.lookup(["no-existe-x", "vlc", "htop"])), str(backend.lookup(["no-existe-x", "vlc", "htop"])))
have = backend.installed()
check("instalados", len(have) > 10, f"{len(have)}")
check(f"instalar {PKG}", run(backend.install(PKG)) and PKG in backend.installed(), backend.installed().get(PKG, ""))
ups = backend.updates()
check("actualizaciones (consulta)", True, f"{len(ups)} {ups[:2]}")
if ups:
    name = min(ups, key=lambda u: len(u[0]))[0]
    check(f"actualizar solo {name}", run(backend.update(name)) and name not in [u[0] for u in backend.updates()])
check(f"quitar {PKG}", run(backend.remove(PKG)) and PKG not in backend.installed())
deps = Deps(system, backend)
missing = [f"{need}→{p}" for need in [*SPECIAL, "pipx", "flatpak", "zstd"] if need != "base-devel" for p in deps.packages(need) if p not in names]
check("nombres de dependencias", not missing, str(missing))
print(f"   {time.time()-t:.0f}s, fallas: {fails}")
sys.exit(bool(fails))
