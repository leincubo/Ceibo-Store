"""Un trabajo es una lista de pasos: comandos visibles o funciones propias."""
import shlex
from dataclasses import dataclass, field
from typing import Callable, Optional

from .system import elevate


@dataclass
class Step:
    title: str
    argv: list = field(default_factory=list)
    root: bool = False
    cwd: Optional[str] = None
    env: dict = field(default_factory=dict)
    func: Optional[Callable] = None     # func(log): se ejecuta en un hilo
    optional: bool = False              # si falla, se sigue

    def shown(self):
        """Comando tal como se le muestra a la persona."""
        return shlex.join(self.argv) if self.argv else self.title


def sh(title, script, *args, **kw):
    return Step(title, ["bash", "-c", script, "ceibo", *args], **kw)


def group(steps):
    """Une pasos de administrador seguidos para pedir la contraseña una sola vez."""
    result = []
    for step in steps:
        if step.root and step.argv and result and result[-1][0].root:
            result[-1].append(step)
        else:
            result.append([step])
    merged = []
    for block in result:
        first = block[0]
        if not first.root:
            merged.append(first)
            continue
        if len(block) == 1 and not first.env and not first.optional:
            argv = first.argv
        else:
            lines = ["set -e"]
            for s in block:
                cmd = shlex.join([*(["env", *(f"{k}={v}" for k, v in s.env.items())] if s.env else []), *s.argv])
                lines.append(cmd + (" || true" if s.optional else ""))
            argv = ["sh", "-c", "\n".join(lines)]
        merged.append(Step(block[-1].title if len(block) == 1 else " · ".join(dict.fromkeys(s.title for s in block)),
                           elevate(argv), root=True))
    return merged
