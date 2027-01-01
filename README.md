<div align="center">
  <img src="./frontend/public/icon.svg" width="100" alt="PattuThozhan logo">
  <h1>PattuThozhan</h1>
  <p><strong>A digital companion for Tamil Nadu's sericulture community</strong></p>
  <p>Farmer tools, local support, and market information — in Tamil and English.</p>

  <a href="https://sujith-s05.github.io/pattuthozhan/">Open the app</a>
</div>  
   
<p align="center">
  <img alt="Built with FastAPI" src="https://img.shields.io/badge/API-FastAPI-009688?style=for-the-badge&logo=fastapi&logoColor=white">
  <img alt="Built with React" src="https://img.shields.io/badge/Web-React-149ECA?style=for-the-badge&logo=react&logoColor=white">
  <img alt="MongoDB database" src="https://img.shields.io/badge/Database-MongoDB-47A248?style=for-the-badge&logo=mongodb&logoColor=white">
  <img alt="Tamil and English" src="https://img.shields.io/badge/Languages-Tamil%20%2B%20English-8B5CF6?style=for-the-badge">
</p>

PattuThozhan (TN-SeriSmart) is a bilingual web app for Tamil Nadu's bivoltine
sericulture ecosystem. It brings crop planning, farmer passbooks, DFL ordering,
market tools, and local support into one role-based workspace.

## What you can do 

| Workspace | Highlights |
| --- | --- |
| **Farmers** | Track mulberry plots and silkworm batches, follow the 28-day Crop Guard timeline, order DFLs, compare markets, coordinate transport, and view subsidies. |
| **DFL suppliers** | Review orders by delivery date, view order history, and update order status. |
| **Cocoon buyers** | Browse market information and review purchases linked to their account. |
| **Sericulture Officers** | Sign in to an administrator-created account and privately respond to farmers in their taluk cluster. |
| **Administrators** | Manage officer access and review recorded sales; admin access is configured with a backend secret. |
| **All signed-in roles** | Browse shared, read-only farmer passbooks and use Tamil or English. |

### A few product details

- **Account access:** Farmers, buyers, and suppliers register with a unique username
  and password. Officer accounts are provisioned by an administrator.
- **Batch tracking:** Add plots and batches, review active crop stages and progress,
  update a batch status, and revisit completed or failed cycles.
- **DFL orders:** Choose a future delivery date on the **5th, 10th, 15th, 20th,
  or 25th**. Suppliers see the farmer, location, quantity, and delivery date.
- **Private messages:** Farmers can contact registered suppliers and verified
  Sericulture Officers serving their taluk cluster.
- **Market and support tools:** Compare cocoon-market routes, coordinate shared
  transport from source to destination, and find subsidy information and guidance.
- **Price and grading tools:** View available cocoon-price data and use the cocoon
  image pre-grader. The pre-grader is indicative—not an official grade.

## Project structure

```text
.
├── backend/
│   ├── app/
│   │   ├── models/       Beanie documents and indexes
│   │   ├── routers/      FastAPI endpoints
│   │   ├── schemas/      Request and response models
│   │   └── services/     Price, weather, routing, and grading logic
│   ├── jobs/             Scheduled data pipelines
│   └── requirements.txt
├── frontend/             React + Vite web app
├── .github/workflows/    Pages deployment and scheduled jobs
├── render.yaml           Render API deployment blueprint
└── README.md
```

## Run locally

### 1. Configure MongoDB and environment

Start a local MongoDB instance, or use a MongoDB Atlas URI. From the repository
root, copy the example environment file:

```powershell
Copy-Item .env.example .env
```

Set `MONGODB_URI` in `.env`. Configure `ADMIN_API_KEY` if you need administrator
access. Keep real credentials in environment variables or untracked `.env` files;
never commit them.

### 2. Install and start the backend

```powershell
cd backend
python -m venv .venv
.\.venv\Scripts\Activate.ps1
pip install -r requirements.txt
python -m app.seed
uvicorn app.main:app --reload --port 8000
```

The interactive API documentation is available at
[`http://localhost:8000/api/docs`](http://localhost:8000/api/docs).

### 3. Install and start the frontend

In a second terminal:

```powershell
cd frontend
Copy-Item .env.example .env.local
npm install
npm run dev
```

Open the Vite URL shown in the terminal (usually
[`http://localhost:5173`](http://localhost:5173)). Set `VITE_API_BASE_URL` in
`.env.local` if the API is not running at the frontend's configured default.
Build the production bundle with `npm run build`.

## Deployment

- **API:** Create a Render Blueprint from `render.yaml` and configure `MONGODB_URI`
  and `ADMIN_API_KEY` in Render. Run `python -m app.seed` once against the
  production database before first use.
- **Web app:** Enable GitHub Pages with **GitHub Actions** as the source. Configure
  the Actions variable `VITE_API_BASE_URL` with the deployed API URL.
- **Scheduled jobs:** Configure the `MONGODB_URI` Actions secret. Price ingestion
  and weather updates are defined in the scheduled workflow and can also be run
  manually from the Actions tab.

Seeded prices are synthetic demo data, not official auction results. Verify current
scheme orders and eligibility with the Department of Sericulture before applying.
The subsidy navigator provides information and guidance; it does not itself submit
an application.

## Verification

Run the backend tests:

```powershell
cd backend
python -m pytest -q
```

Build the frontend:

```powershell
cd frontend
npm run build
```

## Data and account notes

- Passwords are stored as salted PBKDF2 hashes; sessions expire after 12 hours.
- The admin key is a backend secret. Do not put it in frontend configuration or
  commit it to the repository.
- Shared farmer passbooks omit direct contact details and land survey numbers.
- Seeded scheme records are illustrative until verified details are entered.
- Market coordinates are approximate town centres; confirm routes and advice with
  local officials.

---

<div align="center">
  <sub>Built for Tamil Nadu's sericulture community · தமிழ் + English</sub>
</div>
