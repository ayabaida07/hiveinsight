# HiveInsight

**An open-source web studio for profiling, explaining, and optimizing Apache Hive queries.**

HiveInsight runs a HiveQL query against a real Apache Hive 4 engine, captures the
genuine `EXPLAIN` plan, evaluates the query against a transparent rule-based engine,
computes a fully decomposed 0–100 optimization score, and proposes safe,
semantics-preserving rewrites whose benefit can be measured. It is aimed at
teaching and practitioner onboarding, where making the *reasoning* visible matters
more than silently rewriting queries.

The whole platform (frontend + backend + a real Hive engine) starts with a single
`docker compose up` — no cloud account and no cluster required.

---

## Architecture

Three containers orchestrated by one Docker Compose file:

| Tier | Container | Technology |
|------|-----------|------------|
| Presentation | `frontend` | React 18 + Vite, served by Nginx (reverse proxy for `/api`) |
| Application | `backend` | Python 3.11 + FastAPI (analysis, rules, scoring, rewriter) |
| Data & execution | `hive` | Apache Hive 4.0.1 / Tez, HiveServer2, embedded metastore |

The backend talks to HiveServer2 over Thrift (PyHive, NOSASL mode).

---

## Requirements

- **Docker Desktop ≥ 4.37.1** (or Docker Engine + Compose v2)
- ~3 GB of free disk space
- No other local dependency — everything runs in containers.

---

## Quick start

```bash
git clone https://github.com/<your-account>/hiveinsight.git
cd hiveinsight
docker compose up --build
```

Then:

1. Wait **~2–4 minutes** on the first run. The banner turns to **“Hive Connected”**
   once HiveServer2 is up; the backend then seeds a small demo star instantly and
   generates the **Star Schema Benchmark (SSB)** dataset in the background
   (the sidebar shows *“Building SSB…”*).
2. Open the UI at **http://localhost:5173**
   (interactive API docs: **http://localhost:8000/docs**).
3. When the `lineorder` table appears under **Tables**, open the **Studio**, pick an
   `SSB · …` example, and click **Analyze Query**.

Stop the stack with `docker compose down`.

> If a port is already in use (`5173`, `8000`, or `10000`), change the mapping in
> `docker-compose.yml`.

---

## Datasets

- **Star Schema Benchmark (SSB)** — the main dataset, generated entirely inside Hive
  at startup (no external `dbgen` binary). Fact table `lineorder` with dimensions
  `customer`, `supplier`, `part`, `dwdate`. Volume is controlled by the scale factor
  `SSB_SCALE` (default `0.05` ≈ 300,000 `lineorder` rows; up to `0.5` ≈ 3M).
- **Demo star** — a tiny `customers` / `products` / `sales` schema seeded instantly so
  the app is usable while SSB builds.

Rebuild SSB at another scale from the **Tables** panel (*Reload SSB dataset*) or via
the API:

```bash
curl -X POST "http://localhost:8000/api/ssb/load?scale=0.5"
curl "http://localhost:8000/api/ssb/status"
```

---

## Features

- **Studio** — HiveQL editor, decomposed optimization score, execution metrics,
  execution plan, recommendations with the exact offending fragment, the proposed
  optimized query, and a result preview. Pin a baseline for a before/after comparison.
- **Balanced scoring** — objective *correctness* defects (e.g. a Cartesian join) are
  penalized regardless of data size, while *efficiency* opportunities are weighted by
  the data volume the plan estimates (high/medium/low impact), so reading a whole small
  table is not treated as a fault.
- **Data** — per-column statistics (distinct, nulls, min/max) and a row preview.
- **Schema** — the SSB star schema as an entity–relationship diagram.
- **Dashboard / History / Rules** — score trends, reusable past analyses with favorites,
  and the full catalogue of detection rules.

---

## REST API (selected)

| Method | Endpoint | Purpose |
|--------|----------|---------|
| `GET`  | `/api/health` | Hive connectivity + seed status |
| `GET`  | `/api/tables` | Table catalogue |
| `POST` | `/api/analyze` | Profile + score + recommend + rewrite a query |
| `GET`  | `/api/rules` | Rule catalogue |
| `POST` | `/api/ssb/load?scale=` | (Re)build the SSB dataset |
| `GET`  | `/api/ssb/status` | SSB build progress |

Full interactive documentation at `/docs` (OpenAPI/Swagger).

---

## Project structure

```
hiveinsight/
├── docker-compose.yml        # one-command orchestration of the 3 containers
├── README.md
├── LICENSE
├── backend/                  # FastAPI service
│   ├── Dockerfile
│   ├── requirements.txt
│   └── app/
│       ├── main.py           # API endpoints + startup bootstrap
│       ├── hive_client.py    # HiveServer2 connectivity (PyHive / Thrift)
│       ├── profiler.py       # EXPLAIN parsing + timed execution
│       ├── recommender.py    # rule engine + balanced scoring
│       ├── optimizer.py      # conservative, semantics-preserving rewriter
│       ├── explorer.py       # per-table statistics
│       ├── ssb_seed.py       # Star Schema Benchmark generator (server-side)
│       ├── benchmark.py      # large-volume data generator
│       └── seed_data.py      # demo tables
└── frontend/                 # React + Vite SPA
    ├── Dockerfile
    ├── package.json
    └── src/
        ├── App.jsx
        ├── api.js
        └── components/       # Studio, MetricsPanel, Recommendations, PlanView, …
```

---

## Configuration

| Variable | Default | Meaning |
|----------|---------|---------|
| `SSB_SCALE` | `0.05` | SSB scale factor (0.001–0.5); ≈ 6,000,000 × scale `lineorder` rows |

---

## License

Released under the **MIT License** — see [`LICENSE`](LICENSE).

---

## Citation

If you use HiveInsight in academic work, please cite the SoftwareX article:

> A. Baida, S. Lakhtiri, J. Ibnolkabir, M. Hanine, *HiveInsight: An Open-Source Web
> Studio for Profiling, Explaining, and Optimizing Apache Hive Queries*, SoftwareX (2026).

---

## Acknowledgments

Developed at the National School of Applied Sciences of El Jadida (ENSA El Jadida),
Chouaïb Doukkali University, Morocco.
