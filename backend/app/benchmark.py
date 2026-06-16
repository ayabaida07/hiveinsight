"""Banc d'essai multi-volumes pour démontrer le gain de temps de l'optimisation.

Idée : à petite échelle, le temps Hive est dominé par le démarrage du job et
n'est pas un indicateur fiable. On génère donc une grande table de ventes
`sales_big` directement dans Hive (sans transférer des millions de lignes par
le réseau), puis on chronomètre deux requêtes équivalentes en intention :

  - NON optimisée : produit cartésien sales_big × customers, puis tri global ;
  - optimisée     : jointure par clé + filtre WHERE + LIMIT.

À grand volume, l'écart de temps devient net et reproductible, car il reflète
une vraie différence algorithmique (explosion combinatoire évitée).

La génération s'appuie sur une vue de nombres construite par jointures
croisées successives, technique standard pour fabriquer N lignes en SQL pur.
"""
import logging
import math
import time

from . import hive_client

log = logging.getLogger("hiveinsight.benchmark")

BIG_TABLE = "sales_big"


def _table_exists(name):
    _, rows = hive_client.run_query("SHOW TABLES")
    return name in {r[0] for r in rows}


def _row_count(name):
    _, rows = hive_client.run_query(f"SELECT COUNT(*) FROM `{name}`")
    return int(rows[0][0]) if rows else 0


def generate(target_rows=1_000_000, force=False):
    """Crée et remplit `sales_big` avec environ `target_rows` lignes.

    Renvoie un dict décrivant l'opération. Idempotent : si la table existe
    déjà avec assez de lignes et que force=False, on ne régénère pas.
    """
    if _table_exists(BIG_TABLE) and not force:
        existing = _row_count(BIG_TABLE)
        if existing >= target_rows * 0.9:
            return {"status": "exists", "rows": existing, "table": BIG_TABLE}

    if _table_exists(BIG_TABLE):
        hive_client.run_query(f"DROP TABLE {BIG_TABLE}")

    hive_client.run_query(f"""
        CREATE TABLE {BIG_TABLE} (
            sale_id     INT,
            customer_id INT,
            product_id  INT,
            quantity    INT,
            amount      DOUBLE,
            sale_date   STRING,
            region      STRING
        )
    """)

    # Générateur de nombres : 10^k lignes via jointures croisées d'une table
    # de chiffres (0..9). On choisit le nombre de niveaux pour que 10^niveaux
    # soit >= au volume cible, puis on borne avec WHERE n < target_rows.
    # (Auparavant len(str(target))-1 sous-estimait le volume : p. ex. 5 000 000
    #  demandés ne produisaient que 1 000 000 lignes.)
    digits = "(" + " UNION ALL ".join(f"SELECT {d} AS d" for d in range(10)) + ")"
    levels = max(1, math.ceil(math.log10(target_rows)))  # 10^levels >= target_rows
    cross = " CROSS JOIN ".join(f"{digits} t{i}" for i in range(levels))
    numbers = f"(SELECT row_number() OVER (ORDER BY 1) - 1 AS n FROM {cross}) numbers"
    regions = ["EU", "AFR", "ASIA", "LATAM", "NA"]
    region_case = " ".join(
        f"WHEN {i} THEN '{r}'" for i, r in enumerate(regions)
    )

    # On répartit les ventes sur 12 clients et 8 produits (comme le seed),
    # avec un montant et une région dérivés de l'identifiant de ligne.
    # NB : le générateur de nombres est une SOUS-REQUÊTE DÉRIVÉE (pas un CTE) :
    # Hive n'accepte pas « INSERT INTO ... WITH ... SELECT ».
    insert_sql = f"""
        INSERT INTO TABLE {BIG_TABLE}
        SELECT
            CAST(n AS INT)                                  AS sale_id,
            CAST(pmod(n, 12) + 1 AS INT)                    AS customer_id,
            CAST(pmod(n, 8) + 1 AS INT)                     AS product_id,
            CAST(pmod(n, 5) + 1 AS INT)                     AS quantity,
            CAST(round(50 + pmod(n * 7, 950) + 0.99, 2) AS DOUBLE) AS amount,
            concat('2024-',
                   lpad(CAST(pmod(n, 12) + 1 AS STRING), 2, '0'), '-',
                   lpad(CAST(pmod(n, 28) + 1 AS STRING), 2, '0')) AS sale_date,
            CASE pmod(n, 5) {region_case} ELSE 'EU' END     AS region
        FROM {numbers}
        WHERE n < {int(target_rows)}
    """
    hive_client.run_query(insert_sql)
    rows = _row_count(BIG_TABLE)
    log.info("Table %s générée : %d lignes.", BIG_TABLE, rows)
    return {"status": "created", "rows": rows, "table": BIG_TABLE}


# Les deux requêtes comparées (mêmes données, même intention métier :
# « lister des ventes de la région EU avec le nom du client »).
def queries():
    bad = (
        f"SELECT * FROM {BIG_TABLE} s JOIN customers c "
        f"ORDER BY s.amount"
    )
    good = (
        f"SELECT c.name, s.amount FROM {BIG_TABLE} s "
        f"JOIN customers c ON s.customer_id = c.customer_id "
        f"WHERE s.region = 'EU' ORDER BY s.amount LIMIT 100"
    )
    return {"unoptimized": bad, "optimized": good}


def _time_query(sql, runs=3):
    """Exécute la requête `runs` fois et renvoie la médiane du temps (s)."""
    times = []
    for _ in range(runs):
        start = time.perf_counter()
        hive_client.run_query(sql)
        times.append(time.perf_counter() - start)
    times.sort()
    return round(times[len(times) // 2], 3), [round(t, 3) for t in times]


def run(target_rows=1_000_000, runs=3):
    """Génère le volume puis chronométre les deux requêtes (médiane sur `runs`).

    Renvoie un rapport prêt à figurer dans l'étude de cas de l'article.
    """
    gen = generate(target_rows=target_rows)
    q = queries()

    median_bad, runs_bad = _time_query(q["unoptimized"], runs=runs)
    median_good, runs_good = _time_query(q["optimized"], runs=runs)

    speedup = round(median_bad / median_good, 2) if median_good > 0 else None

    return {
        "rows": gen["rows"],
        "runs_per_query": runs,
        "unoptimized": {
            "query": q["unoptimized"],
            "median_seconds": median_bad,
            "all_runs": runs_bad,
        },
        "optimized": {
            "query": q["optimized"],
            "median_seconds": median_good,
            "all_runs": runs_good,
        },
        "speedup_factor": speedup,
    }
