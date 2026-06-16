"""Pont entre le backend Python et HiveServer2 (protocole Thrift via PyHive).

On ouvre une connexion par opération : c'est simple, sans état partagé, et cela
évite les connexions "mortes" qui traînent. Pour une charge de démonstration
c'est largement suffisant et beaucoup plus robuste qu'un pool maison.
"""
import time
import logging
from contextlib import contextmanager

from pyhive import hive

from . import config

log = logging.getLogger("hiveinsight.hive")


def get_connection():
    """Ouvre une nouvelle connexion HiveServer2."""
    return hive.Connection(
        host=config.HIVE_HOST,
        port=config.HIVE_PORT,
        username=config.HIVE_USER,
        database=config.HIVE_DATABASE,
        auth=config.HIVE_AUTH,
    )


@contextmanager
def cursor():
    """Fournit un curseur et garantit la fermeture propre de la connexion."""
    conn = get_connection()
    cur = conn.cursor()
    try:
        yield cur
    finally:
        try:
            cur.close()
        finally:
            conn.close()


def run_query(sql):
    """Exécute une requête et renvoie (colonnes, lignes).

    `colonnes` est une liste de noms ; `lignes` une liste de tuples.
    """
    with cursor() as cur:
        cur.execute(sql)
        if cur.description:
            columns = [d[0] for d in cur.description]
            rows = cur.fetchall()
        else:
            columns, rows = [], []
    return columns, rows


def explain(sql):
    """Renvoie le plan d'exécution EXPLAIN sous forme de lignes de texte."""
    with cursor() as cur:
        cur.execute("EXPLAIN " + sql)
        rows = cur.fetchall()
    return [r[0] for r in rows if r and r[0] is not None]


def wait_for_hive(timeout=240, delay=5):
    """Boucle d'attente : renvoie True dès que Hive répond, False si timeout."""
    start = time.time()
    while time.time() - start < timeout:
        try:
            with cursor() as cur:
                cur.execute("SHOW DATABASES")
                cur.fetchall()
            log.info("HiveServer2 est prêt.")
            return True
        except Exception as exc:  # noqa: BLE001
            log.info("HiveServer2 pas encore prêt (%s). Nouvel essai...", exc)
            time.sleep(delay)
    return False


def is_alive():
    """Test rapide de disponibilité (utilisé par /api/health)."""
    try:
        with cursor() as cur:
            cur.execute("SHOW DATABASES")
            cur.fetchall()
        return True
    except Exception:  # noqa: BLE001
        return False
