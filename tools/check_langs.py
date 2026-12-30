"""Dentro de una distro aislada: instala el gestor del lenguaje si falta, un programa, y lo quita."""
import os, subprocess, sys, time
sys.path.insert(0, "/ceibo")
from ceibo.backends.deps import Deps
from ceibo.backends.langs import LANGS
from ceibo.backends.native import NATIVE
from ceibo.core.steps import group
from ceibo.core.system import System, full_path
PKG = {"python": "cowsay", "rust": "hyfetch-none", "node": "cowsay", "go": "rsc.io/quote/v3/none", "ruby": "lolcat", "php": "psr/log", "lua": "say", "java": "jbang"}
PKG.update(rust="hexyl", go="golang.org/x/example/hello")
system = System()
native = next(b(system) for b in NATIVE if system.is_like(*b.distros))
deps, fails = Deps(system, native), 0
subprocess.run(native.refresh()[0].argv, capture_output=True)
def run(steps):
    for s in group(steps):
        r = subprocess.run(s.argv, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, stdin=subprocess.DEVNULL, env={**os.environ, "PATH": full_path(), **s.env}, cwd="/root")
        if r.returncode:
            print("   FALLO", s.shown()[:200], r.stdout.decode(errors="replace")[-700:]); return False
    return True
for lid in sys.argv[1:]:
    lang, t = next(x for x in LANGS if x.id == lid), time.time()
    name, had = PKG[lid], lang.available()
    try:
        found = [p.name for p in lang.search(name.split("/")[-1] if lid == "go" else name)]
        a = run([*lang.prepare(deps), *lang.install(name)]); have = lang.installed(); latest = lang.latest(name) if name in have else None
        b = name in have and run(lang.remove(name)) and name not in lang.installed()
    except Exception as e:
        print(f"   FALLA {lid}: {type(e).__name__} {e}"); fails += 1; continue
    ok = bool(found) and a and b; fails += not ok
    print(f"   {'ok   ' if ok else 'FALLA'} {lang.language}: ya estaba={had} encontrados={len(found)} instalado={have.get(name)} última={latest} quitado={b} {time.time()-t:.0f}s")
sys.exit(bool(fails))
