"""Filtros y orden compartidos por la búsqueda, «Instaladas» y «Actualizaciones»."""
import unittest
import util  # noqa: F401
from ceibo.core import filters


def row(name, source, **facets):
    return {"name": name, "facets": {"source": source, **facets}}


ROWS = [row("beta", ["flatpak", "zypper"], state=["installed"]), row("Alfa", ["zypper"], state=["available"]), row("gama", ["flatpak"], state=["available"]),
        row("script", ["script"])]
names = lambda rows: [r["name"] for r in rows]


class Filters(unittest.TestCase):
    def test_apply(self):
        self.assertEqual(names(filters.apply(ROWS, {})), ["beta", "Alfa", "gama", "script"])
        self.assertEqual(names(filters.apply(ROWS, {"source": "flatpak"})), ["beta", "gama"])
        self.assertEqual(names(filters.apply(ROWS, {"source": "flatpak", "state": "available"})), ["gama"])
        self.assertEqual(names(filters.apply(ROWS, {"state": "installed"})), ["beta"])       # sin ese dato no pasa
        self.assertEqual(names(filters.apply(ROWS, {"source": "", "state": ""})), names(ROWS))

    def test_sort(self):
        self.assertEqual(names(filters.apply(ROWS, {"sort": "az"})), ["Alfa", "beta", "gama", "script"])
        self.assertEqual(names(filters.apply(ROWS, {"sort": "za"})), ["script", "gama", "beta", "Alfa"])
        self.assertEqual(names(filters.apply(ROWS, {"sort": "source"})), ["beta", "gama", "script", "Alfa"])

    def test_picks(self):
        fields = [("source", "Gestor", [("flatpak", "Flatpak"), ("snap", "Snap"), ("zypper", "Zypper")]),
                  ("state", "Estado", [("installed", "Instaladas"), ("available", "Sin instalar")])]
        source, state, sort = filters.picks(ROWS, fields, {"state": "available"}, ("Ordenar", [("", "Relevancia")]))
        # Cada menú cuenta lo que dejan los demás filtros, y no ofrece gestores sin resultados.
        self.assertEqual([(o["id"], o["count"]) for o in source["options"]], [("flatpak", 1), ("zypper", 1)])
        self.assertEqual([(o["id"], o["count"]) for o in state["options"]], [("installed", 1), ("available", 2)])
        self.assertEqual((state["value"], sort["id"]), ("available", "sort"))
        self.assertTrue(source["useful"])
        self.assertFalse(filters.picks(ROWS[:1], fields, {}, ("", []))[1]["useful"])       # todas iguales: no hay qué filtrar
        # Un filtro elegido sigue a la vista aunque quede en cero: si no, no se podría quitar.
        source = filters.picks(ROWS, fields, {"source": "snap"}, ("", []))[0]
        self.assertIn(("snap", 0), [(o["id"], o["count"]) for o in source["options"]])


if __name__ == "__main__":
    unittest.main()
