#!/bin/bash
# Dentro de Arch aislado, sin paru: Ceibo debe instalarlo y luego instalar un paquete del AUR.
set -e
# El sandbox anida espacios de nombres: pacman no puede aplicar ahí su propio aislamiento ni medir espacio.
sed -i 's/^#\?DisableSandbox.*/DisableSandbox/; s/^CheckSpace/#CheckSpace/' /etc/pacman.conf; grep -q ^DisableSandbox /etc/pacman.conf || sed -i '/^\[options\]/a DisableSandbox' /etc/pacman.conf
pacman-key --init >/dev/null 2>&1; pacman-key --populate >/dev/null 2>&1
pacman -Syu --noconfirm --needed python sudo >/dev/null 2>&1
id ana >/dev/null 2>&1 || useradd -m ana
echo 'ana ALL=(ALL) NOPASSWD: ALL' > /etc/sudoers.d/ana
cat > /tmp/aur.py <<'P'
import os, subprocess, sys
sys.path.insert(0, "/ceibo")
from ceibo.core.store import Settings
from ceibo.core.sources import Sources
from ceibo.core.steps import group
from ceibo.core.system import which
s = Sources(Settings()); aur = s.items["aur"]
print("nativo:", s.native.id, "| paru antes:", which("paru"), "| AUR activo por defecto:", s.enabled(aur))
def run(steps):
    for st in group(steps):
        r = subprocess.run(st.argv, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, stdin=subprocess.DEVNULL)
        print("  ", r.returncode, st.title)
        if r.returncode: print(r.stdout.decode(errors="replace")[-1500:]); sys.exit(1)
run([*aur.prepare(s.deps), *aur.install("downgrade")])
print("paru después:", which("paru"), "| instalado:", aur.installed().get("downgrade"), "| updates:", aur.updates())
run(aur.remove("downgrade")); print("quitado:", "downgrade" not in aur.installed())
P
exec su ana -c 'env HOME=/home/ana PATH=/usr/bin python3 /tmp/aur.py'
