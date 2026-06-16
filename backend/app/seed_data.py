"""Jeu de données de démonstration créé au démarrage du backend.

Trois tables analytiques classiques (clients, produits, ventes) qui permettent
de démontrer filtres, agrégations, tris et jointures — et donc de déclencher
les règles du moteur de recommandations.

Les tables sont créées au format par défaut (TextFile, non transactionnel) :
les INSERT … VALUES fonctionnent alors sans configuration ACID particulière.
L'opération est idempotente : si les tables existent déjà, on ne refait rien.
"""
import logging

from . import hive_client

log = logging.getLogger("hiveinsight.seed")

CUSTOMERS = [
    (1, "Awatef Bennani", "FR", "Premium"),
    (2, "Karim Idrissi", "MA", "Standard"),
    (3, "Sofia Rossi", "IT", "Premium"),
    (4, "Liam Murphy", "IE", "Standard"),
    (5, "Chen Wei", "CN", "Premium"),
    (6, "Amina Diallo", "SN", "Standard"),
    (7, "Lucas Silva", "BR", "Standard"),
    (8, "Emma Schmidt", "DE", "Premium"),
    (9, "Yuki Tanaka", "JP", "Standard"),
    (10, "Omar Haddad", "MA", "Premium"),
    (11, "Nora Larsen", "NO", "Standard"),
    (12, "Diego Garcia", "ES", "Premium"),
]

PRODUCTS = [
    (1, "Casque audio", "Audio", 79.90),
    (2, "Clavier mécanique", "Périphériques", 119.00),
    (3, "Souris ergonomique", "Périphériques", 49.50),
    (4, "Écran 27 pouces", "Affichage", 249.00),
    (5, "Webcam HD", "Vidéo", 64.00),
    (6, "Disque SSD 1To", "Stockage", 99.00),
    (7, "Station d'accueil", "Périphériques", 159.00),
    (8, "Microphone USB", "Audio", 89.00),
]

# (sale_id, customer_id, product_id, quantity, amount, sale_date, region)
SALES = [
    (1, 1, 4, 1, 249.00, "2024-01-12", "EU"),
    (2, 2, 3, 2, 99.00, "2024-01-15", "AFR"),
    (3, 3, 1, 1, 79.90, "2024-01-20", "EU"),
    (4, 5, 6, 3, 297.00, "2024-02-02", "ASIA"),
    (5, 1, 2, 1, 119.00, "2024-02-10", "EU"),
    (6, 7, 5, 2, 128.00, "2024-02-14", "LATAM"),
    (7, 8, 4, 1, 249.00, "2024-02-21", "EU"),
    (8, 10, 7, 1, 159.00, "2024-03-01", "AFR"),
    (9, 4, 3, 1, 49.50, "2024-03-05", "EU"),
    (10, 9, 8, 2, 178.00, "2024-03-09", "ASIA"),
    (11, 6, 1, 1, 79.90, "2024-03-12", "AFR"),
    (12, 12, 6, 1, 99.00, "2024-03-18", "EU"),
    (13, 3, 2, 1, 119.00, "2024-03-22", "EU"),
    (14, 5, 4, 2, 498.00, "2024-04-01", "ASIA"),
    (15, 11, 5, 1, 64.00, "2024-04-04", "EU"),
    (16, 8, 6, 1, 99.00, "2024-04-10", "EU"),
    (17, 2, 7, 1, 159.00, "2024-04-15", "AFR"),
    (18, 1, 8, 1, 89.00, "2024-04-20", "EU"),
    (19, 7, 1, 3, 239.70, "2024-05-02", "LATAM"),
    (20, 10, 3, 2, 99.00, "2024-05-08", "AFR"),
    (21, 12, 4, 1, 249.00, "2024-05-12", "EU"),
    (22, 5, 2, 2, 238.00, "2024-05-18", "ASIA"),
    (23, 9, 6, 1, 99.00, "2024-05-21", "ASIA"),
    (24, 3, 5, 1, 64.00, "2024-05-25", "EU"),
    (25, 4, 8, 1, 89.00, "2024-06-01", "EU"),
]

DDL = {
    "customers": """
        CREATE TABLE IF NOT EXISTS customers (
            customer_id INT,
            name        STRING,
            country     STRING,
            segment     STRING
        )
    """,
    "products": """
        CREATE TABLE IF NOT EXISTS products (
            product_id INT,
            name       STRING,
            category   STRING,
            price      DOUBLE
        )
    """,
    "sales": """
        CREATE TABLE IF NOT EXISTS sales (
            sale_id     INT,
            customer_id INT,
            product_id  INT,
            quantity    INT,
            amount      DOUBLE,
            sale_date   STRING,
            region      STRING
        )
    """,
}


def _sql_value(v):
    if isinstance(v, str):
        return "'" + v.replace("'", "''") + "'"
    return str(v)


def _values_clause(rows):
    return ", ".join("(" + ", ".join(_sql_value(v) for v in row) + ")" for row in rows)


def _existing_tables():
    _, rows = hive_client.run_query("SHOW TABLES")
    return {r[0] for r in rows}


def seed():
    """Crée et remplit les tables manquantes. Renvoie un journal des actions."""
    actions = []
    existing = _existing_tables()

    datasets = {"customers": CUSTOMERS, "products": PRODUCTS, "sales": SALES}

    for table, ddl in DDL.items():
        if table in existing:
            actions.append(f"{table}: déjà présente, ignorée")
            continue
        hive_client.run_query(ddl)
        hive_client.run_query(
            f"INSERT INTO {table} VALUES {_values_clause(datasets[table])}"
        )
        # Statistiques de table : fiabilisent l'estimation de lignes du plan,
        # qui module la sévérité des conseils d'efficacité.
        try:
            hive_client.run_query(f"ANALYZE TABLE {table} COMPUTE STATISTICS")
        except Exception:  # noqa: BLE001
            pass
        actions.append(f"{table}: créée et remplie ({len(datasets[table])} lignes)")
        log.info("Table %s initialisée.", table)

    return actions
