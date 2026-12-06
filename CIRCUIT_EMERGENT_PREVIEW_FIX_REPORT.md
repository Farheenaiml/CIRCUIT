# CIRCUIT Emergent Preview Fix Report

## Summary

**Root cause:** The data-driven page content could not load because the frontend was configured to call a stale preview API origin. Independently, the backend failed during startup because a transaction helper truth-tested a Motor database object, which raises `NotImplementedError`. The frontend shell could render, while page data was unavailable.

Both causes were corrected without changing frontend source or design. The frontend now uses the preview's same-origin `/api` proxy, and the backend is explicitly configured for SQLite demo mode.

## Root-cause evidence

- The backend startup log recorded `NotImplementedError: Database objects do not implement truth value testing or bool()` at `database = db or get_db()`, followed by `Application startup failed`.
- The transaction helper now selects the passed database using `db is not None`; the active backend starts successfully.
- Before correction, browser API requests targeted a stale preview origin. The configured preview's same-origin requests now return HTTP 200.
- Browser inspection after the fixes showed the Ingestion page's upload form and registered datasets. The Assets page displayed seeded assets, and Investigations displayed its case list.
- Browser page-error inspection returned no JavaScript page errors.

## Runtime and database

- **Preview:** Private hosted preview environment.
- **Process manager:** Supervisor. Backend and frontend processes were both `RUNNING`.
- **Backend startup:** Uvicorn via Supervisor, listening on port 8001 with reload enabled.
- **Frontend startup:** Vite via Supervisor on port 3000.
- **Active backend:** SQLite, confirmed by `/api/system/config`; `/api/health` returned `{"status":"ok","database":"ok",...}`.
- **SQLite path:** `/app/backend/storage/circuit_demo.sqlite3`; the file exists and is covered by `backend/.gitignore`.
- **Configuration:** `backend/.env` explicitly sets `DATABASE_BACKEND=sqlite` and `SQLITE_DATABASE_PATH=/app/backend/storage/circuit_demo.sqlite3`. `frontend/.env` leaves `REACT_APP_BACKEND_URL` blank so API requests use same-origin `/api`.
- MongoDB was not accessed by the application workflow or used for writes. The Supervisor-managed Mongo daemon may exist independently; its presence does not indicate application use.

## Fixes and files

Phase 2 changes:

- `backend/app/core/db.py` — avoid truth-testing database objects when choosing a transaction database.
- `backend/tests/test_sqlite_persistence.py` — regression coverage for explicitly selecting a database object.
- `backend/.env` — select SQLite demo mode and the storage path.
- `frontend/.env` — use the preview's same-origin API proxy.
- `frontend/src/lib/api.ts` — follow-up hardening described below.

The worktree also contains the Phase 1 SQLite implementation and its tests/reports, including `backend/app/core/sqlite.py`, ingestion/database service updates, and `CIRCUIT_EMERGENT_BACKEND_AUDIT.md` and `CIRCUIT_EMERGENT_SQLITE_PHASE1_REPORT.md`.

## Follow-up hardening for the user's preview URL

The user later confirmed they were viewing a different preview origin from the one recorded during the initial check. The confirmed runtime configuration already returned HTTP 200 for health, dashboard, assets, ingestion, and investigations, and browser rechecks rendered data on all tested pages. No blank page could be reproduced during the follow-up.

To prevent a stale `REACT_APP_BACKEND_URL` from directing any Emergent preview to a different host in future, `frontend/src/lib/api.ts` now forces relative `/api` requests on `*.preview.emergentagent.com`. The configured backend URL remains in effect on non-preview hosts. This changes API host selection only; it does not change page markup or design.

## Follow-up fix for blank route content

The user's screenshot showed the app shell and `API online` while the page body was empty. Live API endpoints were healthy, page data returned HTTP 200, and the browser reported no JavaScript page errors. The application uses lazy-loaded route components, but its outer Suspense boundary in `frontend/src/App.tsx` had `fallback={null}`, which explicitly renders no content while a route is still loading.

Changed that fallback to the existing `LoadingSkeleton`. The first-frame screenshot of the live Ingestion route then showed the skeleton instead of a blank body; after the route loaded, the upload form and dataset list appeared. The existing page-level fallback and route error boundary remain in place. No page layout, styling, or design was changed.

## Follow-up fix for blank content after sidebar clicks

The user clarified that the blank state occurred after clicking sidebar sections. Browser reproduction showed the outgoing page disappeared during `AnimatePresence mode="wait"`, then the new route's `<motion.main>` started at `opacity: 0`. An immediate screenshot after clicking Assets was blank, although its page data had loaded; after the transition, the content appeared. This was a route-transition visibility gap, not an API failure.

Changed `frontend/src/lib/motion.ts` so route containers keep `opacity: 1` during enter and exit, retaining the existing short vertical movement. With the visible Suspense skeleton from the preceding fix, route navigation no longer hides all main content while waiting for the new route. Browser clicks to Assets, Ingestion, and Dashboard were verified; the main content's computed opacity remained `1`, page data rendered, and page errors were absent.

## Verification results

| Check | Result | Evidence |
|---|---|---|
| Backend starts under Supervisor | **PASS — Executed successfully.** | Backend `RUNNING`; startup log reports application startup complete. |
| SQLite explicitly active | **PASS — Executed successfully.** | Live system-config endpoint reports `SQLite`; health endpoint reports database `ok`. |
| Health and preview API proxy | **PASS — Executed successfully.** | Live `/api/health`, `/api/assets`, `/api/ingestion/datasets`, `/api/investigations`, and `/api/dashboard/summary` returned HTTP 200. |
| Ingestion page browser render | **PASS — Executed successfully.** | Live page showed upload form and registered seeded and uploaded datasets. |
| Assets and Investigations browser render | **PASS — Executed successfully.** | Assets showed the seeded asset registry; Investigations showed three case files. |
| Homepage and Dashboard browser render | **PASS — Executed successfully.** | Both pages were opened and rendered in the live preview; dashboard showed its seeded summary. |
| CSV upload and dataset metadata | **PASS — Executed successfully.** | Browser upload created synthetic dataset `DS-FBCDF346` (433 rows). Upload returned HTTP 201. |
| Dataset versioning and refresh | **PASS — Executed successfully.** | Version 2 was created; versions 1 and 2 remained independently retrievable after refresh. Their recorded hashes matched. |
| Anomaly detection | **PASS — Executed successfully.** | Robust Z run `RUN-F6A040D0` and case-linked run `RUN-E72B61ED` were created via the preview API. |
| Deterministic RCA and citations | **PASS — Executed successfully.** | RCA `RCA-B0D540AE` returned ranked hypotheses; maintenance evidence included `MR-4471` and `MR-4533`. Citation resolution returned HTTP 200. |
| Investigation persistence | **PASS — Executed successfully.** | RCA and detector records were retrievable for investigation `INV-2026-0142`. |
| Invalid CSV rejection | **PASS — Executed successfully.** | CSV without a timestamp column returned HTTP 422 with structured error code `no_timestamp_column`. |
| Browser runtime exceptions | **PASS — Executed successfully.** | Browser page-error query was empty on the verified Ingestion page. Console showed Vite reconnect/debug messages but no critical runtime exception. |
| Backend targeted tests | **PASS — Executed successfully.** | 19 targeted tests passed for SQLite persistence, CSV profiling, detection, and deterministic RCA. |
| Follow-up frontend build | **PASS — Executed successfully.** | `yarn build` from `frontend/` completed TypeScript checking and Vite production build. |
| User-provided preview URL pages | **PASS — Executed successfully.** | Homepage, Dashboard, Assets, Ingestion, and Investigations rendered data at the confirmed URL; API traffic used that same origin and returned HTTP 200. |
| Blank route loading state | **PASS — Executed successfully.** | Live Ingestion first-frame screenshot showed the existing loading skeleton; after load, form and dataset records rendered. |
| Sidebar click navigation | **PASS — Executed successfully.** | Clicks to Assets, Ingestion, and Dashboard retained visible main content and rendered expected data; computed main opacity was `1`; no page errors. |
| Frontend design unchanged | **PASS — Executed successfully.** | Changes are limited to API origin selection, the existing loading skeleton during route loads, and keeping route-transition opacity visible; no page layout or styling was changed. |
| Persistence across an application restart after the Phase 2 upload | **NOT TESTED — Not attempted.** | The uploaded records were verified after a page refresh. Prior Phase 1 tests verified SQLite persistence across a local process restart. |

## Remaining blockers and manual steps

- No manual step is required to see the corrected preview while these workspace services and environment files remain active.
- The upload and demo investigation records are stored in the workspace-local SQLite file. Their persistence after workspace teardown, recreation, or redeployment is **BLOCKED — Unable to establish** from this preview session; confirm Emergent's storage-volume persistence policy before relying on them.
- This is demo verification, not production-readiness validation.
