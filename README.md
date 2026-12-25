# VaultAvi

AI-powered personal vault that extracts, verifies and stores
learning resources from YouTube videos.

## Pipeline
YouTube URL -> Transcript -> Gemini extraction -> URL/GitHub checks
-> Evidence-based claim check -> PostgreSQL vault -> Keyword search
![Architecture](docs/architecture.png)

## Features
- Extracts tools, repos, courses and links from video transcripts
- Safe URL checks (blocks private/internal addresses)
- GitHub repository metadata checks
- Claim verification with stored evidence and exact quotes
- Statuses: verified, refuted, needs_checking, not_recognized, blocked, no_url
- Tags, filters and keyword search

## Tech stack
Python, FastAPI, PostgreSQL, SQLAlchemy, Gemini API, pytest

## Setup
1. Install Python, PostgreSQL and Git
2. `cd backend`
3. `python -m venv .venv` then `.\.venv\Scripts\Activate.ps1`
4. `pip install -r requirements.txt`
5. Create the database: `CREATE DATABASE vaultiavi;`
6. Copy `.env.example` to `.env` and fill in your values
7. `uvicorn app.main:app --reload`
8. Open http://127.0.0.1:8000/docs

## API
| Method | Endpoint | What it does |
|---|---|---|
| GET | /health | Server and database check |
| POST | /videos/process | Run the full pipeline and save |
| POST | /videos/verify-claim | Check one claim against a URL |
| GET | /resources | List resources (filter by type, status, tag) |
| GET | /resources/{id} | Resource with evidence |
| GET | /search?q=... | Keyword search |
| GET | /videos/{id}/resources | Resources from one video |

## Tests
`pytest -v` (20 tests, no internet or Gemini needed)

## Limitations
- YouTube only, and only videos that have captions
- "Reachable" does not prove a claim; only evidence-backed claims become "verified"
- Pricing pages that load with JavaScript may not be readable
- Keyword search only (no semantic search yet)

## Future work
Whisper for videos without captions, OCR, pgvector semantic search,
RAG chatbot, React frontend, users and sharing.