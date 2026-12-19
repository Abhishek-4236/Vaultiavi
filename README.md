# VaultAvi

AI-powered personal vault that extracts, verifies and stores
learning resources from YouTube videos.

## What it does
YouTube URL -> Transcript -> Gemini extraction -> Verification
-> PostgreSQL vault -> Keyword search

## Tech stack
Python 3.11, FastAPI, PostgreSQL, SQLAlchemy, Gemini API

## How to run (backend)
1. cd backend
2. python -m venv .venv
3. .\.venv\Scripts\Activate.ps1
4. pip install -r requirements.txt
5. Copy .env.example to .env and fill in your values
6. uvicorn app.main:app --reload
7. Open http://127.0.0.1:8000/docs

## Status
See progress/PROGRESS.md