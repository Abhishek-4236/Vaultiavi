# Day 10 - Live database and media repair

- Backed up PostgreSQL and verified the backup with `pg_restore --list` before migrating.
- Applied Alembic through `0002_repair_legacy_jobs`. Added missing intake and knowledge ownership columns. Live dashboard and vault queries now succeed for all three accounts.
- One legacy video has no owner and remains private. Assign ownership only after identifying its rightful account.
- Installed a separate Python 3.12 environment, local FFmpeg tools and the Whisper small model under ignored directories. Pinned PyAV 16.1.0 for compatibility.
- Verified local transcription of a generated test clip through the actual video service. The live API health endpoint returned 200.
- Use `backend/scripts/run-media.ps1` to start the backend with these local tools. Tesseract OCR remains unavailable. Full video extraction and grounded answers still depend on the configured Gemini service.

## Day 11 - Integrated frontend and processing verification

- Completed transcript-first YouTube analysis with optional media processing, structured provenance, safe claim labels and processing checks.
- Applied PostgreSQL migrations 0003–0005 after backing up the database. Fixed the legacy global video index that blocked multiple owners.
- Verified the supplied YouTube link against live PostgreSQL and ran an isolated Chrome flow with a generated speech clip, link result, resource detail, collection and populated Ask.
- Verified local Whisper, FFmpeg and Tesseract on generated media. Build, lint and backend tests passed.
- See docs/EXECUTION_REPORT.md for exact commands, results and remaining limitations.
