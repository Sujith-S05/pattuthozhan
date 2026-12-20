# PattuThozhan (TN-SeriSmart)

Bilingual (Tamil + English) web app for Tamil Nadu's bivoltine sericulture ecosystem.

Build status: **Phases 1-4 complete**, with invite-only farmer/buyer accounts, private admin access, and sale histories added.

| Phase | Scope |
|-------|-------|
| 1 | Repo layout, `.env.example`, Beanie + PyMongo Async setup, all MongoDB models/indexes, seed script, FastAPI core with health + Farmer/Passbook CRUD |
| 2 | 3-tier cocoon price pipeline, Net-Profit Router + Transport Share, Open-Meteo weather worker + instar rule engine |
| 3 | React (Vite) + Tailwind bilingual frontend for GitHub Pages, using HashRouter and a repository-aware Vite base |
| 4 | Subsidy UI, AI cocoon pre-grader, GitHub Actions + Render config, end-to-end verification |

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
│   │   ├── models/            Beanie documents + indexes
│   │   ├── schemas/           API request/response models
│   │   ├── routers/           health, reference, farmers, prices, markets, schemes, vision
│   │   ├── services/          price/weather rules, routing, ingestion, eligibility, grading
│   │   └── utils/time.py
│   ├── jobs/                  standalone CLI jobs (Phase 2)
│   └── scripts/verify_phase1.py
├── frontend/                  React + Vite + Tailwind farmer app (Phase 3)
├── .github/workflows/
│   ├── deploy-pages.yml
│   └── scheduled-pipelines.yml
└── render.yaml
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

## Run Phase 3 locally

Start MongoDB and the backend using the steps above. In a second terminal:

```bash
cd frontend
cp .env.example .env.local    # Windows PowerShell: Copy-Item .env.example .env.local
npm install
npm run dev
```

Open the Vite URL (normally http://localhost:5173). To verify the production bundle, run
`npm run build` from `frontend/`. The frontend uses `HashRouter`; in GitHub Actions, `vite.config.js`
derives the Pages asset base from `GITHUB_REPOSITORY`. Set `VITE_API_BASE_URL` to the backend URL
in the Pages build environment.

## Phase 4: deployment and decision tools

The subsidy navigator checks the connected farmer passbook against active `schemes` documents.
Seed rules marked `verified: false` are only indicative; verify current G.O. details with the
Department of Sericulture before applying. The cocoon pre-grader uses Roboflow when both
`ROBOFLOW_API_KEY` and `ROBOFLOW_MODEL_ID` are configured. Without a key, it returns a clearly
labeled deterministic image heuristic, not a trained or official grade. Roboflow class labels
must identify good/healthy cocoons or defects (for example `good_cocoon` and `defective_cocoon`).

For local admin price entry, configure `ADMIN_API_KEY` in the root or `backend/.env` and restart
FastAPI. Sign in through the Admin role to use the Rate Desk and Admin console. Keep real keys in
environment variables or untracked `.env` files; never commit them.

### Deployment configuration

* **Render API:** create a Blueprint from `render.yaml`; provide `MONGODB_URI` and `ADMIN_API_KEY`
  in the Render dashboard. The blueprint defaults CORS to `https://sujith-s05.github.io`; adjust
  `CORS_ORIGINS` if the Pages owner or custom domain differs.
  Before first use, run `python -m app.seed` once from `backend/` with the Atlas URI configured.
  Seeded prices are synthetic demo data and are labeled as such; they are not official auction rates.
* **GitHub Pages:** enable Pages with **GitHub Actions** as the source, then add the repository
  Actions variable `VITE_API_BASE_URL` with the deployed Render API URL (for example,
  `https://pattuthozhan-api.onrender.com`). The deploy workflow fails early when it is missing.
* **Scheduled jobs:** add the `MONGODB_URI` Actions secret and `TN_SERI_PRICE_URL` Actions
  variable to an accessible daily bulletin. `MONGODB_DB_NAME` is optional. Price ingestion fails
  clearly when no public bulletin URL is configured; use the protected admin upload when the
  government portal is not anonymously accessible. Weather runs every six hours; price ingestion
  runs at 12:30 UTC (6:00 PM IST). Both can also be started manually from the Actions tab.

### End-to-end verification checklist

1. Start MongoDB, seed reference data and demo prices, then run FastAPI and Vite locally.
2. Sign in as Admin, invite a farmer and a buyer, then sign in to each using OTP. In development
   mode, use the OTP returned by the local API. Verify Tamil/English and complete the farmer profile.
3. Check the Crop Guard schedule and Tamil speech control; verify that market routes show ranked
   results and stale-price indicators.
4. Create a transport share, confirm it appears in the board, and join it from another farmer account.
5. Submit a valid manual rate in the Rate Desk, record a farmer sale with the invited buyer's phone,
   then confirm that the buyer sees only that purchase and Admin sees all sales.
6. Run the subsidy check and confirm that matches, unmet rules, and unverified-scheme warnings
   are displayed from database records.
7. Upload a JPEG/PNG/WebP tray image. Without Roboflow credentials, confirm the result is labeled
   as demo; with valid credentials and supported model classes, confirm the model result and market
   floor-price reference.
8. Check `GET /api/health`, `GET /api/health?deep=true`, then configure Render and Pages and verify
   the deployed API URL, CORS origin, Pages routes, and both manually dispatched scheduled jobs.

## Account access and sale history

Farmer and buyer accounts are invite-only. Admins sign in with the backend `ADMIN_API_KEY`, then
create phone invitations in **Admin console**. Farmers and buyers request a five-minute SMS OTP
for their invited phone number and complete their own profile after verification. Admin invitations
expire after seven days. Existing farmer profiles must also be invited before their owner can sign in.

For real OTP delivery, set `MSG91_AUTH_KEY` and `MSG91_TEMPLATE_ID` on the backend; the template
must support the six-digit OTP message. Never place MSG91 credentials in frontend variables.
Local testing can use `DEV_OTP_MODE=true` with `APP_ENV=development`; the API returns a visible
development-only OTP. Do not enable development OTP mode in production. Sessions expire after
12 hours and are revoked on sign-out.

Farmers can record their own sale transactions. Entering the phone number of an invited buyer links
the sale to that buyer account; buyers can view only their linked purchases, while admins can review
all sales. Sale fields include auction date, market, cocoon variety, weight, and rate. Market and
price browsing remains available to both farmer and buyer roles.

## Notes

* Calendar dates are stored as `YYYY-MM-DD` strings; instants are UTC datetimes.
* Seeded cocoon prices are **synthetic demo data** (tagged `SEED_DEMO_V1`), not official auction results.
* Seeded schemes are **illustrative**: `verified` is `false` and `go_number` is empty until an admin enters the real G.O. details.
* Market coordinates are approximate town centres; refine them against the official directory.
