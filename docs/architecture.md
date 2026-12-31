# Backend architecture and security

## Processing

Authenticated intake creates an owner-scoped video job. YouTube uses public captions first unless visual analysis is requested. When media is available, FFmpeg extracts audio and scene-change frames, faster-whisper transcribes audio, and Tesseract reads frame text. Gemini produces structured, validated resource data. The pipeline validates source URLs and timestamps, checks availability and gathers evidence before saving the video, resources and verification history in a transaction.

Jobs run through FastAPI background tasks. A server restart can interrupt a job. Temporary media is cleaned up after processing, while authenticated thumbnail access checks ownership and the private upload directory.

## Authentication and network access

Argon2id protects passwords. Short-lived JWT access tokens and rotated, hashed refresh tokens protect owned records. Login and intake routes are rate limited. URL checks reject private addresses and recheck redirects. The HTTP transport resolves public addresses at connection time and retains the hostname for TLS. Fetches have time, redirect and size limits.

## Verification

A reachable link is not a verified claim. Supported and refuted verdicts require an exact quote from an eligible source associated with the resource. Same-host and GitHub repository checks are heuristics and cannot establish official ownership for every site. Verification runs retain evidence snapshots. Community sentiment and comprehensive scam detection remain unavailable.

## Retrieval

Owner-scoped keyword queries use PostgreSQL filtering. The existing Ask feature indexes Gemini embeddings in JSON and ranks them in process together with lexical matches. It requires a configured RAG API key and Gemini access. No vector database service was added.

## Database

Alembic migrations extend the existing schema without resetting data. Legacy videos without an owner remain hidden from authenticated users. Migration 0005 replaces a global unique video index with a nonunique lookup index, retaining owner-scoped uniqueness. Back up PostgreSQL before upgrading.

See [the execution report](EXECUTION_REPORT.md) for commands, test results and limitations.
