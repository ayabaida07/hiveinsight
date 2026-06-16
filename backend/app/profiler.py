"""Module de profilage : transforme une requête en métriques exploitables.

Pipeline :
  1. EXPLAIN (sans exécuter) -> plan d'exécution, étapes, opérateurs, estimations,
     et surtout le DAG (graphe orienté des étapes et de leurs dépendances).
  2. Exécution chronométrée -> temps réel, nombre de lignes, aperçu des résultats.

Le parsing du plan est basé sur des expressions régulières sur la sortie texte de
Hive : robuste et indépendant de la version exacte du moteur (MapReduce ou Tez).
"""
import re

from . import hive_client, config

# Opérateurs physiques nommés par Hive dans son plan.
OPERATOR_KEYWORDS = [
    "TableScan",
    "Filter Operator",
    "Select Operator",
    "Group By Operator",
    "Reduce Output Operator",
    "Join Operator",
    "Map Join Operator",
    "Merge Join Operator",
    "Limit",
    "File Output Operator",
    "Fetch Operator",
]

OPERATOR_LABELS = {
    "TableScan": "Table scan",
    "Filter Operator": "Filter",
    "Select Operator": "Projection",
    "Group By Operator": "Aggregation",
    "Reduce Output Operator": "Reduce output",
    "Join Operator": "Join",
    "Map Join Operator": "Map-side join",
    "Merge Join Operator": "Merge join",
    "Limit": "Limit",
    "File Output Operator": "File output",
    "Fetch Operator": "Fetch",
}


def _stage_type(first_line):
    """Déduit le type d'une étape depuis la première ligne de son corps."""
    fl = first_line.strip()
    table = [
        ("Map Reduce", "Map Reduce"),
        ("Fetch Operator", "Fetch"),
        ("Tez", "Tez"),
        ("Spark", "Spark"),
        ("Move Operator", "Move"),
        ("Stats", "Stats"),
        ("Dependency Collection", "Dependencies"),
    ]
    for prefix, label in table:
        if fl.startswith(prefix):
            return label
    return " ".join(fl.split()[:2]) if fl else "Stage"


def parse_dag(text):
    """Construit le DAG : nœuds (étapes) + arêtes (dépendances) + opérateurs."""
    nodes = {}
    edges = []

    def ensure(sid, root=False):
        if sid not in nodes:
            nodes[sid] = {"id": sid, "type": None, "operators": [], "root": root}
        elif root:
            nodes[sid]["root"] = True
        return nodes[sid]

    # --- Bloc des dépendances entre étapes ---
    dep_match = re.search(r"STAGE DEPENDENCIES:(.*?)STAGE PLANS:", text, re.DOTALL)
    dep_block = dep_match.group(1) if dep_match else ""
    for line in dep_block.splitlines():
        line = line.strip()
        m_root = re.match(r"(Stage-\S+) is a root stage", line)
        if m_root:
            ensure(m_root.group(1), root=True)
            continue
        m_dep = re.match(r"(Stage-\S+) depends on stages:\s*(.+)", line)
        if m_dep:
            target = ensure(m_dep.group(1))
            for src in re.findall(r"Stage-\S+", m_dep.group(2)):
                ensure(src)
                edges.append({"from": src, "to": target["id"]})

    # --- Bloc des plans : type d'étape + opérateurs internes ---
    plans_match = re.search(r"STAGE PLANS:(.*)", text, re.DOTALL)
    plans_block = plans_match.group(1) if plans_match else text
    chunks = re.split(r"\n\s*Stage:\s*(Stage-\S+)", plans_block)
    for i in range(1, len(chunks), 2):
        sid = chunks[i].strip()
        body = chunks[i + 1] if i + 1 < len(chunks) else ""
        node = ensure(sid)
        # Type = première ligne significative du corps.
        for bl in body.splitlines():
            if bl.strip():
                node["type"] = _stage_type(bl)
                break
        # Opérateurs dans l'ordre d'apparition.
        ops = []
        for bl in body.splitlines():
            t = bl.strip()
            for kw in OPERATOR_KEYWORDS:
                if t.startswith(kw):
                    ops.append(OPERATOR_LABELS.get(kw, kw))
                    break
        node["operators"] = ops

    return {"nodes": list(nodes.values()), "edges": edges}


def parse_plan(plan_lines):
    """Analyse la sortie texte d'EXPLAIN et en extrait des métriques structurées."""
    text = "\n".join(plan_lines)

    stages = sorted(set(re.findall(r"Stage-\w+", text)))

    operators = []
    for kw in OPERATOR_KEYWORDS:
        count = len(re.findall(re.escape(kw), text))
        if count:
            operators.append({
                "key": kw,
                "label": OPERATOR_LABELS.get(kw, kw),
                "count": count,
            })

    row_estimates = [int(n) for n in re.findall(r"Num rows:\s*(\d+)", text)]
    max_rows = max(row_estimates) if row_estimates else None
    total_rows = sum(row_estimates) if row_estimates else None

    return {
        "stage_count": len(stages),
        "stages": stages,
        "operators": operators,
        "operator_total": sum(o["count"] for o in operators),
        "max_rows_estimate": max_rows,
        "rows_scanned_estimate": total_rows,
        "dag": parse_dag(text),
        "raw_plan": text,
    }


def _is_explainable(sql):
    head = sql.strip().lower()
    return head.startswith(("select", "with", "insert", "from"))


def profile_query(sql):
    """Profile une requête : renvoie un dictionnaire prêt à sérialiser en JSON."""
    plan = None
    if _is_explainable(sql):
        try:
            plan = parse_plan(hive_client.explain(sql))
        except Exception:  # noqa: BLE001
            plan = None

    import time
    start = time.perf_counter()
    columns, rows = hive_client.run_query(sql)
    elapsed = time.perf_counter() - start

    clean_columns = [c.split(".")[-1] for c in columns]
    limit = config.PREVIEW_ROW_LIMIT
    preview = [list(r) for r in rows[:limit]]

    return {
        "execution_time_seconds": round(elapsed, 3),
        "row_count": len(rows),
        "truncated": len(rows) > limit,
        "columns": clean_columns,
        "rows": preview,
        "plan": plan,
    }
