# Day 6 — README, Architecture Diagram, and Demo Prep
**Date:** 2026-12-25

## Objective
Make VaultAvi easy to run, explain, and demo without adding new features.

## Deliverables & Tasks
- **Dependency Locking:** Exported exact installed packages from `backend/.venv` via `pip freeze > requirements.txt` and re-ran `pytest -v` to confirm all 20 tests still pass.
- **Containerization Prep (Optional):** Added `backend/Dockerfile` (based on `python:3.11-slim`) and `backend/.dockerignore` (`.venv`, `.env`, `__pycache__`) to prevent secrets from entering images.
- **Documentation:** Replaced root `README.md` with setup steps, pipeline summary, API table, test instructions, limitations, and future work; exported the Mermaid pipeline diagram to `docs/architecture.png` and linked it under `## Pipeline`.
- **PPT & Demo Assets:** Organized screenshots under `docs/screenshots/` (`/docs`, `POST /videos/process`, `GET /search`, pgAdmin tables, `pytest -v`, and coverage report) and pre-tested two demo videos (one tools/GitHub video, one captionless video for clean error handling).
- **Repo Hygiene & Push:** Verified no `.env` or `.venv` files are tracked/exposed on GitHub, updated `Progress/Day6.md`, and committed with `Day 6: README, diagram, docs`.

## Watchouts & Notes
- **Python Version Mismatch:** Local `pytest` ran on Python 3.15.3, whereas `Dockerfile` uses Python 3.11-slim—run `pytest -v` inside any Docker build before deploying.
- **Secret Hygiene:** If `.env` ever appears in the GitHub UI or history, untrack it immediately (`git rm -r --cached backend/.env backend/.venv`) and rotate `GEMINI_API_KEY` and `GITHUB_TOKEN`.

## Status & Next Step
- **Status:** Ready for commit/push (pending your final browser check of GitHub).
- **Next (Day 7):** PPT update, demo recording, and final talking points for your guide.