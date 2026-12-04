# Step 9D — Medical Router Conflict Resolution

**Date:** 2026-11-26  
**Project Root:** `C:\Users\askir\Downloads\Karna Suraksha RAG\KarnaSuraksha`  
**Reference Reports:** `step_9b_backend_architecture_investigation.md`, `step_9c_supervisor_authorization_fix.md`

---

## 1. Summary

The duplicate `/medical` route registrations between `backend/app/routers/medical_supervisor.py` and the legacy `backend/app/routers/medical.py` have been resolved:

- `GET /medical/diseases` was migrated from `medical.py` into `medical_supervisor.py` with its exact Firestore query, response schema, and `supervisor_only` (`medical_supervisor` role) dependency preserved.
- `medical_router` (`app.routers.medical`) was unregistered from `backend/app/main.py`.
- All 14 shadowed `/medical` route duplicates and the 2 unused, un-isolated legacy emerging routes (`POST /medical/emerging/{report_id}/approve` and `POST /medical/emerging/{report_id}/reject`) are no longer mounted on the FastAPI application.

---

## 2. Exact Routes Migrated, Retained, and Removed

### Duplicate Route Count Before vs. After

| Metric | Before | After |
|--------|--------|-------|
| Total `/medical` route registrations (excluding `/medical-chat`) | 42 | 26 |
| Duplicate `(HTTP method, path)` pairs under `/medical` | 14 | **0** |
| `app.routers.medical` registered in `main.py` | Yes (17 routes) | **No (0 routes)** |

### Migrated to `medical_supervisor.py`

- **`GET /medical/diseases`** (`medical_diseases`)
  - **Auth:** `Depends(supervisor_only)` (`auth.require_role("medical_supervisor")`), matching `medical.py`.
  - **Response contract:** List of dicts `{"id", "name", "description", "is_active"}` streamed from Firestore `diseases` ordered by `name` (defaulting `is_active` to `True`).

### Removed / Unregistered (`app.routers.medical` unmounted from `main.py`)

1. **14 shadowed routes** (already served by `medical_supervisor.py` first in registration order):
   - `GET /medical/overview`
   - `GET /medical/reports`
   - `GET /medical/monitoring`
   - `GET /medical/analytics`
   - `GET /medical/risk-map`
   - `GET /medical/agents`
   - `GET /medical/agent-issues`
   - `GET /medical/emerging`
   - `GET /medical/home-relief`
   - `POST /medical/home-relief`
   - `PATCH /medical/home-relief/{remedy_id}`
   - `POST /medical/home-relief/{remedy_id}/approve`
   - `POST /medical/home-relief/{remedy_id}/reject`
   - `POST /medical/home-relief/{remedy_id}/deactivate`
2. **2 unused legacy emerging routes:**
   - `POST /medical/emerging/{report_id}/approve`
   - `POST /medical/emerging/{report_id}/reject`
   - **Why removed rather than migrated:** Codebase search across `src/` and `backend/` confirmed zero callers. Equivalent functionality is already implemented in `medical_supervisor.py` via `PUT /medical/emerging/{report_id}/review` (used by `src/api.js:760`), which supports `VERIFY_EXISTING`, `VERIFY_NEW`, and `REJECT` **and** enforces district isolation (`district_taluk_ids`), whereas the legacy `medical.py` routes lacked district isolation.

> Note: `backend/app/routers/medical.py` remains on disk unimported/unmounted in `main.py` as the smallest safe non-destructive consolidation; `app.routes` contains zero handlers from `app.routers.medical`.

---

## 3. Frontend Compatibility Findings

Searched all `.js`/`.jsx` files under `src/` for `/medical` references:
- `src/api.js` calls `GET /medical/diseases` via `getDiseases()` (L497) and `getMedicalDiseases()` (L503), consumed by `MedicalSupervisorPortal.jsx` (L511). Both continue to resolve to `GET /medical/diseases` with identical response shape.
- Emerging disease review in `src/api.js` (`reviewEmergingDisease`, L760) calls `PUT /medical/emerging/${reportId}/review`, which is served by `medical_supervisor.py`.
- All other `/medical/*` calls in `src/api.js` (`overview`, `reports`, `monitoring`, `analytics`, `risk-map`, `agents`, `agent-issues`, `emerging`, `home-relief*`) already resolved to `medical_supervisor.py`.
- `src/api/notificationApi.js` (`/medical/notifications`) is served by `notification_management.py` and was not modified.

---

## 4. Authorization Behavior Preserved

- `GET /medical/diseases` requires `medical_supervisor` role via `supervisor_only = auth.require_role("medical_supervisor")` (returns HTTP 403 for `citizen`, `agent`, `admin`).
- `GET /medical/emerging` and `PUT /medical/emerging/{report_id}/review` continue to enforce both `supervisor_only` and district isolation (`district_taluk_ids`), returning HTTP 404 when a supervisor attempts to review an emerging report outside their assigned district.
- Step 9C's `supervisor_district()` HTTP 403 enforcement for unassigned or invalid-district supervisors remains untouched and verified.

---

## 5. Regression Tests & Verification Results

**New test file:** `backend/tests/test_medical_router_consolidation.py` (offline, in-memory SQLite, mocked Firebase/Firestore; no live Firebase or Groq calls).

| Test | Description | Result |
|------|-------------|--------|
| `test_01_no_duplicate_medical_routes_and_legacy_router_unregistered` | Verifies 0 duplicate `(method, path)` under `/medical`, `app.routers.medical` unmounted, `GET /medical/diseases` routed to `medical_supervisor`, and legacy emerging approve/reject removed | ✅ PASS |
| `test_02_get_medical_diseases_preserves_frontend_schema` | Verifies `GET /medical/diseases` returns sorted list with `id`, `name`, `description`, `is_active` | ✅ PASS |
| `test_03_only_medical_supervisor_authorized` | Verifies `citizen`, `agent`, `admin` receive HTTP 403 while `medical_supervisor` is allowed | ✅ PASS |
| `test_04_emerging_review_verify_existing_and_reject` | Verifies `PUT /medical/emerging/{id}/review` with `VERIFY_EXISTING` and `REJECT` | ✅ PASS |
| `test_05_emerging_review_verify_new_registers_disease` | Verifies `VERIFY_NEW` registers new disease in Firestore and approves report | ✅ PASS |
| `test_06_emerging_district_isolation_enforced` | Verifies District A supervisor cannot list or review District B emerging reports (HTTP 404) | ✅ PASS |
| `test_07_existing_supervisor_overview_and_unassigned_403_intact` | Verifies `overview()` works for assigned supervisor and raises HTTP 403 for unassigned supervisor | ✅ PASS |

**Full Backend Test Suite:**
- `venv\Scripts\python.exe -m unittest discover -s "tests" -p "test_*.py" -v`: **76/76 OK** (includes 62 RAG/chatbot tests, 7 Step 9C supervisor authorization tests, 7 Step 9D router consolidation tests).
- `venv\Scripts\python.exe -m tests.test_spread_engine`: **8/8 PASS**.
- **Total:** **84/84 tests passing**.

---

## 6. Files Modified

- `backend/app/routers/medical_supervisor.py` — Added `GET /medical/diseases` (`medical_diseases`).
- `backend/app/main.py` — Removed `medical_router` import and `app.include_router(medical_router)`.
- `backend/tests/test_medical_router_consolidation.py` — Added 7 regression tests (new file).
- `medical_knowledge_base/metadata/step_9d_medical_router_consolidation.md` — This report.

---

## 7. Unresolved Issues

None. Notification routing (`/admin/notifications`, `/notifications/{taluk_id}`, `/medical/notifications`), Firebase/Firestore architecture, SQLite records, and the RAG/ChromaDB subsystem were not modified.
