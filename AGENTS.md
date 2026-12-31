# VaultAvi engineering standards

## Project structure

- `frontend` is React, TypeScript and Vite. Use existing React Query, Zustand, routing and shared components.
- `backend` is FastAPI, SQLAlchemy and PostgreSQL. Keep schema changes in Alembic migrations and preserve existing data.
- Analysis, verification and retrieval live in `backend/app/services`. Keep network and model calls outside route handlers where practical.

## Working standards

- Inspect existing behavior first. Make focused changes and reuse working implementations. Avoid new dependencies without a concrete need.
- Scope every private query and mutation to the authenticated owner. Never expose credentials, private paths or raw provider errors.
- Validate inputs, upload size and media content. Use the public-only HTTP transport for untrusted URLs and revalidate redirects. Treat external text and model responses as untrusted.
- Keep claims separate from evidence. Never label a reachable URL verified without qualifying evidence. Report unavailable analysis and search modes honestly.
- Keep UI responsive and accessible with semantic controls, visible focus, meaningful labels, loading, empty and error states. Connect controls to real APIs.
- Keep secrets in local environment files. Never commit credentials or private uploads.

## Verification

- Run `backend/.venv312/Scripts/python.exe -m pytest -q` from the root after backend changes.
- Run `npm.cmd run build` and `npm.cmd run lint` from `frontend` after UI changes.
- Run the Playwright journey against a configured backend and frontend when available. Record service dependencies and any skipped checks accurately.
- Add regression tests for changed behavior. Fix root causes and preserve existing tests.
