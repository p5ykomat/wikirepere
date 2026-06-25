# CLAUDE.md

This file provides guidance to Claude Code (claude.ai/code) when working with code in this repository.

## What This Project Is

Wikimetron is a Wikipedia Content Intelligence Platform that analyzes Wikipedia pages and produces composite sensitivity/risk scores. Users input page titles or URLs, pick a date range and language, and receive Heat Risk, Quality Risk, and Behaviour Risk scores (max 15/28/21 pts, total max 64) backed by 27 individual metrics.

## Commands

### Docker (primary workflow)
```bash
make install   # Install frontend npm + backend pip deps locally
make start     # docker-compose up -d (API :8200, UI :8300)
make stop      # docker-compose down
make clean     # Remove containers and volumes
make logs      # Stream logs from all services
make test      # pytest (backend) + npm test (frontend)
```

### Local development without Docker
```bash
# Backend
cd backend && pip install -r requirements.txt
uvicorn main:app --reload --port 8000

# Frontend
cd frontend && npm install
npm start      # Dev server on :3000
npm run build  # Production bundle
```

### Deploy
```bash
./deploy.sh    # rsync + docker-compose rebuild on remote server (set REMOTE_HOST in deploy.sh)
```

## Architecture

### Services (docker-compose)
| Service | Port | Role |
|---------|------|------|
| wikimetron-api | 8200 | FastAPI backend |
| wikimetron-ui | 8300 | React + Nginx (proxies /api/ → backend) |
| postgres | internal | Result persistence |
| redis | internal | Wikimedia API response caching |

### Request Flow
1. User submits pages + date range + language on `ConfigurationPage`
2. `services/api.js` posts to `POST /api/analyze` → backend returns a `taskId`
3. Frontend polls `GET /api/tasks/{taskId}` until complete
4. Backend `pipeline.py` orchestrates 27 metric modules in parallel batches (`DEFAULT_BATCH_SIZE=2`)
5. Each metric hits Wikimedia APIs (MediaWiki Action API, REST API, Inference API) or local CSVs
6. Scores are aggregated, stored in PostgreSQL, returned as JSON
7. `ResultsPage` renders scores, charts (Recharts), and exportable reports (CSV/Excel/PDF)

### Backend (`backend/`)
- **`main.py`** — FastAPI app: 6 endpoints (`/api/analyze`, `/api/tasks/{id}`, `/api/detect-language`, `/api/pageviews`, `/api/edit-timeseries`, `/api/supported-languages`)
- **`pipeline.py`** — Core orchestrator: language grouping, batch splitting, parallel execution via `ThreadPoolExecutor`, score aggregation
- **`metrics/`** — One file per metric (e.g., `pageviews.py`, `adq.py`, `protection.py`, `revert.py`). Each returns a `Dict[str, float]` or `Tuple[Dict, details]`. All accept a `lang` parameter.
- **`blacklist.csv`, `faux_nez.csv`** — Local data files consumed by some metrics

### Frontend (`frontend/src/`)
- **`App.js`** — Central state (`analysisState` object: idle → loading → completed)
- **`MainPage.jsx`** — Switches between ConfigurationPage and ResultsPage based on state
- **`ConfigurationPage.jsx`** — Input form; language auto-detected from Wikipedia URLs or selectable manually
- **`ResultsPage.jsx`** — Score cards, MetricsDisplay, ScoreBreakdown charts, PageviewsChart, EditTimeseriesChart, export buttons
- **`services/api.js`** — API client: validation, URL parsing, language detection calls, timeseries fetching

### Scoring Weights
- **Heat Risk** (max 15): views spike, edit spike, revert probability (ML model), protection, talk page activity
- **Quality Risk** (max 28): suspicious sources, featured article status, citation gaps, staleness, editor concentration, add/delete ratio
- **Behaviour Risk** (max 21): sockpuppets, anonymity ratio, contributor concentration, sporadicity, user balance

### Key Data Model
```python
@dataclass
class PageInfo:
    original_input: str   # Raw user input
    clean_title: str      # Normalized title
    language: str         # e.g. "fr", "en"
    unique_key: str       # "Title___Language" for dedup
```

## Environment Variables
Copy `.env.example` to `.env`. Key vars: `POSTGRES_*` (DB credentials), `REDIS_URL`, `REDIS_PASSWORD`, and `CORS_ORIGINS` (comma-separated production origins, e.g. `http://your-server:8300`).

## Adding a New Metric
1. Create `backend/metrics/my_metric.py` returning `Dict[str, float]`
2. Import and call it in `pipeline.py` within the appropriate risk batch
3. Add its weight to the score aggregation block in `pipeline.py`
4. Expose the result key in the API response and add a display entry in `ResultsPage`
