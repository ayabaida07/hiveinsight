"""Moteur de recommandations — le cœur analytique de HiveInsight.

Principe : une base de règles déclaratives. Chaque règle inspecte la requête
(et/ou son plan d'exécution) et, si un anti-pattern est détecté, produit un
"finding" : un problème + une recommandation concrète + une sévérité + le
fragment fautif de la requête (pour montrer *où* se situe le problème).

Sévérités :
    - "critical" : peut faire exploser le temps d'exécution (ex. produit cartésien)
    - "warning"  : inefficacité notable (ex. SELECT *, ORDER BY without LIMIT)
    - "info"     : bonne pratique / piste d'amélioration

Le score d'optimisation (0–100) part de 100 et décroît selon la gravité des
findings. La décomposition complète du calcul est renvoyée (score_breakdown)
afin que la note soit transparente et justifiable.
"""
import re

# Pénalité appliquée au score selon la sévérité du finding.
SEVERITY_PENALTY = {"critical": 30, "warning": 15, "info": 6}

# --- Moteur équilibré -------------------------------------------------------
# On distingue deux familles de règles :
#   - CORRECTION : défauts objectifs, quasi toujours de vrais bugs (ex. produit
#     cartésien). Ils pénalisent toujours, indépendamment du volume de données.
#   - EFFICACITÉ : inefficacités dépendantes de l'intention et du volume
#     (ex. SELECT *, absence de WHERE). Lire toute une table n'est pas une faute
#     si l'utilisateur le veut : ce sont des *opportunités*, pas des erreurs.
# La sévérité et la pénalité des règles d'efficacité sont donc modulées par la
# taille réelle estimée de la table dominante (issue du plan EXPLAIN) : sur une
# petite table, l'impact est faible et ne plombe pas le score ; sur un gros
# volume, il redevient significatif. (Approche alignée sur SQLCheck, SIGMOD 2020,
# qui classe les anti-patterns par impact plutôt que par pénalité fixe.)
CORRECTNESS_RULES = {"cartesian_join"}
# Règles d'efficacité dont le COÛT dépend réellement du volume de données : leur
# impact (et donc leur pénalité) est calculé à partir de l'estimation de lignes
# du plan. Les autres règles d'efficacité (nested_subqueries = lisibilité,
# implicit_join = risque de cartésien/style) sont structurelles, pas liées au
# volume : leur imposer une estimation de taille serait trompeur, on les laisse
# à un impact « moyen » fixe.
SIZE_SENSITIVE = {
    "select_star", "no_filter", "order_by_no_limit", "function_on_filter",
    "large_scan", "many_stages",
    "count_distinct", "select_distinct", "leading_wildcard", "union_no_all",
}
# Pénalité d'une opportunité d'efficacité selon son impact estimé.
EFFICIENCY_PENALTY = {"high": 15, "medium": 6, "low": 0}
EFFICIENCY_SEVERITY = {"high": "warning", "medium": "info", "low": "info"}
SMALL_ROWS = 10_000        # en dessous : impact faible (scan/projection peu coûteux)
LARGE_ROWS = 1_000_000     # au dessus : impact élevé


def _parse_ignore_directives(sql):
    """Règles désactivées en ligne via `-- hiveinsight:ignore rule_a, rule_b`.

    Comme les linters professionnels (SQLFluff `-- noqa`), l'utilisateur peut
    assumer explicitement un choix et faire taire un conseil.
    """
    ignored = set()
    for m in re.finditer(r"--\s*hiveinsight:ignore\s+([\w,\s]+)", sql, re.IGNORECASE):
        for token in re.split(r"[,\s]+", m.group(1).strip()):
            if token:
                ignored.add(token.lower())
    return ignored


def _normalize(sql):
    """Version minuscule à espaces normalisés : sert à la *détection*."""
    return " " + re.sub(r"\s+", " ", sql.strip().lower()) + " "


def _compact(sql):
    """Version sur une ligne mais en casse d'origine : sert à *extraire* les fragments."""
    return re.sub(r"\s+", " ", sql.strip())


def _fragment(pattern, compact):
    """Renvoie le morceau de requête correspondant au motif (casse d'origine)."""
    m = re.search(pattern, compact, re.IGNORECASE)
    return m.group(0).strip() if m else None


def analyze(sql, plan=None):
    """Applique toutes les règles et renvoie {findings, score, score_breakdown, summary}."""
    s = _normalize(sql)
    compact = _compact(sql)
    findings = []

    def add(fid, severity, title, problem, recommendation, fragment=None):
        findings.append({
            "id": fid,
            "severity": severity,
            "title": title,
            "problem": problem,
            "recommendation": recommendation,
            "fragment": fragment,
            "penalty": SEVERITY_PENALTY.get(severity, 0),
        })

    # ======================= Règles sur le texte ============================

    # R1 — Projection complète
    if re.search(r"select\s+\*", s):
        add("select_star", "warning", "Full projection (SELECT *)",
            "The query reads every column, including those it does not need.",
            "Select only the columns you need. On columnar storage (ORC/Parquet), this sharply reduces disk I/O.",
            _fragment(r"select\s+\*", compact))

    # R2 — Absence de filtre WHERE sur un SELECT (sauf agrégation volontaire)
    if (s.strip().startswith(("select", "with")) and " from " in s
            and " where " not in s and " group by " not in s
            and not re.search(r"\b(?:count|sum|avg|min|max)\s*\(", s)):
        add("no_filter", "critical", "Missing WHERE clause (full table scan)",
            "Without a filter, Hive scans the entire table: on large volumes this is one of the most expensive patterns.",
            "Add a WHERE clause, ideally on a partition column, to enable partition pruning.")

    # R3 — ORDER BY without LIMIT
    if " order by " in s and " limit " not in s:
        add("order_by_no_limit", "critical", "ORDER BY without LIMIT",
            "A global sort (ORDER BY) forces all data through a single reducer.",
            "Add a LIMIT, or use SORT BY (per-reducer local sort) if a strictly global order is not required.",
            _fragment(r"order\s+by\s+[A-Za-z0-9_\.]+(?:\s*,\s*[A-Za-z0-9_\.]+)*(?:\s+(?:asc|desc))?", compact))

    # R4 — COUNT(DISTINCT ...)
    if re.search(r"count\s*\(\s*distinct", s):
        add("count_distinct", "warning", "COUNT(DISTINCT ...)",
            "COUNT DISTINCT runs on a single reducer and becomes a bottleneck on large volumes.",
            "Pre-aggregate with a GROUP BY on the target column, or use an approximate estimate if exact precision is not required.",
            _fragment(r"count\s*\(\s*distinct[^)]*\)", compact))

    # R5 — SELECT DISTINCT
    if re.search(r"select\s+distinct", s):
        add("select_distinct", "info", "Use of SELECT DISTINCT",
            "DISTINCT forces a global deduplication (full shuffle), often avoidable.",
            "Check whether deduplication is necessary; a targeted GROUP BY is sometimes more efficient and more readable.",
            _fragment(r"select\s+distinct", compact))

    # R6 — LIKE avec joker initial
    if re.search(r"like\s+'%", s):
        add("leading_wildcard", "info", "LIKE with a leading wildcard ('%…')",
            "A pattern starting with % prevents any optimization via statistics or indexes.",
            "Avoid the leading wildcard when possible, or pre-filter on another, more selective column.",
            _fragment(r"like\s+'%[^']*'", compact))

    # R7 — Jointure explicite sans condition ON (produit cartésien)
    # On compte les JOIN (hors CROSS JOIN, volontairement cartésien) et on les
    # compare au nombre de conditions ON/USING : s'il y a plus de jointures que
    # de conditions, au moins une jointure n'a pas de clause de liaison. Cela
    # détecte aussi le cas multi-jointures « JOIN a ON … JOIN b » (b sans ON).
    join_count = len(re.findall(r"\bjoin\b", s)) - len(re.findall(r"\bcross\s+join\b", s))
    cond_count = len(re.findall(r"\bon\b", s)) + len(re.findall(r"\busing\b", s))
    if join_count > 0 and join_count > cond_count:
        add("cartesian_join", "critical", "Join without a condition (Cartesian product)",
            "A join without an ON/USING clause produces a Cartesian product: the intermediate volume explodes.",
            "Add an ON join condition between the keys of the two tables.",
            _fragment(r"join\s+[A-Za-z0-9_]+(?:\s+[A-Za-z0-9_]+)?", compact))

    # R8 — Jointure implicite par virgule
    if re.search(r"\bfrom\s+[a-z0-9_]+(?:\s+[a-z0-9_]+)?\s*,\s*[a-z0-9_]+", s) and " join " not in s:
        add("implicit_join", "warning", "Implicit join (tables separated by commas)",
            "Listing several comma-separated tables produces a Cartesian product if the join condition is missing or forgotten.",
            "Prefer the explicit JOIN … ON … syntax: it is more readable and avoids accidental Cartesian joins.",
            _fragment(r"from\s+[A-Za-z0-9_]+(?:\s+[A-Za-z0-9_]+)?\s*,\s*[A-Za-z0-9_]+(?:\s+[A-Za-z0-9_]+)?", compact))

    # R9 — UNION sans ALL
    if re.search(r"\bunion\b(?!\s+all)", s):
        add("union_no_all", "warning", "UNION sans ALL",
            "UNION (without ALL) triggers an expensive deduplication of the whole result.",
            "If duplicates are acceptable or impossible, use UNION ALL, which is significantly faster.",
            _fragment(r"union(?!\s+all)", compact))

    # R10 — Fonction appliquée à une colonne dans le WHERE
    where_pos = s.find(" where ")
    if where_pos != -1:
        # On borne l'inspection à la clause WHERE elle-même : une fonction
        # présente dans GROUP BY / ORDER BY / HAVING / LIMIT ne doit pas
        # déclencher la règle (elle n'affecte pas le predicate pushdown).
        tail = s[where_pos:]
        for clause in (" group by ", " order by ", " having ", " limit "):
            cut = tail.find(clause)
            if cut != -1:
                tail = tail[:cut]
        if re.search(r"\b(?:year|month|day|hour|upper|lower|substr|substring|cast|trim|to_date|date)\s*\(", tail):
            add("function_on_filter", "warning", "Function applied to a filtered column",
                "Wrapping a column in a function inside the WHERE clause prevents predicate pushdown and partition pruning.",
                "Rewrite the condition to compare the raw column (e.g. a date range) instead of a function result.")

    # R11 — Heavily nested query
    select_blocks = s.count("select")
    if select_blocks >= 3:
        add("nested_subqueries", "info", "Heavily nested query",
            f"{select_blocks} SELECT blocks detected: readability and Hive optimization are reduced.",
            "Break the logic down with CTEs (WITH … clause) or intermediate tables.")

    # ======================= Règles sur le plan =============================
    if plan:
        # R12 — Plan comportant de nombreuses étapes
        if plan.get("stage_count", 0) >= 4:
            add("many_stages", "info", f"Plan with {plan['stage_count']} stages",
                "A large number of stages multiplies intermediate disk writes between jobs.",
                "Check whether joins or aggregations can be merged, or whether some subqueries are redundant.")

        # R13 — Estimation de scan élevée
        scanned = plan.get("rows_scanned_estimate")
        if scanned and scanned > 100000:
            add("large_scan", "warning", "High volume of data scanned",
                f"The plan estimates ~{scanned:,} rows scanned across all stages.".replace(",", " "),
                "Reduce the scanned scope: more selective filters, table partitioning, or materializing a subset.")

    # ====================== Pondération par impact ==========================
    # Famille (correction/efficacité), impact estimé d'après la taille réelle de
    # la table dominante (plan EXPLAIN), et pénalité qui en découle. Les conseils
    # d'efficacité ne plombent plus le score sur de petits volumes ; ils ne
    # deviennent significatifs que lorsque le coût est réellement là.
    est_rows = plan.get("max_rows_estimate") if plan else None
    ignored = _parse_ignore_directives(sql)
    findings = [f for f in findings if f["id"] not in ignored]

    for f in findings:
        fid = f["id"]
        if fid in CORRECTNESS_RULES:
            f["category"] = "correctness"
            f["impact"] = None
            f["penalty"] = SEVERITY_PENALTY.get(f["severity"], 0)
        else:
            f["category"] = "efficiency"
            if fid in SIZE_SENSITIVE and est_rows is not None:
                if est_rows < SMALL_ROWS:
                    impact = "low"
                elif est_rows >= LARGE_ROWS:
                    impact = "high"
                else:
                    impact = "medium"
            else:
                impact = "medium"  # taille inconnue, ou règle non liée au volume
            f["impact"] = impact
            f["penalty"] = EFFICIENCY_PENALTY[impact]
            f["severity"] = EFFICIENCY_SEVERITY[impact]

    # ========================== Synthèse ====================================
    penalties = sum(f["penalty"] for f in findings)
    score = max(0, 100 - penalties)

    score_breakdown = {
        "base": 100,
        "final": score,
        "items": [
            {"title": f["title"], "severity": f["severity"],
             "category": f["category"], "impact": f.get("impact"),
             "penalty": f["penalty"]}
            for f in findings
        ],
    }

    n_correctness = sum(1 for f in findings if f["category"] == "correctness")
    n_efficiency = len(findings) - n_correctness

    if not findings:
        summary = "No defect or opportunity detected: the query looks well formed."
    else:
        parts = []
        if n_correctness:
            parts.append(f"{n_correctness} correctness defect(s)")
        if n_efficiency:
            parts.append(f"{n_efficiency} efficiency opportunity(ies)")
        summary = "Analysis: " + ", ".join(parts) + "."

    return {
        "findings": findings,
        "score": score,
        "score_breakdown": score_breakdown,
        "correctness_issues": n_correctness,
        "efficiency_issues": n_efficiency,
        "estimated_rows": est_rows,
        "summary": summary,
    }


# Catalogue statique des règles, exposé par l'API pour le module « Référentiel ».
# (Reflète les règles implémentées ci-dessus.)
RULES_CATALOG = [
    {"id": "select_star", "severity": "warning", "title": "Full projection (SELECT *)",
     "problem": "Reads all columns, including unnecessary ones.",
     "recommendation": "Select only the needed columns (ORC/Parquet: less I/O)."},
    {"id": "no_filter", "severity": "critical", "title": "Missing WHERE (full table scan)",
     "problem": "Full table scan on non-aggregated queries.",
     "recommendation": "Add a WHERE filter, ideally on a partition column."},
    {"id": "order_by_no_limit", "severity": "critical", "title": "ORDER BY without LIMIT",
     "problem": "Global sort forced onto a single reducer.",
     "recommendation": "Add a LIMIT, or use SORT BY if a global order is not required."},
    {"id": "count_distinct", "severity": "warning", "title": "COUNT(DISTINCT ...)",
     "problem": "Runs on a single reducer: a bottleneck.",
     "recommendation": "Pre-aggregate with a GROUP BY, or estimate if exactness is not critical."},
    {"id": "select_distinct", "severity": "info", "title": "SELECT DISTINCT",
     "problem": "Global deduplication (full shuffle), often avoidable.",
     "recommendation": "Check necessity; a targeted GROUP BY is sometimes preferable."},
    {"id": "leading_wildcard", "severity": "info", "title": "LIKE with a leading wildcard",
     "problem": "A '%…' pattern prevents any statistics-based optimization.",
     "recommendation": "Avoid the leading wildcard or pre-filter on a selective column."},
    {"id": "cartesian_join", "severity": "critical", "title": "Join without a condition (Cartesian)",
     "problem": "JOIN without ON/USING: Cartesian product, explosive volume.",
     "recommendation": "Add an ON condition between the keys of the two tables."},
    {"id": "implicit_join", "severity": "warning", "title": "Implicit join (comma)",
     "problem": "Comma-separated tables: Cartesian if the condition is forgotten.",
     "recommendation": "Prefer the explicit JOIN … ON … syntax."},
    {"id": "union_no_all", "severity": "warning", "title": "UNION sans ALL",
     "problem": "Expensive deduplication of the whole result.",
     "recommendation": "Use UNION ALL if duplicates are acceptable or impossible."},
    {"id": "function_on_filter", "severity": "warning", "title": "Function on a filtered column",
     "problem": "Prevents predicate pushdown and partition pruning.",
     "recommendation": "Compare the raw column (e.g. a date range) rather than a function."},
    {"id": "nested_subqueries", "severity": "info", "title": "Heavily nested query",
     "problem": "Too many SELECT blocks: reduced readability and optimization.",
     "recommendation": "Break it down with CTEs (WITH …) or intermediate tables."},
    {"id": "many_stages", "severity": "info", "title": "Plan with many stages",
     "problem": "Multiplies intermediate disk writes.",
     "recommendation": "Merge joins/aggregations, remove redundant subqueries."},
    {"id": "large_scan", "severity": "warning", "title": "High volume scanned",
     "problem": "The plan estimates a very large number of rows scanned.",
     "recommendation": "More selective filters, partitioning, or materializing a subset."},
]

# Famille de chaque règle (correction = défaut objectif ; efficacité = conseil
# dépendant du volume/intention), exposée pour le module « Référentiel ».
for _rule in RULES_CATALOG:
    _rule["category"] = "correctness" if _rule["id"] in CORRECTNESS_RULES else "efficiency"
