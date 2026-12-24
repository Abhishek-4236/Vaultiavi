# Day 3 — Evidence-Based Claim Verification
**Date:** 2026-12-24

## What We Built
- **`backend/app/schemas/evidence.py`**
  - Added `EvidenceItem` (`source_url`, `evidence_type`, `evidence_text`, `collected_at`).
  - Added `ClaimVerdict` (`verdict`: `supported | refuted | needs_review`, `confidence`, `explanation`, `quote`).
- **`backend/app/services/evidence_service.py`**
  - Added HTML-to-text parser (`_TextExtractor`, `html_to_text`) and keyword snippet extraction (`relevant_snippets`).
  - Added safe page downloader (`fetch_text`) with redirect checks, size limit, and `check_safety()` validation.
  - Added `collect_evidence()` to pull GitHub metadata/READMEs or webpage + `/pricing` text.
  - Added `judge_claim()` using Gemini (`gemini-3.5-flash-lite`) with JSON output and guardrails:
    - Downgrades firm verdicts to `needs_review` if the exact quote is missing from the collected evidence.
    - Caps confidence for `needs_review` (≤ 0.5), short evidence (< 200 chars, ≤ 0.6), and single-source evidence (≤ 0.8).
- **`backend/app/api/videos.py`**
  - Added `POST /videos/verify-claim` (`ClaimRequest`: `url`, `claim`).
  - Added `POST /videos/verify` (`TranscriptRequest`) connecting resource extraction, URL verification, evidence collection, and claim judging (capped at 10 resources).
  - Added `POST /videos/check-url` (`UrlRequest`: `url`) for quick URL safety/status testing.

## Issues Found & Fixed
- **Empty evidence on GitHub repos (`301 Moved Permanently`):** `tiangolo/fastapi` redirects to `fastapi/fastapi`, and `httpx.get()` does not follow redirects by default. Added `follow_redirects=True` to the GitHub API requests in `evidence_service.py` and `verification_service.py`.
- **GitHub API rate limits / auth:** Generated a free classic GitHub PAT (no scopes) and configured `GITHUB_TOKEN` in `backend/.env`. Verified it loads via `app.config.settings`.
- **Swagger UI test quirk:** Markdown-formatted URLs (e.g., `[http://...](http://...)`) got blocked by the scheme check rather than the loopback/SSRF check—re-tested with plain URL strings.

## Verification & Testing
- Confirmed Uvicorn starts cleanly and all endpoints appear in Swagger UI (`/videos/transcript`, `/videos/extract`, `/videos/verify`, `/videos/verify-claim`, `/videos/check-url`, `/health`).
- Confirmed `POST /videos/verify-claim` on `https://github.com/tiangolo/fastapi` with `"this is open source"` returns `200 OK`, collects GitHub metadata + README evidence, and gives `"verdict": "supported"` with `"quote": "License: MIT."`.

## Next Steps
- Complete the remaining `/videos/verify-claim` test matrix (`$50/month` claim, `example.com`, a tool with a pricing page, and `127.0.0.1:8000/health`).
- Run a full end-to-end test on `POST /videos/verify` with a tools video.
- Verify `backend/.env` is ignored by Git before committing.