# CRM Generator

Stage-based CRM app configuration generator with strict validation, targeted repair, determinism controls, and execution checks.

## New AI Architecture (Python + React)

You now also have a clean architecture scaffold aligned to your requested stack:

- `backend/` FastAPI + Pydantic
  - Input Processing Layer
  - LLM Orchestration Layer
  - Validation Layer
  - Output Layer
- `frontend/` React + Vite
  - Prompt form
  - Allow-assumptions toggle
  - Output viewer

### Run Backend (FastAPI)

1. `cd backend`
2. `python -m venv .venv`
3. `.venv\\Scripts\\activate`
4. `pip install -r requirements.txt`
5. `uvicorn app.main:app --reload --port 8000`
6. Evaluation endpoints:
   - `GET /evaluate` (assumptions allowed)
   - `GET /evaluate-strict` (ambiguity requires clarification)
   - `GET /evaluate-repair` (forced-failure repair benchmark)
   - `GET /reliability` (adversarial + chaos + load suite)
   - `GET /policy` (operating policy and switch rules)
   - `GET /quality-gate` (single launch PASS/FAIL verdict)

### Run Frontend (React)

1. `cd frontend`
2. copy `.env.example` to `.env` (optional)
3. set `VITE_API_BASE` in `.env` if backend is not `http://localhost:8000`
4. `npm install`
5. `npm run dev`
6. Open `http://localhost:5173`

## Run

1. Use backend/frontend apps directly:
   - backend: FastAPI (`uvicorn`)
   - frontend: Vite (`npm run dev` inside `frontend`)

## Environment

- `PORT`: API port (default `3000`)
- `DATABASE_URL`: optional PostgreSQL URL
  - when set, persistence uses PostgreSQL
  - when not set, persistence uses local `.data` JSON files

## PostgreSQL Setup

1. Create a PostgreSQL database (for example `crm_generator`).
2. Run SQL from `backend/sql/schema.sql` in that database.
3. Set `DATABASE_URL` in `.env`:
   - `DATABASE_URL=postgres://user:password@host:5432/crm_generator`
4. Start server:
   - `npm start`

## API

- `POST /generate`
  - body: `{ "prompt": "Build CRM with login, contacts, dashboard..." }`
  - optional: `allowAssumptions: true` to continue on ambiguous prompts
  - returns executable config if all gates pass.
  - returns `409` with clarification questions when ambiguity/conflict is detected and assumptions are not allowed.
- `GET /evaluate`
  - runs benchmark dataset metrics (10 real + 10 edge prompts).
- `GET /evaluate-strict`
  - same dataset in strict clarification mode.
- `GET /evaluate-repair`
  - runs forced-failure repair benchmark and reports recovery rate.
- `GET /reliability`
  - runs reliability suite: adversarial, chaos, and load.
- `GET /policy`
  - returns operating mode thresholds and switching rules.
- `GET /quality-gate`
  - aggregates evaluate + repair + reliability into one launch verdict with failed-check reasons.

## LLM Control (Optional)

- Set in backend `.env`:
  - `USE_LLM=true`
  - `OPENAI_API_KEY=...`
  - optional: `OPENAI_MODEL=gpt-4o-mini`
- If LLM output is invalid/unparseable, system falls back automatically to deterministic orchestration.

## Persistence

- Generated configs are versioned in `.data/config_versions.json`.
- Audit events are written to `.data/audit_logs.json`.
- PostgreSQL-ready schema scaffold is available at `backend/sql/schema.sql`.
- With `DATABASE_URL`, data is written to PostgreSQL tables `config_versions` and `audit_logs`.
