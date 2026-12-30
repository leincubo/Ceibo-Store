"""Letras para escrituras que muchas distros no traen (chino, japonés, coreano, hindi y árabe).

Solo se cargan las que falten: si el sistema ya tiene una fuente para esa escritura, se usa la suya.
"""
from pathlib import Path

FOLDER = Path(__file__).resolve().parent.parent.parent / "data/fonts"


def load():
    from PySide6.QtGui import QFontDatabase as Db
    needs = {"CeiboSansJP.otf": Db.Japanese, "CeiboSansSC.otf": Db.SimplifiedChinese, "CeiboSansKR.otf": Db.Korean,
             "NotoSansDevanagari-Regular.ttf": Db.Devanagari, "NotoSansArabic-Regular.ttf": Db.Arabic}
    missing = [name for name, script in needs.items() if not Db.families(script)]
    for name in missing:
        Db.addApplicationFont(str(FOLDER / name))
    return missing
