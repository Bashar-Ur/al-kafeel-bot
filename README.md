# بوت الكفيل — Al-Kafeel Bot

AI-powered student-affairs chatbot. Arabic is the primary language; English questions are supported as well. This repository is a monorepo: FastAPI backend, React (Vite) frontend, and a FAQ knowledge base.

Phase 1 delivers the backend process, configuration, and SQL schema. The chat UI, authentication, and RAG pipeline come in later phases.

## Layout

```
backend/          FastAPI app, SQLAlchemy models, Alembic migrations, tests
frontend/src/     React app (scaffolded in a later phase)
data/             FAQ workbook and, later, the vector index
scripts/          One-off maintenance scripts
.env.example      Every environment variable the project uses
docker-compose.yml  Optional PostgreSQL
```

## Defaults chosen for this phase

- Python 3.12 (any 3.11+ is fine).
- SQLite file at `backend/al_kafeel.db`. Relative SQLite paths in `DATABASE_URL` resolve from the repository root. PostgreSQL or MySQL is a one-line URL change; drivers are already in `requirements.txt`.
- Integer primary keys.
- Access tokens last 60 minutes; refresh tokens last 7 days. Auth itself is not implemented yet.
- Embeddings (later): `sentence-transformers/paraphrase-multilingual-MiniLM-L12-v2`.
- Retrieval (later): top 5 chunks, similarity threshold 0.35.
- `GET /api/health` includes `service_ar` so the JSON encoding can be checked without a database.

## Setup (PowerShell)

From the repository root:

```powershell
py -3.12 -m venv backend\.venv
backend\.venv\Scripts\python.exe -m pip install -r backend\requirements.txt
Copy-Item .env.example .env
```

Apply migrations and start the API (run these from `backend/` so Alembic finds `alembic.ini`):

```powershell
cd backend
.\.venv\Scripts\python.exe -m alembic upgrade head
.\.venv\Scripts\python.exe -m uvicorn app.main:app --host 127.0.0.1 --port 8000
```

Health check:

```powershell
Invoke-RestMethod http://127.0.0.1:8000/api/health
```

Tests:

```powershell
cd backend
.\.venv\Scripts\python.exe -m pytest
```

Optional PostgreSQL (the app keeps using SQLite until you change `DATABASE_URL`):

```powershell
docker compose up -d postgres
```

```
DATABASE_URL=postgresql+psycopg://alkafeel:alkafeel@localhost:5432/alkafeel
```

## UTF-8

API responses use `application/json; charset=utf-8` and do not escape Arabic into `\uXXXX`. SQLite databases are UTF-8. JSON columns are serialized with `ensure_ascii=False`. The test `tests/test_arabic_storage.py` writes Arabic questions, answers, citations, and feedback, reads the bytes back from the database file, and checks cascade deletes.
