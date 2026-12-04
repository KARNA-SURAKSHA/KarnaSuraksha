# Step 9B — Backend Architecture and Data Consistency Investigation

**Date:** 2026-11-26  
**Project Root:** `C:\Users\askir\Downloads\Karna Suraksha RAG\KarnaSuraksha`  
**Scope:** Inspection-only analysis of FastAPI router registration, route conflicts, SQLite/Firestore data ownership, Firebase failure modes, Medical Supervisor district authorization, frontend/backend API compatibility, and regression test planning. No application files or database records were modified, and no live Groq or Firebase network calls were executed.

---

## 1. Router Registration Map

In `backend/app/main.py`, 14 routers are registered in the following exact order:

| Order | Line | Router Variable | Module | Prefix |
| :---: | :---: | :--- | :--- | :--- |
| 1 | 182 | `auth_router` | `routers.auth_router` | `/auth` |
| 2 | 189 | `locations_router` | `routers.locations` | `/locations` |
| 3 | 214 | `notification_management_router` | `routers.notification_management` | *(none)* |
| 4 | 223 | `dashboard_router` | `routers.dashboard` | *(none)* |
| 5 | 232 | `agent_router` | `routers.agent` | `/agent` |
| 6 | 241 | `admin_router` | `routers.admin` | `/admin` |
| 7 | 250 | `admin_supervisors_router` | `routers.admin_supervisors` | `/admin/supervisors` |
| 8 | 259 | `admin_report_management_router` | `routers.admin_report_management` | `/admin/report-management` |
| 9 | 268 | `medical_supervisor_router` | `routers.medical_supervisor` | `/medical` |
| 10 | 277 | `medical_router` | `routers.medical` | `/medical` |
| 11 | 286 | `medical_chat_router` | `routers.medical_chat` | `/medical-chat` |
| 12 | 295 | `home_relief_router` | `routers.home_relief` | `/home-relief` |
| 13 | 304 | `emerging_router` | `routers.emerging` | `/agent/emerging` |
| 14 | 312 | `spread_router` | `spread.router` | `/spread` |

- **Unregistered / Empty Router:** `backend/app/routers/disease_registry.py` is **0 bytes (empty)**, is not imported in `main.py`, and has **0 references** across `backend/` and `src/`.

---

## 2. Confirmed Route Conflicts and Their Actual Consequences

FastAPI/Starlette dispatches requests to the **first matching route** in registration order. Static AST inspection confirmed **17 exact `(METHOD, path)` collisions**:

### A. Notification Conflicts (`notification_management` [3] vs `dashboard` [4] & `admin` [6])
| Method & Path | Active Handler (Wins) | Shadowed Handler (Unreachable) | Consequence |
| :--- | :--- | :--- | :--- |
| `GET /notifications/{taluk_id}` | `notification_management.get_citizen_notifications` (L695) | `dashboard.get_notifications_for_taluk` (L860) | Legacy `dashboard.py` notification query is unreachable; intentional per comment in `main.py` L198–212. |
| `GET /admin/notifications` | `notification_management.list_admin_notifications` (L894) | `admin.list_notifications` (L1035) | Admin reads notifications via `notification_management.py`. |
| `POST /admin/notifications` | `notification_management.block_admin_notification_publish` (L953) | `admin.create_notification` (L1084) | **Confirmed Conflict / Behavioral Trap:** `block_admin_notification_publish` unconditionally raises `HTTP 403` (`"Administrators can only review notifications..."`). Any caller hitting `POST /admin/notifications` (such as legacy `api.createNotification` in `src/api.js`) is blocked, and `admin.create_notification` is dead code. |

### B. Medical Supervisor Conflicts (`medical_supervisor` [9] vs `medical` [10])
14 routes on `/medical` in `routers/medical_supervisor.py` shadow the identically named routes in `routers/medical.py`:
- `GET /medical/overview` (L184 vs L54)
- `GET /medical/reports` (L775 vs L1008)
- `GET /medical/monitoring` (L1367 vs L1147)
- `GET /medical/analytics` (L1580 vs L1231)
- `GET /medical/risk-map` (L1698 vs L1369)
- `GET /medical/agents` (L1859 vs L1559)
- `GET /medical/agent-issues` (L1964 vs L1627)
- `GET /medical/emerging` (L2249 vs L1724)
- `GET /medical/home-relief` (L2809 vs L2032)
- `POST /medical/home-relief` (L2878 vs L2072)
- `PATCH /medical/home-relief/{remedy_id}` (L2950 vs L2493)
- `POST /medical/home-relief/{remedy_id}/approve` (L3062 vs L2230)
- `POST /medical/home-relief/{remedy_id}/reject` (L3116 vs L2324)
- `POST /medical/home-relief/{remedy_id}/deactivate` (L3170 vs L2417)

**Consequences:**
- The 14 shadowed handlers in `routers/medical.py` are unreachable dead code, inflating maintenance surface and OpenAPI schema ambiguity.
- However, **3 routes in `routers/medical.py` are NOT shadowed** and remain live:
  1. `GET /medical/diseases` — **actively called by frontend `api.getMedicalDiseases()`** (`src/api.js:497,503`) for `MedicalSupervisorPortal.jsx`.
  2. `POST /medical/emerging/{report_id}/approve` (legacy emerging approve).
  3. `POST /medical/emerging/{report_id}/reject` (legacy emerging reject).
  Removing `medical_router` without migrating `GET /medical/diseases` into `medical_supervisor.py` would break the Medical Supervisor portal.

---

## 3. SQLite / Firestore Data Ownership Map

The application currently splits reference and operational data across **SQLite (`backend/surveillance.db`)** and **Google Cloud Firestore**:

| Entity | SQLite (`surveillance.db`) | Firestore Collection | Actual Runtime Source of Truth |
| :--- | :--- | :--- | :--- |
| **States** | `states` (1 row) | `states` | **Firestore** (`locations.py`, `reference_data.py`). |
| **Districts** | `districts` (31 rows) | `districts` | **Firestore** (`locations.py`, `reference_data.py`, `medical_supervisor.py`, `notification_management.py`). |
| **Taluks** | `taluks` (237 rows) | `taluks` | **Split:** `locations.py` & `reference_data.py` read **Firestore**; `spread/data_source.py`, `admin_supervisors.py`, `medical_supervisor.py` (`district_taluk_ids`), and `DiseaseReport` FKs read **SQLite `taluks`**. |
| **Diseases** | `diseases` (5 rows) | `diseases` | **Split:** `feature_init.py` seeds **Firestore**; `agent.py` validates against **Firestore**; `EmergingDiseaseReport.mapped_disease_id` has a SQLite FK to `diseases.id` (synced via `firestore_db.get_next_id("diseases")`). |
| **Users / Auth** | `users` (13 rows) | Firebase Auth (`firebase_uid`) | **Firebase Auth** verifies identity; **SQLite `users`** stores `role`, `is_active`, `supervisor_district_id`. |
| **Agents & Reports** | `agents` (8), `disease_reports` (161), `emerging_disease_reports` (1), `predictions` (40), `notifications` (4), `activity_logs` (6), `home_relief_*` (0) | *(None)* | **SQLite**. |

**Confirmed Risk:** Dual ownership of `states`, `districts`, `taluks`, and `diseases` means SQLite foreign keys (`User.supervisor_district_id -> districts.id`, `EmergingDiseaseReport.mapped_disease_id -> diseases.id`) can drift out of sync if Firestore is edited without updating SQLite (or vice versa).

---

## 4. Firebase Dependency and Failure Analysis

Inspected `backend/app/auth_router.py`, `backend/app/firestore_db.py`, `backend/app/feature_init.py`, and `backend/app/reference_data.py`:

1. **Startup / Import-Time Hard Requirement (`GOOGLE_APPLICATION_CREDENTIALS`):**
   - Both `routers/auth_router.py` (L23–31) and `firestore_db.py` (L13–21) call `firebase_admin.initialize_app(credentials.Certificate(cred_path))` at **module import time**, and `firestore_db.py` immediately calls `db = firestore.client()` (L23).
   - **If `GOOGLE_APPLICATION_CREDENTIALS` is missing or points to an invalid/missing file:** FastAPI **crashes on import** with `RuntimeError` or `FileNotFoundError` before `/health` or `/medical-chat` can even serve traffic.
2. **Startup Behavior When Credentials Exist but Firestore Is Unreachable / Offline:**
   - `feature_init.py` (`initialize_feature()`, L46–56) wraps `_seed_diseases_firestore()` in `try ... except Exception`, logging a startup warning so the server can still boot.
   - **Runtime Impact When Firestore Is Unavailable:**
     - `GET /locations/states`, `/locations/districts/{state_id}`, `/locations/taluks/{district_id}` fail (until `reference_data._cache` is populated).
     - `POST /agent/reports` (`_validate_report_items` in `agent.py`) fails when streaming Firestore `diseases`.
     - `medical_supervisor.py` (`supervisor_district()`) and `notification_management.py` (`_get_district()`) fail on uncached district lookups.
     - `POST /medical-chat`, `/spread/*`, `/dashboard/{taluk_id}`, and `/home-relief/*` do **not** require Firestore and continue working (assuming the app imported successfully).
   - **Note:** Live Firestore network failure behavior was deduced statically from code inspection; live Firebase outage testing was not executed.

---

## 5. Supervisor Authorization Risk Analysis

Inspected `backend/app/routers/medical_supervisor.py` (`supervisor_district()`, L37–88), `backend/app/routers/admin_supervisors.py` (`SupervisorCreate`, L32–50), and `backend/app/models.py` (`User.supervisor_district_id`, L81–86):

- **Current Database State (Verified Read-Only):** SQLite `users` has **3** `medical_supervisor` accounts (`3` active, `0` inactive), and **all 3 have `supervisor_district_id` assigned (`0` NULL)**.
- **Confirmed Authorization Defect (Design Risk):**
  - In `admin_supervisors.py`, `SupervisorCreate.district_id` is `Optional[int] = None` (L49), allowing an admin to create a Medical Supervisor with `supervisor_district_id = NULL`.
  - In `medical_supervisor.py`, `supervisor_district()` (L69–80) explicitly implements a **silent fallback**: if `user.supervisor_district_id` is `None` (or not found in Firestore), it streams Firestore `districts` and returns **Kodagu** (`doc.to_dict().get("name", "").lower() == "kodagu"`).
  - **Consequence:** Any newly created or legacy Medical Supervisor account with `supervisor_district_id = NULL` is silently granted full read/write Medical Supervisor access to **Kodagu** district instead of receiving `403 Forbidden`.
- **Secondary Risk:** Legacy `routers/medical.py` still exposes `POST /medical/emerging/{report_id}/approve` and `/reject` outside `medical_supervisor.py`; whether those legacy endpoints enforce district isolation was not fully audited line-by-line (flagged as a potential risk if called directly).

---

## 6. Frontend / Backend API Compatibility Findings

| Area | Frontend Caller | Target Endpoint | Compatibility Status & Consequence |
| :--- | :--- | :--- | :--- |
| **Medical Supervisor** | `src/api.js` (`getMedicalDiseases`, L497/503) | `GET /medical/diseases` | **Compatible only while `medical.py` remains mounted.** Removing `medical.py` without moving this endpoint to `medical_supervisor.py` will cause 404s in `MedicalSupervisorPortal.jsx`. |
| **Notifications (Admin)** | `src/api/notificationApi.js` (`getAdminNotifications`), `NotificationManager.jsx` (`mode="admin"`) | `GET /admin/notifications` | **Compatible** (read-only via `notification_management.py`). |
| **Notifications (Legacy Admin Publish)** | `src/api.js` (`createNotification`, L988) | `POST /admin/notifications` | **Incompatible / Blocked (`403`):** `notification_management.block_admin_notification_publish` intercepts `POST /admin/notifications` with `403`. |
| **Notifications (Citizen)** | `src/api/notificationApi.js`, `src/api.js` (`getNotifications`) | `GET /notifications/{taluk_id}` | **Compatible** (served by `notification_management.get_citizen_notifications`). |
| **Locations** | `src/api.js` (`getStates`, `getDistricts`, `getTaluks`) | `/locations/states`, `/locations/districts/{id}`, `/locations/taluks/{id}` | **Compatible** when Firestore is reachable; fails if Firestore is unreachable/unconfigured. |
| **Admin RBAC & Settings** | `RolesPermissions.jsx`, `Settings.jsx` | *(None)* | **Frontend-only:** `RolesPermissions.jsx` uses `localStorage` (`DEFAULT_ROLES`); `Settings.jsx` is static. |

---

## 7. Recommended Minimal Fixes in Priority Order

1. **Priority 1 — Eliminate Kodagu Fallback & Require `district_id` for Supervisors:**
   - Remove the `"kodagu"` fallback in `medical_supervisor.py:supervisor_district()` so unassigned supervisors receive `403 Forbidden`, and make `district_id: int` required in `SupervisorCreate` (`admin_supervisors.py`).
2. **Priority 2 — Consolidate `/medical` Router & Remove Dead Notification Routes:**
   - Move `GET /medical/diseases` into `medical_supervisor.py` (and verify/migrate emerging approve/reject if needed), then unregister `routers/medical.py` from `main.py`.
   - Remove shadowed `list_notifications` / `create_notification` from `admin.py` and `get_notifications_for_taluk` from `dashboard.py` (or explicitly document/deprecate `api.createNotification` in `src/api.js`), and remove empty `routers/disease_registry.py`.
3. **Priority 3 — Safeguard Hybrid SQLite/Firestore Reads with Local Fallback:**
   - Allow `reference_data.py` and `locations.py` to fall back cleanly to SQLite `states`, `districts`, `taluks`, and `diseases` when Firestore is unavailable, and lazy-guard `firestore_db.py` initialization so non-Firebase endpoints (`/health`, `/medical-chat`, `/spread/*`) do not crash at import time if credentials are absent in local/test environments.
4. **Priority 4 — Long-Term Single Source of Truth:**
   - Pick either SQLite (for relational FKs) or Firestore (with removed SQLite duplicate tables) for `states`, `districts`, `taluks`, and `diseases` to eliminate drift.

---

## 8. Regression Test Plan (Offline / Mocked)

Existing backend tests cover RAG/chatbot (`62` tests in `backend/tests/`) and the spread engine (`8` tests in `test_spread_engine.py`), but **zero** automated tests cover routers, RBAC, notifications, or Firestore degradation. Recommended focused `unittest` + FastAPI `TestClient` suite (mocking Firebase token verification and Firestore):

1. **Route Resolution (`test_router_conflicts.py`):**
   - Inspect `app.routes` to assert zero duplicate `(method, path)` pairs once consolidated, and assert `GET /medical/diseases`, `GET /notifications/{taluk_id}`, and `GET /admin/notifications` resolve to their intended handlers.
2. **Admin Notification Publishing (`test_notifications_rbac.py`):**
   - Verify `POST /admin/notifications` with mocked `admin` user returns the intended `403` (or updated policy) and `GET /admin/notifications` returns `200` for `admin` and `403` for `agent`/`medical_supervisor`.
3. **Citizen Notification Access (`test_notifications_rbac.py`):**
   - Verify `GET /notifications/{taluk_id}` succeeds without auth and returns only notifications scoped to that `taluk_id` / its district.
4. **Supervisor District Isolation (`test_supervisor_isolation.py`):**
   - Mock `get_firebase_user` with a `medical_supervisor` having `supervisor_district_id = None` and assert `403` (no Kodagu fallback); verify a supervisor assigned to District A cannot access/review District B reports.
5. **Firestore Unavailable Behavior (`test_firestore_resilience.py`):**
   - Patch `firestore_db` to raise `RuntimeError` / `ServiceUnavailable` and verify `initialize_feature()` does not crash startup, `/health` and `/medical-chat` still return `200`, and `/locations/*` degrades gracefully (or falls back to SQLite).
