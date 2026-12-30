"""Las pruebas trabajan en un HOME temporal dentro del proyecto. Importar esto antes que ceibo."""
import os, shutil, sys, tempfile, atexit
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
(ROOT / ".sandbox").mkdir(exist_ok=True)
FAKE = Path(tempfile.mkdtemp(prefix="test-", dir=ROOT / ".sandbox"))
atexit.register(shutil.rmtree, FAKE, True)
os.environ["HOME"] = str(FAKE)
for name in ("XDG_CONFIG_HOME", "XDG_DATA_HOME", "XDG_CACHE_HOME", "XDG_CONFIG_DIRS"):
    os.environ.pop(name, None)
os.environ["QT_QPA_PLATFORM"] = "offscreen"
sys.path.insert(0, str(ROOT))


class NoDeps:
    def need(self, *names):
        return []


def run_steps(steps, answers=None, limit=60):
    """Ejecuta pasos por la misma cola y terminal que usa la app."""
    import time
    from PySide6.QtCore import QCoreApplication
    from ceibo.core.jobs import Job, JobQueue
    app = QCoreApplication.instance() or QCoreApplication([])
    queue = JobQueue()
    job = Job("prueba", steps)
    seen = {"asked": 0, "password": False, "progress": []}

    def ask():
        seen["asked"] += 1
        seen["password"] |= job.wantsPassword
        if answers:
            job.sendLine(answers.pop(0))
    job.inputWanted.connect(ask)
    job.changed.connect(lambda: seen["progress"].append(job.progress))
    queue.add(job)
    end = time.time() + limit
    while job.active and time.time() < end:
        app.processEvents()
        time.sleep(0.005)
    seen.update(state=job.state, error=job.error, text=job.plainText(), tail=job.tail)
    return seen
