"""API REST de HiveInsight (FastAPI).

Routes :
    GET  /api/health   -> état de la connexion Hive
    GET  /api/tables   -> tables disponibles et leurs colonnes
    POST /api/analyze  -> profilage + recommandations d'une requête HiveQL
    POST /api/seed     -> (re)création des données de démonstration

Documentation interactive auto-générée : http://localhost:8000/docs
"""
import logging
import re
import threading
from contextlib import asynccontextmanager

from fastapi import FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware

from . import hive_client, profiler, recommender, optimizer, explorer, benchmark, seed_data, ssb_seed
from .models import AnalyzeRequest

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s [%(levelname)s] %(name)s: %(message)s",
)
log = logging.getLogger("hiveinsight")


@asynccontextmanager
async def lifespan(_app: FastAPI):
    # Démarrage : on lance l'attente de Hive + le seeding en arrière-plan pour
    # ne pas bloquer le serveur web. (Remplace l'ancien @app.on_event("startup"),
    # déprécié dans les versions récentes de FastAPI/Starlette.)
    threading.Thread(target=_bootstrap, daemon=True).start()
    yield


app = FastAPI(
    title="HiveInsight API",
    version="1.0.0",
    description="Studio de profilage et d'optimisation de requêtes Apache Hive.",
    lifespan=lifespan,
)

# CORS ouvert : utile en développement (frontend lancé séparément).
# En production, le frontend passe par le proxy Nginx (même origine).
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_methods=["*"],
    allow_headers=["*"],
)

STATE = {"hive_ready": False, "seeded": False}

# État de la génération du jeu Star Schema Benchmark (chargé à la demande).
SSB_STATE = {"building": False, "ready": False, "report": None, "error": None}


def _humanize_hive_error(exc):
    """Extrait le message lisible d'une erreur Hive (au lieu du dump Thrift brut)."""
    text = str(exc)
    m = re.search(r'errorMessage="([^"]+)"', text)
    if m:
        msg = m.group(1)
        # On retire le préfixe technique récurrent.
        msg = msg.replace("Error while compiling statement: FAILED:", "").strip()
        return msg
    return text


def _bootstrap():
    """Attend Hive, crée les données de démo, puis génère le jeu SSB principal."""
    log.info("Attente de HiveServer2…")
    if hive_client.wait_for_hive(timeout=300):
        STATE["hive_ready"] = True
        try:
            actions = seed_data.seed()
            STATE["seeded"] = True
            log.info("Données de démonstration prêtes : %s", actions)
        except Exception as exc:  # noqa: BLE001
            log.warning("Échec de l'initialisation des données : %s", exc)
        # SSB est le jeu de données principal : on le génère automatiquement au
        # démarrage (en arrière-plan, après le seed démo qui est instantané).
        _build_ssb(ssb_seed.DEFAULT_SCALE)
    else:
        log.error("HiveServer2 n'a pas répondu dans le délai imparti.")


@app.get("/api/health")
def health():
    """État de santé : connexion Hive + données initialisées."""
    alive = hive_client.is_alive()
    STATE["hive_ready"] = alive
    return {
        "status": "ok" if alive else "connecting",
        "hive_connected": alive,
        "seeded": STATE["seeded"],
    }


@app.get("/api/tables")
def tables():
    """Liste les tables disponibles avec le détail de leurs colonnes."""
    if not hive_client.is_alive():
        raise HTTPException(status_code=503, detail="HiveServer2 is not available yet.")
    try:
        _, rows = hive_client.run_query("SHOW TABLES")
        names = [r[0] for r in rows]
        result = []
        for name in names:
            columns = []
            try:
                _, desc = hive_client.run_query(f"DESCRIBE {name}")
                for d in desc:
                    col = (d[0] or "").strip()
                    if not col or col.startswith("#"):
                        continue
                    columns.append({"name": col, "type": (d[1] or "").strip()})
            except Exception:  # noqa: BLE001
                pass
            result.append({"name": name, "columns": columns})
        return {"tables": result}
    except Exception as exc:  # noqa: BLE001
        raise HTTPException(status_code=503, detail=f"Hive error: {exc}")


@app.post("/api/analyze")
def analyze(req: AnalyzeRequest):
    """Profile une requête et renvoie métriques, plan et recommandations."""
    sql = req.query.strip().rstrip(";").strip()
    if not sql:
        raise HTTPException(status_code=400, detail="The query is empty.")
    if not hive_client.is_alive():
        raise HTTPException(status_code=503, detail="HiveServer2 is not available yet.")

    try:
        profile = profiler.profile_query(sql)
    except Exception as exc:  # noqa: BLE001
        # Erreur de syntaxe / table inexistante : on renvoie un message clair.
        raise HTTPException(status_code=400, detail=_humanize_hive_error(exc))

    reco = recommender.analyze(sql, profile.get("plan"))

    # Proposition de requête optimisée (transformations sûres uniquement).
    def _columns(table):
        try:
            _, desc = hive_client.run_query(f"DESCRIBE {table}")
            cols = []
            for d in desc:
                c = (d[0] or "").strip()
                if not c or c.startswith("#"):
                    break
                cols.append(c)
            return cols
        except Exception:  # noqa: BLE001
            return []

    finding_ids = [f["id"] for f in reco["findings"]]
    optimization = optimizer.build_optimized(sql, finding_ids, _columns)

    return {
        "query": sql,
        "profile": profile,
        "recommendations": reco,
        "optimization": optimization,
    }


@app.get("/api/rules")
def rules_catalog():
    """Catalogue des règles d'optimisation (module Référentiel)."""
    return {"rules": recommender.RULES_CATALOG}


@app.get("/api/table/{name}")
def table_detail(name: str):
    """Détail d'une table : aperçu des lignes et statistiques par colonne."""
    if not hive_client.is_alive():
        raise HTTPException(status_code=503, detail="HiveServer2 is not available yet.")
    _, rows = hive_client.run_query("SHOW TABLES")
    if name not in {r[0] for r in rows}:
        raise HTTPException(status_code=404, detail="Unknown table.")
    try:
        return explorer.table_detail(name)
    except Exception as exc:  # noqa: BLE001
        raise HTTPException(status_code=500, detail=_humanize_hive_error(exc))


@app.post("/api/benchmark")
def run_benchmark(target_rows: int = 1_000_000, runs: int = 3):
    """Génère un grand volume puis chronomètre requête cartésienne vs optimisée.

    À grande échelle, le gain de temps de l'optimisation devient mesurable et
    reproductible (médiane sur `runs` exécutions).
    """
    if not hive_client.is_alive():
        raise HTTPException(status_code=503, detail="HiveServer2 is not available yet.")
    target_rows = max(1000, min(target_rows, 5_000_000))
    runs = max(1, min(runs, 5))
    try:
        return benchmark.run(target_rows=target_rows, runs=runs)
    except Exception as exc:  # noqa: BLE001
        raise HTTPException(status_code=500, detail=_humanize_hive_error(exc))


@app.post("/api/benchmark/generate")
def generate_volume(target_rows: int = 1_000_000):
    """Génère uniquement la grande table `sales_big` (sans chronométrage)."""
    if not hive_client.is_alive():
        raise HTTPException(status_code=503, detail="HiveServer2 is not available yet.")
    target_rows = max(1000, min(target_rows, 5_000_000))
    try:
        return benchmark.generate(target_rows=target_rows)
    except Exception as exc:  # noqa: BLE001
        raise HTTPException(status_code=500, detail=_humanize_hive_error(exc))


def _build_ssb(scale):
    """Génère le jeu SSB en arrière-plan et met à jour SSB_STATE."""
    SSB_STATE.update(building=True, error=None)
    try:
        report = ssb_seed.build(scale=scale)
        SSB_STATE.update(building=False, ready=True, report=report)
        log.info("SSB prêt : %s", report)
    except Exception as exc:  # noqa: BLE001
        SSB_STATE.update(building=False, error=_humanize_hive_error(exc))
        log.warning("Échec de la génération SSB : %s", exc)


@app.post("/api/ssb/load")
def ssb_load(scale: float = ssb_seed.DEFAULT_SCALE):
    """Lance (en arrière-plan) la génération du Star Schema Benchmark.

    `scale` est le facteur d'échelle SSB (0.001–0.5). 0.05 ≈ 300 000 lignes de
    faits. La génération tourne côté Hive ; suivez l'avancement via /api/ssb/status.
    """
    if not hive_client.is_alive():
        raise HTTPException(status_code=503, detail="HiveServer2 is not available yet.")
    if SSB_STATE["building"]:
        return {"status": "building", **SSB_STATE}
    scale = max(0.001, min(float(scale), 0.5))
    threading.Thread(target=_build_ssb, args=(scale,), daemon=True).start()
    return {"status": "started", "scale": scale}


@app.get("/api/ssb/status")
def ssb_status():
    """État de la génération SSB (building / ready / error)."""
    return SSB_STATE


@app.get("/api/ssb/queries")
def ssb_queries():
    """Requêtes d'exemple SSB (une propre, une « piège ») à analyser."""
    return ssb_seed.examples()


@app.post("/api/seed")
def reseed():
    """Recrée les tables de démonstration manquantes."""
    if not hive_client.is_alive():
        raise HTTPException(status_code=503, detail="HiveServer2 is not available yet.")
    try:
        actions = seed_data.seed()
        STATE["seeded"] = True
        return {"log": actions}
    except Exception as exc:  # noqa: BLE001
        raise HTTPException(status_code=500, detail=f"Error during initialization: {exc}")
