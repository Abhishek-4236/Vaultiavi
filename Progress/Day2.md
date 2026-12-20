# Day 2 — YouTube Transcript & Gemini Extraction

**Date:** 2026-12-20  
**Project:** VaultAvi  
**Status:** Complete (ready to commit & push)

## Summary
Built and verified the Day 2 backend pipeline for VaultAvi: extracting YouTube video IDs, fetching transcripts, and calling Gemini to return structured learning resources with zero invented URLs.

## Files Created / Updated
- `backend/app/api/__init__.py` (empty package init)
- `backend/app/services/__init__.py` (empty package init)
- `backend/app/utils/__init__.py` (empty package init)
- `backend/app/utils/url_validator.py` — validates and extracts 11-char video IDs from `watch`, `youtu.be`, `shorts`, `embed`, and `live` URLs
- `backend/app/services/transcript_service.py` — fetches transcripts via `youtube-transcript-api` and maps errors to `TranscriptError`
- `backend/app/api/videos.py` — added `POST /videos/transcript` and `POST /videos/extract`
- `backend/app/main.py` — registered `videos_router`
- `backend/app/schemas/__init__.py` (empty package init)
- `backend/app/schemas/resource.py` — defined `ResourceType`, `ExtractedResource`, and `ExtractionResult`
- `backend/app/services/extraction_service.py` — sends transcript to Gemini with JSON output config and validates against `ExtractionResult`

## Verification & Test Results
- **Part A (`POST /videos/transcript`):**
  - Valid captioned video (`dQw4w9WgXcQ`, `en`) → `200 OK`
  - Invalid URL (`"hello"`) → `400 Bad Request` (`"Invalid YouTube URL."`)
  - Missing language transcript (`dQw4w9WgXcQ`, `zz`) → `422 Unprocessable Content`
- **Part B (`POST /videos/extract`):**
  - Short with no tools (`https://youtube.com/shorts/uYn6gHuxm7E`) → `200 OK`, summary returned, `resources: []`
  - Tools/pack video (`https://youtu.be/tCY-pD8Q1x8`) → `200 OK`, 13 resources extracted, all `url` fields `null` (no invented links)

## Issues Fixed & Root Causes
1. **502 `API_KEY_INVALID`:** Fixed/updated `GEMINI_API_KEY` in `backend/.env` and restarted `uvicorn`.
2. **502 `404 NOT_FOUND` on `gemini-2.5-flash-lite`:** Model was unavailable for the project/setup; switched to an available Gemini model (`gemini-3.5-flash-lite`) and hard-restarted `uvicorn`.

## Notes / Next Steps
- Confirm `git status` does **not** include `backend/.env` before running `git add .`, `git commit -m "Day 2: transcript + Gemini extraction"`, and `git push`.
- If longer (20–60 min) videos get truncated, check and raise `max_transcript_chars` in `backend/app/config.py` / `backend/.env`.
- Move on to Day 3 (e.g., GitHub/claim verification or persistence).