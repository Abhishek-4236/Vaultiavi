# Day 8 — Authenticated backend foundation and video intake
## Completed
- Added Argon2 password registration/login, short-lived JWT access tokens,
  hashed rotating/revocable refresh tokens, `/me`, lockout/backoff, and
  SlowAPI rate limits.
- Added owner ids to videos, jobs, collections, and knowledge chunks; scoped
  video/resource/search/RAG routes to the current user.
- Added authenticated YouTube/public Instagram link and multipart upload
  intake, DB-backed job status/polling, size/type checks, generated private
  filenames, ffprobe duration checks, cleanup, and a lazy Whisper/OCR pipeline.
- Added caption-vs-audio warnings, scene-change extraction, optional OCR,
  URL source extraction, resource pipeline handoff, collections, resource
  customization, owner-scoped filters/stats/tags/exports, thumbnail serving,
  and verification-run snapshots.
- Added DNS-pinned public-only HTTP transport, per-hop URL checks, migration
  setup, Docker/Compose, Windows scripts, CI, architecture notes, and expanded
  tests.

## Verification
- `backend\.venv\Scripts\python.exe -m pytest -v --cov=app --cov-report=term-missing`
  from the repository root: **43 passed**, **67% overall coverage**.
- Four DeprecationWarnings remain from SlowAPI 0.1.10 using
  `asyncio.iscoroutinefunction` under the installed Python 3.15.3. `pip check`
  reports no broken dependencies.
- Fresh and simulated Phase 1 SQLite migrations both completed; OpenAPI route
  registration was checked. The PostgreSQL-specific migration path was not
  executed against a live PostgreSQL server.
- This machine has Python 3.15 only; ffmpeg, ffprobe, Tesseract, and Docker are
  not installed. Media transcription, OCR, and Docker image build were not
  executed locally.
- Community-source fetches/sentiment, external discovery, pgvector-backed
  indexes, and durable background workers remain future work; see
  `docs/architecture.md`.
