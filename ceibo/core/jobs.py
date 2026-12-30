"""Cola de trabajos. Cada comando corre en una terminal real (PTY) emulada con pyte."""
import codecs
import fcntl
import html
import os
import pty
import re
import signal
import struct
import subprocess
import sys
import termios
import threading
import time
from pathlib import Path

import pyte
from PySide6.QtCore import Property, QObject, QSocketNotifier, Qt, QTimer, Signal, Slot

from .i18n import _
from .steps import group
from .system import ARCH, HOME, full_path

COLS, ROWS = 100, 28
READ_SYSCALL = {"x86_64": "0", "aarch64": "63", "riscv64": "63"}.get(ARCH)
# Da al proceso su propia sesión y terminal de control sin bifurcar Qt desde Python.
LAUNCH = ("import os,sys,fcntl,termios,signal;os.setsid();fcntl.ioctl(0,termios.TIOCSCTTY,0);"
          "signal.signal(signal.SIGPIPE,signal.SIG_DFL);os.execvp(sys.argv[1],sys.argv[1:])")
PERCENT = re.compile(r"(\d{1,3})(?:[.,]\d+)?\s?%")
COUNT = re.compile(r"[(\[]\s*(\d+)\s*/\s*(\d+)\s*[)\]]")
ASKS = re.compile(r"(\[[yYsSnN]/[yYsSnN](/[^\]]*)?\]|\([yYsS](es|i)?/[nN]o?\)|\?|[:>»#])\s*$")
COLORS = {"black": "#5c6370", "red": "#ff6b6b", "green": "#7ddf87", "brown": "#f2c96d", "blue": "#6cb6ff",
          "magenta": "#d79bff", "cyan": "#6fe0e0", "white": "#e8e8e8", "brightblack": "#8b929e",
          "brightred": "#ff8f8f", "brightgreen": "#a5f0ad", "brightyellow": "#ffe08f", "brightbrown": "#ffe08f",
          "brightblue": "#9acbff", "brightmagenta": "#e6bfff", "brightcyan": "#9ff0f0", "brightwhite": "#ffffff"}
HINTS = [
    (r"unable to lock database|Could not get lock|is locked by|dpkg frontend lock|System management is locked",
     "Otro gestor de paquetes está abierto. Espera a que termine y vuelve a intentarlo."),
    (r"\b404\b|failed retrieving file|failed to retrieve", "El paquete ya no está en esa versión en el servidor. "
     "Actualiza el sistema desde «Actualizaciones» y prueba otra vez."),
    (r"No space left on device|espacio en el dispositivo|not enough free disk space", "No queda espacio en el disco."),
    (r"Could not resolve host|Temporary failure (in name )?resol|Network is unreachable", "No hay conexión a Internet."),
    (r"Request dismissed|Not authorized|incorrect password attempts|Authentication fail",
     "No se dio permiso de administrador, así que no se hizo ningún cambio."),
    (r"no apps associated with package|No apps associated", "Ese paquete es una librería, no un programa."),
    (r"there is nothing to install.*binaries|no binaries are available", "Ese paquete es una librería, no un programa."),
    (r"is not a main package", "Ese paquete es una librería, no un programa."),
    (r"command not found|No such file or directory: ", "Falta un programa que este instalador necesita."),
]


class Job(QObject):
    changed = Signal()
    screenChanged = Signal()
    inputWanted = Signal()
    finished = Signal(bool)
    _funcDone = Signal(object)
    _funcLog = Signal(str)

    def __init__(self, title, steps, key="", icons=None, action="", on_done=None, parent=None, name=""):
        super().__init__(parent)
        self._title, self.raw_steps, self._key, self._name = title, list(steps), key, name or title
        self._icons, self._action, self.on_done = icons or [], action, on_done
        self.steps, self.index = [], -1
        self._state, self._progress, self._tail, self._error = "queued", -1.0, _("En cola…"), ""
        self._wants, self._password, self.alt = False, False, False
        self.screen = pyte.HistoryScreen(COLS, ROWS, history=2000, ratio=0.5)
        self.screen.set_mode(pyte.modes.LNM)
        self.stream = pyte.Stream(self.screen)
        self.decoder = codecs.getincrementaldecoder("utf-8")("replace")
        self.proc = self.master = self.notifier = None
        self.last_out = 0.0
        self.dirty = False
        self.recent = ""
        self.canceled = False
        self.timer = QTimer(self, interval=150, timeout=self._tick)
        self._funcDone.connect(self._func_done, Qt.QueuedConnection)
        self._funcLog.connect(self._feed, Qt.QueuedConnection)

    # ----- propiedades para la interfaz -----
    title = Property(str, lambda s: s._title, constant=True)
    name = Property(str, lambda s: s._name, constant=True)
    key = Property(str, lambda s: s._key, constant=True)
    icons = Property("QVariantList", lambda s: s._icons, constant=True)
    action = Property(str, lambda s: s._action, constant=True)
    state = Property(str, lambda s: s._state, notify=changed)
    progress = Property(float, lambda s: s._progress, notify=changed)
    tail = Property(str, lambda s: s._tail, notify=changed)
    error = Property(str, lambda s: s._error, notify=changed)
    wantsInput = Property(bool, lambda s: s._wants, notify=changed)
    wantsPassword = Property(bool, lambda s: s._password, notify=changed)
    active = Property(bool, lambda s: s._state in ("queued", "running"), notify=changed)

    def _step_text(self):
        if not self.steps or self.index < 0 or self.index >= len(self.steps):
            return ""
        title = self.steps[self.index].title
        return f"{title} ({self.index + 1}/{len(self.steps)})" if len(self.steps) > 1 else title

    step = Property(str, _step_text, notify=changed)

    def start(self):
        self.steps = group(self.raw_steps)
        self._state = "running"
        self.timer.start()
        self._next()

    def _next(self):
        self.index += 1
        if self.canceled:
            return self._finish(False, _("Cancelado"))
        if self.index >= len(self.steps):
            return self._finish(True)
        step = self.steps[self.index]
        self._progress = -1.0
        self.recent = ""
        self.changed.emit()
        self._feed(f"\x1b[1;34m➜ {step.title}\x1b[0m\r\n")
        if step.func:
            threading.Thread(target=self._run_func, args=(step.func,), daemon=True).start()
            return
        self._feed(f"\x1b[90m$ {step.shown()}\x1b[0m\r\n".replace("\n", "\r\n") if "\n" in step.shown()
                   else f"\x1b[90m$ {step.shown()}\x1b[0m\r\n")
        self._spawn(step)

    def _run_func(self, func):
        try:
            func(lambda text: self._funcLog.emit(text + "\r\n"))
            self._funcDone.emit(None)
        except Exception as err:  # noqa: BLE001 - se muestra en la interfaz
            self._funcDone.emit(str(err) or type(err).__name__)

    def _func_done(self, error):
        if error:
            self._feed(f"\x1b[31m{error}\x1b[0m\r\n")
            if not self.steps[self.index].optional:
                return self._finish(False, error)
        self._next()

    def _spawn(self, step):
        self.master, slave = pty.openpty()
        fcntl.ioctl(slave, termios.TIOCSWINSZ, struct.pack("HHHH", ROWS, COLS, 0, 0))
        env = {**os.environ, "PATH": full_path(), "TERM": "xterm-256color", "COLUMNS": str(COLS), "LINES": str(ROWS),
               "PAGER": "cat", "SYSTEMD_PAGER": "cat", **step.env}
        for name in ("PYTHONHOME", "PYTHONPATH", "VIRTUAL_ENV", "QT_QPA_PLATFORM"):
            if name not in step.env:
                env.pop(name, None)
        try:
            self.proc = subprocess.Popen([sys.executable, "-I", "-c", LAUNCH, *map(str, step.argv)], stdin=slave,
                                         stdout=slave, stderr=slave, cwd=step.cwd or str(HOME), env=env)
        except OSError as err:
            os.close(slave)
            self._close()
            return self._finish(False, str(err))
        os.close(slave)
        os.set_blocking(self.master, False)
        self.last_out = time.monotonic()
        self.notifier = QSocketNotifier(self.master, QSocketNotifier.Type.Read, self)
        self.notifier.activated.connect(self._read)

    def _read(self):
        if self.master is None:
            return
        try:
            data = os.read(self.master, 65536)
        except BlockingIOError:
            return
        except OSError:
            data = b""
        if not data:
            if self.notifier:
                self.notifier.setEnabled(False)
            return
        self._feed(self.decoder.decode(data))

    def _feed(self, text):
        self.last_out = time.monotonic()
        if "\x1b[?1049h" in text or "\x1b[?47h" in text:
            self.alt = True
        if "\x1b[?1049l" in text or "\x1b[?47l" in text:
            self.alt = False
        self.recent = (self.recent + text)[-20000:]
        try:
            self.stream.feed(text)
        except Exception:  # noqa: BLE001 - una secuencia rara no debe romper la instalación
            self.stream = pyte.Stream(self.screen)
        self.dirty = True

    def _tick(self):
        if self.dirty:
            self.dirty = False
            lines = [line.rstrip() for line in self.screen.display if line.strip()]
            self._tail = "\n".join(lines[-2:])
            self._progress = parse_progress(self.recent, self._progress)
            self.changed.emit()
            self.screenChanged.emit()
        if not self.proc:
            return
        code = self.proc.poll()
        if code is None:
            self._detect_input()
            return
        for _i in range(64):             # vaciar lo que quede en la terminal
            before = self.last_out
            self._read()
            if self.last_out == before or self.master is None:
                break
        step = self.steps[self.index]
        self._close()
        if self.canceled:
            return self._finish(False, _("Cancelado"))
        if code and not step.optional:
            return self._finish(False, explain(self.recent, code))
        self._next()

    def _detect_input(self):
        wants = password = False
        try:
            flags = termios.tcgetattr(self.master)[3]
            password = bool(flags & termios.ICANON) and not flags & termios.ECHO
        except (termios.error, OSError, TypeError):
            pass
        idle = time.monotonic() - self.last_out
        if password and idle > 0.2 or self.alt:
            wants = True
        elif idle > 0.7:
            y, x = self.screen.cursor.y, self.screen.cursor.x
            line = self.screen.display[y][:x] if x else ""
            wants = bool(idle > 1.5 and ASKS.search(line)) or self._reading_tty()
        if (wants, password and wants) != (self._wants, self._password):
            fresh = wants and not self._wants
            self._wants, self._password = wants, password and wants
            self.changed.emit()
            if fresh:
                self.inputWanted.emit()

    def _reading_tty(self):
        """¿Algún proceso en primer plano está bloqueado leyendo del teclado?"""
        if not READ_SYSCALL:
            return False
        try:
            foreground = os.tcgetpgrp(self.master)
            pids = [p for p in os.listdir("/proc") if p.isdigit()]
        except OSError:
            return False
        for pid in pids:
            try:
                if os.getpgid(int(pid)) != foreground:
                    continue
                call = Path(f"/proc/{pid}/syscall").read_text().split()
                if call[0] == READ_SYSCALL and "/dev/pts/" in os.readlink(f"/proc/{pid}/fd/{int(call[1], 16)}"):
                    return True
            except (OSError, ValueError, IndexError):
                continue
        return False

    def _close(self):
        if self.notifier:
            self.notifier.setEnabled(False)
            self.notifier.deleteLater()
        if self.master is not None:
            os.close(self.master)
        self.proc = self.master = self.notifier = None
        self.alt = self._wants = self._password = False

    def _finish(self, ok, error=""):
        self.timer.stop()
        self._state = "done" if ok else "canceled" if self.canceled else "error"
        self._progress = 1.0 if ok else self._progress
        self._error = error
        self._feed(f"\x1b[32m✔ {_('Listo')}\x1b[0m\r\n" if ok else f"\x1b[31m✖ {error}\x1b[0m\r\n")
        self._tail = _("Listo") if ok else error
        self.changed.emit()
        self.screenChanged.emit()
        if self.on_done:
            self.on_done(ok)
        self.finished.emit(ok)

    # ----- interacción -----
    def _write(self, data):
        if self.master is not None:
            try:
                os.write(self.master, data)
            except OSError:
                pass

    @Slot(str)
    def sendLine(self, text):
        self._write(text.encode() + b"\r")

    @Slot(int, str, int)
    def sendKey(self, key, text, mods):
        special = {Qt.Key_Return: b"\r", Qt.Key_Enter: b"\r", Qt.Key_Backspace: b"\x7f", Qt.Key_Tab: b"\t",
                   Qt.Key_Escape: b"\x1b", Qt.Key_Up: b"\x1b[A", Qt.Key_Down: b"\x1b[B", Qt.Key_Right: b"\x1b[C",
                   Qt.Key_Left: b"\x1b[D", Qt.Key_Home: b"\x1b[H", Qt.Key_End: b"\x1b[F", Qt.Key_Delete: b"\x1b[3~",
                   Qt.Key_PageUp: b"\x1b[5~", Qt.Key_PageDown: b"\x1b[6~"}
        app_cursor = (1 << 5) in self.screen.mode
        data = special.get(Qt.Key(key) if key in Qt.Key._value2member_map_ else None)
        if data and app_cursor and data[:2] == b"\x1b[" and data[-1:] in b"ABCDHF":
            data = b"\x1bO" + data[-1:]
        self._write(data or text.encode())

    @Slot()
    def cancel(self):
        if self._state == "queued":
            self.canceled = True
            self._finish(False, _("Cancelado"))
        elif self._state == "running" and self.proc:
            if self.canceled:           # segundo intento: más firme
                try:
                    os.killpg(self.proc.pid, signal.SIGTERM)
                except (PermissionError, ProcessLookupError):
                    pass
            self.canceled = True
            self._write(b"\x03")        # Ctrl+C llega también a procesos de administrador
            QTimer.singleShot(5000, self._terminate)

    def _terminate(self):
        if self.proc and self.proc.poll() is None:
            try:
                os.killpg(self.proc.pid, signal.SIGTERM)
            except (PermissionError, ProcessLookupError):
                pass

    @Slot(result=str)
    def plainText(self):
        return "\n".join(self._row_text(r) for r in self._rows())

    def _rows(self):
        return [*self.screen.history.top, *(self.screen.buffer[y] for y in range(self.screen.lines))]

    @staticmethod
    def _row_text(row):
        return "".join(row[x].data for x in range(COLS)).rstrip()

    @Slot(result=str)
    def screenHtml(self):
        rows = self._rows()[-400:]
        cursor_row = len(rows) - self.screen.lines + self.screen.cursor.y
        lines = []
        for i, row in enumerate(rows):
            parts, run, style = [], "", None
            last = max((x for x in range(COLS) if row[x].data.strip()), default=-1)
            show = self.proc is not None and i == cursor_row and not self.screen.cursor.hidden
            if show:
                last = max(last, self.screen.cursor.x)
            for x in range(min(last + 1, COLS)):
                char = row[x]
                fg = COLORS.get(char.fg, f"#{char.fg}" if re.fullmatch(r"[0-9a-f]{6}", char.fg) else "")
                bg = COLORS.get(char.bg, f"#{char.bg}" if re.fullmatch(r"[0-9a-f]{6}", char.bg) else "")
                if char.reverse:
                    fg, bg = bg or "#16181d", fg or "#e8e8e8"
                if show and x == self.screen.cursor.x:
                    fg, bg = "#16181d", "#e8e8e8"
                now = (fg, bg, char.bold)
                if now != style:
                    parts.append(_span(run, style))
                    run, style = "", now
                run += char.data
            parts.append(_span(run, style))
            lines.append("".join(parts))
        while lines and not lines[-1]:
            lines.pop()
        return '<pre style="margin:0">' + "\n".join(lines) + "</pre>"


def _span(text, style):
    if not text:
        return ""
    text = html.escape(text)
    fg, bg, bold = style
    css = (f"color:{fg};" if fg else "") + (f"background-color:{bg};" if bg else "") + ("font-weight:bold;" if bold else "")
    return f'<span style="{css}">{text}</span>' if css else text


def parse_progress(text, previous=-1.0):
    """Lee «(3/10) … 45%», «Progress: [45%]» y similares del final de la salida."""
    tail = re.split(r"[\r\n]", text[-600:])
    for line in reversed(tail):
        percent = PERCENT.findall(line)
        count = COUNT.search(line)
        value = min(int(percent[-1]), 100) / 100 if percent else None
        if count and 0 < int(count[1]) <= int(count[2]):
            done, total = int(count[1]), int(count[2])
            return (done - 1 + (value if value is not None else 0.5)) / total
        if value is not None:
            return value
    return previous


def explain(text, code):
    for pattern, hint in HINTS:
        if re.search(pattern, text, re.I | re.S):
            return _(hint)
    if code in (126, 127) and "pkexec" in text:
        return _("No se dio permiso de administrador, así que no se hizo ningún cambio.")
    return _("El comando terminó con un error (código %1). Abre la terminal para ver el detalle.", code)


class JobQueue(QObject):
    """Uno a la vez: los gestores de paquetes se bloquean entre sí."""
    changed = Signal()
    wantsTerminal = Signal(QObject)
    finished = Signal(QObject, bool)

    def __init__(self, parent=None):
        super().__init__(parent)
        self.items = []

    jobs = Property("QVariantList", lambda s: list(s.items), notify=changed)
    activeCount = Property(int, lambda s: sum(j.active for j in s.items), notify=changed)

    def add(self, job):
        job.setParent(self)
        self.items.insert(0, job)
        job.finished.connect(lambda ok, j=job: self._done(j, ok))
        job.inputWanted.connect(lambda j=job: self.wantsTerminal.emit(j))
        self.changed.emit()
        self._pump()
        return job

    def _pump(self):
        if any(j._state == "running" for j in self.items):
            return
        waiting = [j for j in self.items if j._state == "queued"]
        if waiting:
            waiting[-1].start()
            self.changed.emit()

    def _done(self, job, ok):
        self.changed.emit()
        self.finished.emit(job, ok)
        QTimer.singleShot(0, self._pump)

    @Slot()
    def clear(self):
        gone = [j for j in self.items if not j.active]
        self.items = [j for j in self.items if j.active]
        self.changed.emit()
        for job in gone:
            job.deleteLater()
