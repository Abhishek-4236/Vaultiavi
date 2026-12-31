# VaultAvi execution report

## Outcome

The local application runs against PostgreSQL. The supplied YouTube Short completed through public captions, Gemini extraction, storage, search and resource detail on the live API. An isolated browser run also completed a generated speech-video upload, a real link submission, collection creation, a populated Ask response and logout. No new paid service was added.

The MVP is usable for the tested paths. Public media downloads, caption availability and provider quotas vary. See the limitations below before presenting it as production-ready.

## Starting point and completed work

The repository already contained FastAPI routes, authentication, SQLAlchemy models, verification and retrieval services, migrations, and a partially completed React demo. Existing files and database records were preserved.

This work completed transcript-first YouTube processing, optional media analysis, local Whisper and OCR integration, source and timestamp provenance, structured extraction metadata, conservative claim labels, owned video listing and search filters. The demo shows processing checks and distinguishes skipped steps from completed steps. It supports uploads, links, resource editing and re-verification, collections, export and grounded search.

## Architecture

The browser uses React, Vite, Tailwind, React Router, TanStack Query, Axios and Zustand. FastAPI authenticates requests and scopes records to their owner. Intake creates a job; a background task retrieves public captions first for YouTube or processes uploaded/requested media using FFmpeg, Whisper and Tesseract. Gemini returns Pydantic-validated structured data. URL checks use restricted public-address HTTP transport, followed by evidence collection and claim evaluation. SQLAlchemy persists videos, resources, evidence and verification history in PostgreSQL. Search uses owner-scoped keyword filtering and the existing Gemini embedding retrieval for Ask.

Reachability alone never gives a verified stamp. A supported or refuted claim requires an exact quote in a source classified as official for the resource. Host and repository checks are conservative heuristics and cannot establish that every website is genuinely official. Extraction confidence is a model estimate, separate from claim verification.

## Database and migrations

Existing tables include users, refresh_tokens, videos, resources, verification_evidence, verification_runs, tags, resource_tags, collections, collection_resources, video_jobs and knowledge_chunks. Existing unowned legacy videos remain private.

- 0003 adds video processing steps.
- 0004 adds optional analysis metadata and resource provenance fields, plus intake options.
- 0005 replaces the legacy globally unique video ID index with a nonunique lookup index. The existing owner/platform/video constraint remains in place.

All three migrations were applied to the live PostgreSQL database. Before 0005, a custom-format backup was made under the ignored backend/.tools/backups directory and validated with pg_restore --list. No tables were dropped or reset. The live smoke tests created test accounts and saved records.

## API

All paths below are relative to /api/v1. The authoritative contract is /openapi.json on the backend.

| Area | Routes |
| --- | --- |
| Authentication | POST /auth/register, /auth/login, /auth/refresh, /auth/logout; GET /auth/me |
| Intake | POST /videos/upload, /videos/link; GET /jobs/{id} |
| Videos | GET /videos, /videos/{id}, /videos/{id}/resources, /videos/{id}/thumbnail; DELETE /videos/{id} |
| Vault | GET /stats, /vault/resources, /resources, /resources/{id}, /tags, /search, /export.json, /export.csv; PATCH or DELETE /resources/{id} |
| Verification | POST /resources/{id}/reverify or /verify; GET /resources/{id}/verification-runs |
| Collections | GET or POST /collections; GET, PATCH or DELETE /collections/{id}; POST or DELETE /collections/{id}/resources/{resource_id} |
| Ask | POST /search/ask, /knowledge/ask, /knowledge/index |
| Existing utilities | POST /videos/transcript, /videos/extract, /videos/verify, /videos/verify-claim, /videos/check-url, /videos/process |

## Run locally on Windows

Start PostgreSQL first. Configure backend/.env from backend/.env.example with the database URL, JWT secret, Gemini key and RAG API key. Never commit .env. The Ask page accepts the configured RAG key in memory for its request. The backend needs FFmpeg and ffprobe on PATH, Tesseract for OCR, and the optional local Whisper model for media analysis.

From the repository root, the already provisioned machine can start the backend in one PowerShell window

~~~powershell
& .\backend\scripts\run-media.ps1
~~~

In a second window

~~~powershell
Set-Location frontend
if (-not (Test-Path .env)) { Copy-Item .env.example .env }
npm.cmd install
npm.cmd run dev
~~~

Open http://localhost:5173. API documentation is at http://127.0.0.1:8000/docs.

For a fresh Python environment, install Python 3.12 and run the following from the root. Configure the media tools separately or use the transcript-first path without them.

~~~powershell
Set-Location backend
py -3.12 -m venv .venv312
.\.venv312\Scripts\python.exe -m pip install -r requirements.txt -r requirements-media.txt
if (-not (Test-Path .env)) { Copy-Item .env.example .env }
# Edit .env before continuing.
.\.venv312\Scripts\python.exe -m alembic upgrade head
.\.venv312\Scripts\python.exe -m uvicorn app.main:app --host 127.0.0.1 --port 8000
~~~

The run-media script expects the machine's ignored backend/.tools FFmpeg and Whisper directories. On another machine, use the normal Uvicorn command with FFmpeg, ffprobe and Tesseract configured in .env or PATH. Back up an existing database before upgrading.

## Verification performed

- Backend pytest suite passed all 49 tests on the final revision.
- Frontend production build and lint passed.
- Playwright passed one full browser flow on the final revision using an isolated temporary SQLite database, real Gemini configuration, a generated speech clip and the supplied public YouTube URL. Screenshots are in docs/frontend-screenshots/real-flow. The successful run included a resource detail and a populated Ask answer. A retest exposed a login-refresh race, which was fixed before the final passing run.
- The real PostgreSQL smoke workflow completed video 4 with one resource, a saved summary and successful search/detail requests. An earlier attempt exposed the legacy unique index, which migration 0005 repaired.
- Direct PostgreSQL inspection confirmed the migration version and saved video/resource. That particular resource had no URL and therefore zero evidence rows. A separate live GitHub check retrieved repository metadata and README evidence; the sample claim received needs_review because no qualifying quote was returned.
- Local Whisper transcription and FFmpeg/Tesseract OCR and thumbnail extraction were exercised with generated media. The OCR test exposed an FFmpeg option incompatibility which was fixed.

Run checks from the root

~~~powershell
Set-Location backend
.\.venv312\Scripts\python.exe -m pytest -q
Set-Location ..\frontend
npm.cmd run build
npm.cmd run lint
~~~

To repeat the isolated browser flow from the root, install Playwright Chromium with npx.cmd playwright install chromium from frontend or set PLAYWRIGHT_CHROME_PATH to Chrome. The optional URL and upload path make the test require a successful real result. This invokes the configured Gemini service.

~~~powershell
$env:VAULTA_TEST_VIDEO_URL = 'https://youtube.com/shorts/wXc_OZS5FmM'
$env:VAULTA_TEST_UPLOAD_PATH = (Resolve-Path 'backend/.tools/media-check/check.mp4').Path
.\backend\.venv312\Scripts\python.exe frontend/scripts/run-real-flow.py
~~~

Use a locally generated or authorized clip for VAULTA_TEST_UPLOAD_PATH. To exercise PostgreSQL directly, run the following against the running backend. It creates a persistent test account and records.

~~~powershell
.\backend\.venv312\Scripts\python.exe backend/scripts/smoke_workflow.py --url 'https://youtube.com/shorts/wXc_OZS5FmM'
~~~

## Limitations and remaining work

- Instagram Reel downloads are best effort and depend on public access. A successful Instagram download was not established.
- YouTube caption-only results skip Whisper, OCR and download. Their audio/caption agreement remains unknown. Visual analysis can fail when the platform blocks streams.
- Community sentiment collection, comprehensive scam detection and independent official-domain discovery are not implemented. The UI identifies unavailable signals.
- The existing Ask service requires RAG_API_KEY and Gemini access. It uses JSON embeddings and in-process ranking, which is appropriate for a small demo. The existing API key is required in addition to account authentication.
- Background tasks are in-process and do not automatically resume after a server restart. No production queue is configured.
- Historical records can lack provenance. Extraction confidence and timestamps are shown only when available. A model estimate cannot establish factual correctness.
- Provider access, rate limits and public video availability can prevent a repeat run. No new credentials are required on the tested machine, but a fresh installation needs the configured services described above.

## Changed areas

Backend models, schemas, intake, vault and search routes, extraction, media processing, evidence evaluation and resource persistence were updated. Migrations 0003–0005, smoke tooling and tests were added. Frontend pages, resource cards, API handling, styles, Playwright flow and progress checklist were updated. See git status for the full working tree, including changes that predated this work. No commits or pushes were made.

Key paths include backend/app/models/vault.py, backend/app/schemas/resource.py, backend/app/api/{intake,vault,resources}.py, backend/app/services/{video_job_service,extraction_service,resource_service,evidence_service,transcript_service}.py, backend/alembic/versions, backend/tests, backend/scripts, frontend/src, frontend/e2e, frontend/scripts, frontend/PROGRESS_CHECKLIST.md and Progress/Day9.md.

## Three-minute demo

1. **0:00–0:30** Sign in and show the dashboard counts. Explain that a working link alone does not verify a claim.
2. **0:30–1:10** Open Add a video, select Video link and submit the supplied YouTube Short. Show the progress and explain that public captions are used first.
3. **1:10–1:50** Open the saved result. Show processing checks, the summary and a resource. Open its evidence and verification history. Explain any skipped media checks.
4. **1:50–2:25** Search the vault, apply a label filter, then add a resource to a collection.
5. **2:25–3:00** Ask a question about the saved resource, show the grounded sources, then sign out. If the provider is slow, open the previously saved result while the new job runs.

Suggested commit message: `Complete transcript-first VaultAvi workflow and verify demo`.

## Visual and link checks

New link submissions request audio and frame analysis by default. The model receives up to eight sampled video frames and a separately fetched platform cover when available. OCR, speech and subtitles provide additional link candidates. A post caption is compared separately from subtitles.

The result records content type, observed differences, frame timestamps and follow/comment requests. Directly detected links are checked for reachability. Model-read links are candidates whose spelling should be checked. A hidden link cannot be recovered from a private message or inferred from a follow request. If media access fails, the result identifies the checks that were skipped.

Resource editing accepts a source URL and claim for re-verification. Changing either clears the previous verdict. An accessible URL alone never gives a verified stamp. Official ownership is still assessed using the existing source-host heuristic, and a missing source requires review.

The backend suite passed 51 tests. A generated silent video was analyzed with the real Gemini image input, FFmpeg and OCR. The test detected its on-screen link and follow request and correctly returned a non-verified status for the reachable link. The frontend build and lint passed.
