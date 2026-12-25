# Day 4 — PostgreSQL Vault, Tags, and Keyword Search
**Date:** 2026-12-25

## What We Built
- **`backend/app/models/__init__.py` & `backend/app/models/vault.py`**
  - Added SQLAlchemy models and relationships for `Video`, `Resource`, `Tag`, `VerificationEvidence`, and the `resource_tags` association table.
  - Stored `transcript` and `summary` directly on `Video` for simplicity.
- **`backend/app/services/resource_service.py`**
  - Added `save_video()` with rollback safety, normalized tag deduplication, and evidence persistence.
  - Added `resource_to_dict()` and `video_to_dict()` serializers.
- **`backend/app/api/resources.py`**
  - Added `GET /resources` (filtering by `type`, `status`, `tag`, plus `limit`/`offset`).
  - Added `GET /resources/{resource_id}` (with `evidence`).
  - Added `GET /search` (case-insensitive keyword search across resource fields and tags).
  - Added `GET /videos/{video_id}` and `GET /videos/{video_id}/resources`.
- **`backend/app/main.py`**
  - Registered `resources_router`, called `Base.metadata.create_all(bind=engine)`, and updated `GET /health` to verify PostgreSQL connectivity.
- **`backend/app/api/videos.py`**
  - Added `POST /videos/process` with duplicate `youtube_video_id` detection (`already_processed`) and full pipeline persistence (`completed`).

## Verification & Testing
- `GET /health` → `200 OK` with database connected.
- `POST /videos/process` (first & repeat call) → persisted video/resources and deduplicated without creating duplicate rows.
- `GET /resources` & `GET /resources/1` → returned saved records and evidence array (`[]` when no URL was present to verify).
- `GET /search?q=github` → matched saved resources; `GET /search?q=zzzzzz` → `count: 0`; `GET /resources/9999` → `404`.
- Confirmed tables exist in PostgreSQL (`vaultiavi` → `public`).