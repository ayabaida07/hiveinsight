"""Star Schema Benchmark (SSB) generator — entièrement côté serveur Hive.

Pourquoi pas le `dbgen` officiel ? Compiler le binaire C et transférer des
fichiers .tbl entre conteneurs serait fragile sur un déploiement Docker en une
commande. On réutilise donc la technique déjà éprouvée dans `benchmark.py` :
fabriquer N lignes en HiveQL pur (table de chiffres 0-9 jointe en croix, puis
`row_number()`), et matérialiser chaque table avec CREATE TABLE + INSERT … SELECT.
Aucun binaire externe, aucun ETL, aucun transfert réseau.

Schéma produit (noms canoniques SSB) : un fait `lineorder` et quatre dimensions
`customer`, `supplier`, `part`, `dwdate`. Les clés étrangères de `lineorder`
pointent réellement vers des clés existantes des dimensions, donc les jointures
par clé renvoient des lignes (indispensable pour tester les règles sur un vrai
schéma en étoile).

Le volume est piloté par un facteur d'échelle SF (comme le vrai SSB) :
    customer  = 30 000  * SF
    supplier  =  2 000  * SF
    part      = 200 000 * SF
    dwdate    =  2 556   (fixe : 1992-01-01 → 1998-12-31)
    lineorder = 6 000 000 * SF        (table de faits)
SF par défaut = 0.05 → ~300 000 lignes de faits (léger pour un nœud unique),
configurable via la variable d'environnement SSB_SCALE ou le paramètre d'API.
"""
import logging
import math
import os

from . import hive_client

log = logging.getLogger("hiveinsight.ssb")

FACT = "lineorder"
DIMS = ["customer", "supplier", "part", "dwdate"]
ALL_TABLES = [FACT] + DIMS

# Plage de dates de la dimension temps (7 années pleines, comme le SSB).
DATE_START = "1992-01-01"
DATE_DAYS = 2556  # 7 * 365 + 2 jours bissextiles ≈ 2556

DEFAULT_SCALE = float(os.getenv("SSB_SCALE", "0.05"))
MAX_FACT_ROWS = 3_000_000  # garde-fou pour un déploiement mono-nœud Docker


# --------------------------------------------------------------------------
# Générateur de nombres (identique en esprit à benchmark.py)
# --------------------------------------------------------------------------
def _digits():
    """Sous-requête (0..9) réutilisable, inlinée (pas de CTE)."""
    return "(" + " UNION ALL ".join(f"SELECT {d} AS d" for d in range(10)) + ")"


def _numbers_from(target_rows):
    """Sous-requête dérivée `numbers(n)` produisant n = 0.. (>= target_rows-1).

    On construit 10^levels lignes par jointures croisées d'une table de chiffres
    (levels choisi pour que 10^levels >= target_rows), puis on borne le volume
    avec `WHERE n < target_rows` dans la requête appelante.

    Implémentée comme SOUS-REQUÊTE DÉRIVÉE (et non comme CTE) : Hive n'accepte
    pas la forme `INSERT INTO ... WITH ... SELECT`, ce qui provoquait l'erreur
    « cannot recognize input near 'WITH' ». Cette forme est universellement
    compatible.
    """
    levels = max(1, math.ceil(math.log10(max(target_rows, 2))))
    cross = " CROSS JOIN ".join(f"{_digits()} t{i}" for i in range(levels))
    return f"(SELECT row_number() OVER (ORDER BY 1) - 1 AS n FROM {cross}) numbers"


def scale_to_sizes(scale):
    """Cardinalité de chaque table pour un facteur d'échelle donné."""
    fact = min(int(round(6_000_000 * scale)), MAX_FACT_ROWS)
    fact = max(fact, 1000)
    return {
        "customer": max(int(round(30_000 * scale)), 100),
        "supplier": max(int(round(2_000 * scale)), 50),
        "part": max(int(round(200_000 * scale)), 1000),
        "dwdate": DATE_DAYS,
        "lineorder": fact,
    }


# --------------------------------------------------------------------------
# Builders SQL purs (testables sans Hive)
# --------------------------------------------------------------------------
def ddl():
    """Instructions CREATE TABLE pour les cinq tables SSB."""
    return {
        "customer": """CREATE TABLE customer (
            c_custkey   INT,
            c_name      STRING,
            c_city      STRING,
            c_nation    STRING,
            c_region    STRING,
            c_mktsegment STRING
        )""",
        "supplier": """CREATE TABLE supplier (
            s_suppkey INT,
            s_name    STRING,
            s_city    STRING,
            s_nation  STRING,
            s_region  STRING
        )""",
        "part": """CREATE TABLE part (
            p_partkey  INT,
            p_name     STRING,
            p_mfgr     STRING,
            p_category STRING,
            p_brand1   STRING
        )""",
        "dwdate": """CREATE TABLE dwdate (
            d_datekey       INT,
            d_date          STRING,
            d_year          INT,
            d_yearmonthnum  INT,
            d_weeknuminyear INT
        )""",
        "lineorder": """CREATE TABLE lineorder (
            lo_orderkey     INT,
            lo_linenumber   INT,
            lo_custkey      INT,
            lo_partkey      INT,
            lo_suppkey      INT,
            lo_orderdate    INT,
            lo_quantity     INT,
            lo_extendedprice DOUBLE,
            lo_discount     INT,
            lo_revenue      DOUBLE,
            lo_supplycost   DOUBLE,
            lo_tax          INT
        )""",
    }


# Valeurs catégorielles plausibles (5 régions, 5 segments, marques façon SSB).
_REGION_CASE = (
    "CASE pmod(KEY, 5) WHEN 0 THEN 'AMERICA' WHEN 1 THEN 'ASIA' "
    "WHEN 2 THEN 'EUROPE' WHEN 3 THEN 'AFRICA' ELSE 'MIDDLE EAST' END"
)
_SEGMENT_CASE = (
    "CASE pmod(KEY, 5) WHEN 0 THEN 'AUTOMOBILE' WHEN 1 THEN 'BUILDING' "
    "WHEN 2 THEN 'FURNITURE' WHEN 3 THEN 'MACHINERY' ELSE 'HOUSEHOLD' END"
)


def _region(expr_key):
    return _REGION_CASE.replace("KEY", expr_key)


def _segment(expr_key):
    return _SEGMENT_CASE.replace("KEY", expr_key)


def insert_customer(rows):
    return f"""INSERT INTO TABLE customer
        SELECT
            CAST(n + 1 AS INT)                              AS c_custkey,
            concat('Customer#', lpad(CAST(n + 1 AS STRING), 7, '0')) AS c_name,
            concat({_region('n')}, CAST(pmod(n, 10) AS STRING)) AS c_city,
            concat('NATION-', CAST(pmod(n, 25) + 1 AS STRING)) AS c_nation,
            {_region('n')}                                  AS c_region,
            {_segment('n')}                                 AS c_mktsegment
        FROM {_numbers_from(rows)} WHERE n < {int(rows)}"""


def insert_supplier(rows):
    return f"""INSERT INTO TABLE supplier
        SELECT
            CAST(n + 1 AS INT)                              AS s_suppkey,
            concat('Supplier#', lpad(CAST(n + 1 AS STRING), 7, '0')) AS s_name,
            concat({_region('n')}, CAST(pmod(n, 10) AS STRING)) AS s_city,
            concat('NATION-', CAST(pmod(n, 25) + 1 AS STRING)) AS s_nation,
            {_region('n')}                                  AS s_region
        FROM {_numbers_from(rows)} WHERE n < {int(rows)}"""


def insert_part(rows):
    return f"""INSERT INTO TABLE part
        SELECT
            CAST(n + 1 AS INT)                              AS p_partkey,
            concat('Part#', lpad(CAST(n + 1 AS STRING), 7, '0')) AS p_name,
            concat('MFGR#', CAST(pmod(n, 5) + 1 AS STRING)) AS p_mfgr,
            concat('MFGR#', CAST(pmod(n, 5) + 1 AS STRING), CAST(pmod(n, 5) + 1 AS STRING)) AS p_category,
            concat('MFGR#', CAST(pmod(n, 5) + 1 AS STRING), CAST(pmod(n, 40) + 1 AS STRING)) AS p_brand1
        FROM {_numbers_from(rows)} WHERE n < {int(rows)}"""


def insert_dwdate(rows):
    # One row per day since DATE_START; d_datekey = yyyymmdd (integer).
    return f"""INSERT INTO TABLE dwdate
        SELECT
            CAST(date_format(date_add('{DATE_START}', CAST(n AS INT)), 'yyyyMMdd') AS INT) AS d_datekey,
            CAST(date_add('{DATE_START}', CAST(n AS INT)) AS STRING) AS d_date,
            CAST(year(date_add('{DATE_START}', CAST(n AS INT))) AS INT) AS d_year,
            CAST(date_format(date_add('{DATE_START}', CAST(n AS INT)), 'yyyyMM') AS INT) AS d_yearmonthnum,
            CAST(weekofyear(date_add('{DATE_START}', CAST(n AS INT))) AS INT) AS d_weeknuminyear
        FROM {_numbers_from(rows)} WHERE n < {int(rows)}"""


def insert_lineorder(rows, sizes):
    """Fact `lineorder`: real FKs into the dimensions + random measures.

    Derived columns (revenue, supplycost) are computed in an outer SELECT so
    rand() is not re-evaluated (a column alias cannot be reused in the same
    projection in HiveQL).
    """
    cust, supp, part = sizes["customer"], sizes["supplier"], sizes["part"]
    return f"""INSERT INTO TABLE lineorder
        SELECT
            lo_orderkey, lo_linenumber, lo_custkey, lo_partkey, lo_suppkey,
            lo_orderdate, lo_quantity, ep AS lo_extendedprice, disc AS lo_discount,
            CAST(round(ep * (100 - disc) / 100, 2) AS DOUBLE) AS lo_revenue,
            CAST(round(ep * 0.6, 2) AS DOUBLE)                AS lo_supplycost,
            tax AS lo_tax
        FROM (
            SELECT
                CAST(n / 4 + 1 AS INT)                       AS lo_orderkey,
                CAST(pmod(n, 4) + 1 AS INT)                  AS lo_linenumber,
                CAST(pmod(CAST(rand() * {cust} AS INT), {cust}) + 1 AS INT) AS lo_custkey,
                CAST(pmod(CAST(rand() * {part} AS INT), {part}) + 1 AS INT) AS lo_partkey,
                CAST(pmod(CAST(rand() * {supp} AS INT), {supp}) + 1 AS INT) AS lo_suppkey,
                CAST(date_format(date_add('{DATE_START}', CAST(rand() * {DATE_DAYS - 1} AS INT)), 'yyyyMMdd') AS INT) AS lo_orderdate,
                CAST(rand() * 50 AS INT) + 1                 AS lo_quantity,
                CAST(CAST(rand() * 9000 AS INT) + 100 AS DOUBLE) AS ep,
                CAST(rand() * 11 AS INT)                     AS disc,
                CAST(rand() * 8 AS INT)                      AS tax
            FROM {_numbers_from(rows)} WHERE n < {int(rows)}
        ) base"""


# --------------------------------------------------------------------------
# Exécution
# --------------------------------------------------------------------------
def _table_exists(name):
    _, rows = hive_client.run_query("SHOW TABLES")
    return name in {r[0] for r in rows}


def _row_count(name):
    _, rows = hive_client.run_query(f"SELECT COUNT(*) FROM `{name}`")
    return int(rows[0][0]) if rows else 0


def build(scale=DEFAULT_SCALE, force=False):
    """Crée et remplit les 5 tables SSB côté Hive. Idempotent par défaut.

    Renvoie un récapitulatif (table -> nombre de lignes).
    """
    scale = max(0.001, min(float(scale), 0.5))  # SF borné pour rester mono-nœud
    sizes = scale_to_sizes(scale)

    # Idempotence : si le fait existe déjà avec ~le bon volume, on ne refait rien.
    if _table_exists(FACT) and not force:
        existing = _row_count(FACT)
        if existing >= sizes["lineorder"] * 0.9:
            return {"status": "exists", "scale": scale, "rows": existing, "tables": ALL_TABLES}

    ddls = ddl()
    inserts = {
        "customer": insert_customer(sizes["customer"]),
        "supplier": insert_supplier(sizes["supplier"]),
        "part": insert_part(sizes["part"]),
        "dwdate": insert_dwdate(sizes["dwdate"]),
        "lineorder": insert_lineorder(sizes["lineorder"], sizes),
    }

    report = {}
    for name in ALL_TABLES:
        if _table_exists(name):
            hive_client.run_query(f"DROP TABLE {name}")
        hive_client.run_query(ddls[name])
        hive_client.run_query(inserts[name])
        # Statistiques de table : indispensables pour que l'estimation de lignes
        # du plan EXPLAIN (qui pilote la sévérité des conseils) soit fiable.
        try:
            hive_client.run_query(f"ANALYZE TABLE {name} COMPUTE STATISTICS")
        except Exception:  # noqa: BLE001
            pass
        report[name] = _row_count(name)
        log.info("SSB: table %s créée (%d lignes).", name, report[name])

    return {"status": "created", "scale": scale, "tables": report}


def examples():
    """Requêtes d'exemple SSB prêtes à analyser une fois les tables chargées.

    Une requête propre (jointure par clé + filtres + agrégation) et une requête
    « piège » réaliste qui déclenche plusieurs règles sur le grand schéma.
    """
    clean = (
        "SELECT d.d_year, c.c_region, SUM(lo.lo_revenue) AS revenue\n"
        "FROM lineorder lo\n"
        "JOIN dwdate d   ON lo.lo_orderdate = d.d_datekey\n"
        "JOIN customer c ON lo.lo_custkey   = c.c_custkey\n"
        "WHERE d.d_year >= 1993 AND lo.lo_discount BETWEEN 1 AND 3\n"
        "GROUP BY d.d_year, c.c_region\n"
        "ORDER BY d.d_year, c.c_region\n"
        "LIMIT 100"
    )
    trap = (
        "SELECT *\n"
        "FROM lineorder lo\n"
        "JOIN customer c ON lo.lo_custkey = c.c_custkey\n"
        "JOIN part p\n"
        "WHERE c.c_region = 'EUROPE'\n"
        "  AND year(to_date(cast(lo.lo_orderdate AS STRING))) = 1994\n"
        "ORDER BY lo.lo_revenue"
    )
    return {"ssb_clean": clean, "ssb_trap": trap}
