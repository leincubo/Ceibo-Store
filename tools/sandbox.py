#!/usr/bin/env python3
"""Distros reales y aisladas para probar Ceibo Store sin tocar el equipo.

  tools/sandbox.py get debian [fedora ...]   descarga y extrae en .sandbox/
  tools/sandbox.py run debian -- comando     ejecuta dentro (root falso, sin root real)
  tools/sandbox.py clean [debian ...]        borra las distros descargadas

Usa espacios de nombres de usuario (unshare); solo escribe dentro de .sandbox/.
El proyecto se monta en /ceibo en modo solo lectura.
"""
import concurrent.futures as cf, hashlib, json, os, shlex, subprocess, sys, urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
BOX = ROOT / ".sandbox"
BASE = "https://images.linuxcontainers.org/"
ARCH = {"x86_64": "amd64", "aarch64": "arm64"}.get(os.uname().machine, "amd64")
IMAGES = {
    "debian": "debian:trixie", "fedora": "fedora:44", "opensuse": "opensuse:tumbleweed",
    "alpine": "alpine:3.25", "void": "voidlinux:current", "arch": "archlinux:current",
}
NS = ["unshare", "--user", "--map-root-user", "--map-auto", "--mount", "--pid", "--fork", "--kill-child"]


def fetch(url):
    req = urllib.request.Request(url, headers={"User-Agent": "generic-client/1.0"})
    return urllib.request.urlopen(req, timeout=60)


def get(name, index):
    dest = BOX / name
    if (dest / ".listo").exists():
        return f"{name}: ya estaba"
    versions = index[f"{IMAGES[name]}:{ARCH}:default"]["versions"]
    item = versions[max(versions)]["items"]["root.tar.xz"]
    tar = BOX / f"{name}.tar.xz"
    digest = hashlib.sha256()
    with fetch(BASE + item["path"]) as src, open(tar, "wb") as out:
        while chunk := src.read(1 << 20):
            digest.update(chunk)
            out.write(chunk)
    if digest.hexdigest() != item["sha256"]:
        tar.unlink()
        return f"{name}: ERROR, la suma SHA-256 no coincide"
    dest.mkdir(exist_ok=True)
    subprocess.run(NS + ["tar", "-xJf", str(tar), "-C", str(dest), "--exclude=./dev/*", "--exclude=dev/*"], check=True)
    subprocess.run(NS + ["touch", str(dest / ".listo")], check=True)
    tar.unlink()
    return f"{name}: listo"


def run(name, cmd):
    root = shlex.quote(str(BOX / name))
    script = f"""set -e
mount --rbind {root} {root}
mkdir -p {root}/proc {root}/dev {root}/tmp {root}/ceibo
mount -t proc proc {root}/proc
mount -t tmpfs -o mode=755 tmpfs {root}/dev
chmod 1777 {root}/tmp; mkdir -p {root}/dev/pts {root}/dev/shm
for d in null zero full random urandom tty; do touch {root}/dev/$d; mount --bind /dev/$d {root}/dev/$d; done
mount -t devpts devpts {root}/dev/pts -o newinstance,ptmxmode=0666 && ln -s pts/ptmx {root}/dev/ptmx
ln -s /proc/self/fd {root}/dev/fd
mount --bind {shlex.quote(str(ROOT))} {root}/ceibo && mount -o remount,bind,ro {root}/ceibo
rm -f {root}/etc/resolv.conf; cat /etc/resolv.conf > {root}/etc/resolv.conf
exec chroot {root} /usr/bin/env -i HOME=/root TERM=xterm-256color LANG=C.UTF-8 PATH=/usr/local/sbin:/usr/local/bin:/usr/sbin:/usr/bin:/sbin:/bin PYTHONDONTWRITEBYTECODE=1 {shlex.join(cmd)}
"""
    return subprocess.run(NS + ["sh", "-c", script]).returncode


def main():
    if len(sys.argv) < 2 or sys.argv[1] not in ("get", "run", "clean"):
        sys.exit(__doc__)
    BOX.mkdir(exist_ok=True)
    action, args = sys.argv[1], sys.argv[2:]
    if action == "run":
        sys.exit(run(args[0], args[2:] if args[1:2] == ["--"] else args[1:]))
    names = args or list(IMAGES)
    if bad := [n for n in names if n not in IMAGES]:
        sys.exit(f"No conozco: {', '.join(bad)}. Opciones: {', '.join(IMAGES)}")
    if action == "clean":
        for name in names:
            subprocess.run(NS + ["rm", "-rf", "--one-file-system", str(BOX / name)], check=True)
        return
    index = json.load(fetch(BASE + "streams/v1/images.json"))["products"]
    with cf.ThreadPoolExecutor() as pool:
        for msg in pool.map(lambda n: get(n, index), names):
            print(msg, flush=True)


if __name__ == "__main__":
    main()
