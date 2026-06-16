"""Génération d'une requête optimisée à partir des anti-patterns détectés.

On n'applique que des transformations *sûres* et déterministes — celles qui ne
changent pas le sens du résultat (ou seulement de façon explicite, comme l'ajout
d'un LIMIT). Les cas ambigus (COUNT DISTINCT, produit cartésien…) ne sont pas
réécrits automatiquement : ils restent décrits dans les recommandations.

Chaque transformation produit une entrée "change" expliquant ce qui a été fait,
ce qui rend la proposition transparente et pédagogique.
"""
import re

LIMIT_DEFAULT = 100


def _has_join_or_comma_from(sql_lower):
    """Vrai si la requête contient une jointure (mot JOIN ou virgule dans FROM)."""
    if " join " in sql_lower:
        return True
    m = re.search(r"\bfrom\s+[a-z0-9_]+(?:\s+[a-z0-9_]+)?\s*,", sql_lower)
    return bool(m)


def build_optimized(sql, finding_ids, columns_lookup=None):
    """Construit une requête optimisée. Renvoie {query, changes} ou None.

    `columns_lookup(table)` -> liste de colonnes (pour développer SELECT *).
    """
    original = sql.strip().rstrip(";").strip()
    optimized = original
    lower = " " + re.sub(r"\s+", " ", optimized.lower()) + " "
    changes = []

    # 1. SELECT * -> colonnes explicites (uniquement si une seule table).
    if "select_star" in finding_ids and columns_lookup and not _has_join_or_comma_from(lower):
        m = re.match(r"(?is)\s*select\s+\*\s+from\s+([a-z0-9_]+)(.*)", optimized)
        if m:
            table = m.group(1)
            rest = m.group(2)
            cols = columns_lookup(table)
            if cols:
                optimized = f"SELECT {', '.join(cols)} FROM {table}{rest}"
                changes.append(
                    f"Colonnes explicites au lieu de SELECT * ({len(cols)} colonnes de « {table} »)."
                )

    # 2. UNION -> UNION ALL.
    if "union_no_all" in finding_ids:
        new = re.sub(r"(?i)\bunion\b(?!\s+all)", "UNION ALL", optimized)
        if new != optimized:
            optimized = new
            changes.append("UNION remplacé par UNION ALL (évite une déduplication coûteuse).")

    # 3. ORDER BY sans LIMIT -> ajout d'un LIMIT (en dernier, pour borner le tri).
    if "order_by_no_limit" in finding_ids and not re.search(r"(?i)\blimit\b", optimized):
        optimized = optimized.rstrip().rstrip(";") + f"\nLIMIT {LIMIT_DEFAULT}"
        changes.append(
            f"Ajout de LIMIT {LIMIT_DEFAULT} : borne le tri global, qui sinon passe par un seul reducer."
        )

    if not changes or optimized.strip() == original.strip():
        return None

    return {"query": optimized, "changes": changes}
