# VaultAvi

VaultAvi ingests public videos, repositories, web pages, or user uploads, extracts
resources and claims, checks them against evidence, and saves the results in an
authenticated personal vault. The backend also provides owner-scoped keyword
search and grounded RAG answers.

## What is implemented

- Argon2 password registration/login, short-lived JWT access tokens, hashed
  rotating/revocable refresh tokens, lockout, and rate limits.
- Owner-scoped video, resource, job, collection, export, and RAG endpoints.
- Public YouTube/Instagram link jobs and validated MP4/MOV/WebM uploads.
- Public website and GitHub analysis, structured summaries, and a searchable
  content library. Video analysis compares sampled frames, speech, and captions
  when available.
- ffprobe duration validation, optional local Whisper, public YouTube captions,
  caption/audio comparison, ffmpeg scene frames, optional multilingual OCR.
- Resource extraction and existing URL/GitHub/evidence/exact-quote checks.
- Verification history, a confidence score, collections, filters, edits,
  favorites/archive, JSON/CSV export, and protected thumbnails.
- Lazy, user-scoped Gemini embeddings with cosine + lexical reciprocal-rank
  fusion and source excerpts/citations. Keyword search over saved excerpts is
  available when Gemini is unavailable.
- Optional Brave search discovers candidate links and independent sources.
  Confirm an unfamiliar site's official ownership before re-verifying its claim.
- PostgreSQL migrations, Docker/Compose, Windows scripts, and GitHub Actions.

See [docs/architecture.md](docs/architecture.md) for security boundaries and
known limitations.

## Run locally (Windows PowerShell)

From the repository root:

```powershell
py -3.12 -m venv backend\.venv312
backend\.venv312\Scripts\python.exe -m pip install -r backend\requirements.txt -r backend\requirements-media.txt
Copy-Item backend\.env.example backend\.env
```

Edit `backend\.env`. Set `DATABASE_URL` to your PostgreSQL URL,
`GEMINI_API_KEY`, and replace `JWT_SECRET_KEY` with a randomly generated value
of at least 32 characters. Optional `BRAVE_SEARCH_API_KEY` enables link discovery
and independent search. Optional `YOUTUBE_API_KEY` adds YouTube statistics and
`GITHUB_TOKEN` increases GitHub API limits. `RAG_API_KEY` is only needed for the
legacy `/knowledge` endpoints. Browser search uses the signed-in session.
Then run from the repository root (the migration runs with `backend` as its
working directory):

```powershell
Push-Location backend
try {
    .\.venv312\Scripts\python.exe -m alembic upgrade head
} finally {
    Pop-Location
}
backend\.venv312\Scripts\python.exe -m uvicorn app.main:app --app-dir backend --reload
```

In a second PowerShell window from the repository root

```powershell
Set-Location frontend
npm.cmd install
npm.cmd run dev
```

Open http://localhost:5173. Set `VITE_API_URL=http://127.0.0.1:8000/api/v1`
in `frontend/.env` if the API is hosted elsewhere.

Or, from the repository root, run the supplied scripts:

```powershell
powershell.exe -NoProfile -ExecutionPolicy Bypass -File .\backend\scripts\migrate.ps1
powershell.exe -NoProfile -ExecutionPolicy Bypass -File .\backend\scripts\test.ps1
powershell.exe -NoProfile -ExecutionPolicy Bypass -File .\backend\scripts\run.ps1
```

Swagger UI is at http://127.0.0.1:8000/docs. The app reads `backend\.env`
regardless of the current working directory. Running pytest from the root works
through the root `pytest.ini`; use the backend virtual-environment interpreter
so dependencies are consistent.

## Database and Docker Compose

For a local PostgreSQL with the pgvector extension available:

```powershell
Copy-Item .env.compose.example .env
# Edit root .env and set a strong POSTGRES_PASSWORD.
Copy-Item backend\.env.example backend\.env
# Set Gemini/JWT/RAG settings in backend\.env.
docker compose up --build
```

Compose starts PostgreSQL and the API. The migration enables the `vector`
extension when PostgreSQL supports it. The current RAG implementation still
stores embeddings as JSON; it does not yet create pgvector indexes.

## API overview

All vault endpoints require `Authorization: Bearer <access_token>`. Knowledge
RAG endpoints also require `X-Vault-API-Key: <RAG_API_KEY>`.

| Method | Endpoint | Purpose |
|---|---|---|
| POST | `/api/v1/auth/register` | Create account |
| POST | `/api/v1/auth/login` | Login and receive access/refresh tokens |
| POST | `/api/v1/auth/refresh` | Rotate refresh token |
| POST | `/api/v1/auth/logout` | Revoke refresh token |
| GET | `/api/v1/auth/me` | Current account |
| POST | `/api/v1/videos/upload` | Queue an MP4/MOV/WebM upload |
| POST | `/api/v1/videos/link` | Queue a public YouTube/Instagram Reel |
| POST | `/api/v1/content/analyze` | Queue a public video, repository, or web page |
| GET | `/api/v1/jobs/{id}` | Poll owned job status/progress |
| GET | `/api/v1/resources` | List owned resources |
| GET | `/api/v1/resources/{id}` | Resource and evidence |
| POST | `/api/v1/resources/{id}/reverify` | Add a new verification run |
| GET | `/api/v1/resources/{id}/verification-runs` | Verification history |
| PATCH/DELETE | `/api/v1/resources/{id}` | Edit or delete owned resource |
| POST/GET | `/api/v1/collections` | Create/list collections |
| GET | `/api/v1/vault/resources` | Filter and page through resources |
| GET | `/api/v1/stats`, `/api/v1/tags` | Vault statistics and tags |
| GET | `/api/v1/export.json`, `/api/v1/export.csv` | Export current user's vault |
| POST | `/api/v1/search/ask` | Grounded natural-language retrieval |
| GET | `/api/v1/search?q=...` | Existing keyword search |
| GET | `/health` | Database connectivity |

The original `/videos`, `/resources`, and `/search` paths remain available but
now also require authentication.

## Media setup (Windows)

ffmpeg/ffprobe and Tesseract are system tools, not Python packages:

1. Install a Windows FFmpeg build and add its `bin` directory to `PATH` (or set
   `FFMPEG_BIN` and `FFPROBE_BIN` in `backend\.env`).
2. Install Tesseract OCR, including English, Hindi, and Telugu language data;
   add it to `PATH` or set `TESSERACT_BIN`.
3. Install the optional Whisper dependency:
   `backend\.venv\Scripts\python.exe -m pip install -r backend\requirements-media.txt`.
4. On first transcription, faster-whisper downloads the configured model
   (`WHISPER_MODEL_SIZE=small` by default). This needs internet and disk space.

Public link intake never uses login cookies. Private/blocked/rate-limited links
fail with an upload-a-copy message. Files are stored outside a public web path
and deleted after processing; thumbnails remain private and require ownership.

## Tests and scope boundaries

Run `backend\.venv\Scripts\python.exe -m pytest -v --cov=app --cov-report=term-missing`
from the repository root. Tests mock external services; coverage is reported by
the test command, not estimated.

Current intentional follow-ups: Reddit/Hacker News community collection and
sentiment model calls, official-site discovery search, WHOIS/domain-age and
advanced scam scoring, actual pgvector/tsvector indexing, and durable workers.
Jobs use FastAPI BackgroundTasks and can remain unfinished after a process
restart. Existing Phase 1 records without an owner remain unowned and hidden by
authenticated routes; assign them explicitly before importing into an account.

## Integrated MVP

See [Execution report](docs/EXECUTION_REPORT.md) for the verified workflow, commands, database changes and limitations.
