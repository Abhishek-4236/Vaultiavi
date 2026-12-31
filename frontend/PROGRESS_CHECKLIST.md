# Frontend progress

| Page | Status | Notes |
| --- | --- | --- |
| Register / Login | Done | Validation, token refresh, protected routes and logout tested in Chrome. |
| Dashboard | Done | Real counts and recent saved videos/resources. |
| Add Video | Done | Upload and link intake, progress polling, errors and duplicate handling. A generated speech clip and the supplied YouTube link passed in Playwright. Public access can vary. |
| Video Result | Done | Summary, metadata, actual processing steps, warnings, caption comparison when available and authenticated thumbnail. Caption-only runs skip media checks. |
| Resource detail | Limited | Evidence, labels, confidence, provenance, history, edits, re-verification and deletion. Community collection and comprehensive scam signals are unavailable. |
| Vault | Done | Server-side keyword filtering, category, label, tag, collection, confidence and date filters, sorting, pagination and exports. |
| Collections | Done | Create, rename, delete and add/remove resources. Creation tested in Chrome. |
| Ask | Limited | Populated grounded answer and video matches tested in Chrome. Requires configured RAG key and Gemini access. |

The API tools page exposes additional supported operations. See docs/EXECUTION_REPORT.md for the full test results and limitations.
