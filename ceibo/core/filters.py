"""Filtrar y ordenar listas: lo comparten la búsqueda, «Instaladas» y «Actualizaciones».

Cada fila lleva «facets»: {filtro: [valores que cumple]}. Un filtro vacío deja pasar todo.
"""
from collections import Counter

SORTS = {"az": (lambda r: r["name"].lower(), False), "za": (lambda r: r["name"].lower(), True),
         "source": (lambda r: (r["facets"]["source"][:1], r["name"].lower()), False)}


def apply(rows, chosen):
    for name, value in chosen.items():
        if value and name != "sort":
            rows = [r for r in rows if value in r["facets"].get(name, ())]
    if order := SORTS.get(chosen.get("sort", "")):
        rows = sorted(rows, key=order[0], reverse=order[1])
    return rows


def picks(rows, fields, chosen, sorts):
    """Menús para la interfaz: [{id, label, value, options: [{id, name, count}]}].

    fields: [(id, título, [(valor, nombre)])]. Solo ofrece valores presentes, contados sobre lo que dejan los otros filtros.
    «useful» es falso si el menú no serviría para reducir la lista.
    """
    result = []
    for name, label, values in fields:
        rest = apply(rows, {k: v for k, v in chosen.items() if k not in (name, "sort")})
        count = Counter(v for r in rest for v in r["facets"].get(name, ()))
        options = [{"id": v, "name": text, "count": count[v]} for v, text in values if count[v] or chosen.get(name) == v]
        result.append({"id": name, "label": label, "value": chosen.get(name, ""), "options": options,
                       "useful": bool(chosen.get(name)) or any(o["count"] < len(rest) for o in options)})
    label, values = sorts
    result.append({"id": "sort", "label": label, "value": chosen.get("sort", ""), "useful": len(rows) > 1 or bool(chosen.get("sort")),
                   "options": [{"id": v, "name": text, "count": -1} for v, text in values]})
    return result
