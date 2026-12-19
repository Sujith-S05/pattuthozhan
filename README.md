# PattuThozhan (TN-SeriSmart)

Bilingual (Tamil + English) web app for Tamil Nadu's bivoltine sericulture ecosystem.

Build status: **Phase 1 of 4 - backend foundation** (models, indexes, seed data, core API).

| Phase | Scope |
|-------|-------|
| 1 | Repo layout, `.env.example`, Beanie + PyMongo Async setup, all MongoDB models/indexes, seed script, FastAPI core with health + Farmer/Passbook CRUD |
| 2 | 3-tier cocoon price pipeline, Net-Profit Router + Transport Share, Open-Meteo weather worker + instar rule engine |
| 3 | React (Vite) + Tailwind bilingual frontend for GitHub Pages |
| 4 | Subsidy UI, AI cocoon pre-grader, GitHub Actions + Render config, end-to-end checklist |

## Repository layout

```
pattuthozhan/
├── .env.example
├── .gitignore
├── README.md
├── backend/
│   ├── requirements.txt
│   ├── app/
│   │   ├── main.py            FastAPI app, CORS, error handlers
│   │   ├── config.py          settings from env / .env
│   │   ├── db.py              AsyncMongoClient + init_beanie
│   │   ├── seed.py            python -m app.seed
│   │   ├── constants.py
│   │   ├── data/              taluk_clusters, cocoon_markets, schemes, instar_schedule (JSON)
│   │   ├── models/            Beanie documents + indexes (8 collections)
│   │   ├── schemas/           API request/response models
│   │   ├── routers/           health, reference, farmers
│   │   ├── services/          reference_data, price_rules, schedule, demo_prices
│   │   └── utils/time.py
│   ├── jobs/                  standalone CLI jobs (Phase 2)
│   └── scripts/verify_phase1.py
├── frontend/                  (Phase 3)
├── .github/workflows/         (Phase 4)
└── render.yaml                (Phase 4)
```

## Run Phase 1 locally

```bash
# 1. MongoDB (pick one)
docker run -d --name pattu-mongo -p 27017:27017 mongo:7
#    or install MongoDB Community, or use an Atlas M0 URI in MONGODB_URI

# 2. Environment file (repo root)
cp .env.example .env              # Windows PowerShell: Copy-Item .env.example .env

# 3. Python environment
cd backend
python -m venv .venv
source .venv/bin/activate         # Windows PowerShell: .venv\Scripts\Activate.ps1
pip install -r requirements.txt

# 4. Seed and run
python -m app.seed
uvicorn app.main:app --reload --port 8000

# 5. In a second terminal (same venv, inside backend/)
python -m scripts.verify_phase1
```

Interactive API docs: http://localhost:8000/api/docs

## Notes

* Calendar dates are stored as `YYYY-MM-DD` strings; instants are UTC datetimes.
* Seeded cocoon prices are **synthetic demo data** (tagged `SEED_DEMO_V1`), not official auction results.
* Seeded schemes are **illustrative**: `verified` is `false` and `go_number` is empty until an admin enters the real G.O. details.
* Market coordinates are approximate town centres; refine them against the official directory.
