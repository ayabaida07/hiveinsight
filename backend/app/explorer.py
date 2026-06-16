"""Exploration de données : aperçu des lignes et statistiques par colonne.

Tout est calculé en deux requêtes seulement (un aperçu + une requête d'agrégats
combinée), pour rester rapide même si le moteur lance un job par requête.
"""
from . import hive_client

NUMERIC_TYPES = ("int", "bigint", "smallint", "tinyint", "double", "float", "decimal")


def _describe(name):
    _, desc = hive_client.run_query(f"DESCRIBE `{name}`")
    columns = []
    for d in desc:
        col = (d[0] or "").strip()
        if not col or col.startswith("#"):
            continue
        columns.append({"name": col, "type": (d[1] or "").strip()})
    return columns


def table_detail(name, preview_limit=20):
    """Renvoie colonnes, nombre de lignes, aperçu et stats par colonne."""
    columns = _describe(name)

    # Aperçu des lignes.
    pcols, prows = hive_client.run_query(f"SELECT * FROM `{name}` LIMIT {preview_limit}")
    preview_columns = [c.split(".")[-1] for c in pcols]
    preview = [list(r) for r in prows]

    # Statistiques : une seule requête combinant tous les agrégats.
    stats = {}
    row_count = None
    if columns:
        parts = ["COUNT(*)"]
        for col in columns:
            c = col["name"]
            parts.append(f"COUNT(DISTINCT `{c}`)")
            parts.append(f"SUM(CASE WHEN `{c}` IS NULL THEN 1 ELSE 0 END)")
            parts.append(f"MIN(`{c}`)")
            parts.append(f"MAX(`{c}`)")
        sql = f"SELECT {', '.join(parts)} FROM `{name}`"
        try:
            _, srows = hive_client.run_query(sql)
            if srows:
                row = list(srows[0])
                row_count = row[0]
                idx = 1
                for col in columns:
                    distinct, nulls, mn, mx = row[idx:idx + 4]
                    idx += 4
                    stats[col["name"]] = {
                        "distinct": distinct,
                        "nulls": nulls,
                        "min": None if mn is None else str(mn),
                        "max": None if mx is None else str(mx),
                        "numeric": any(col["type"].startswith(t) for t in NUMERIC_TYPES),
                    }
        except Exception:  # noqa: BLE001
            stats = {}

    return {
        "name": name,
        "columns": columns,
        "row_count": row_count,
        "preview_columns": preview_columns,
        "preview": preview,
        "stats": stats,
    }
