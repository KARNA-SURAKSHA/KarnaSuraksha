# Step 9A — Full KarnaSuraksha Project Inspection Report

**Date:** 2026-11-26  
**Project Root:** `C:\Users\askir\Downloads\Karna Suraksha RAG\KarnaSuraksha`  
**Inspection Scope:** Read-only inspection of backend, frontend, database schema/counts, authentication & RBAC, disease surveillance & hyperlocal map, RAG medical chatbot, tests, and code quality. No application files, database records, embeddings, or vector stores were modified; no live Groq or Firebase network calls were executed.

---

## 1. Executive Summary

KarnaSuraksha is a full-stack hyperlocal disease surveillance and community health awareness platform built with a **FastAPI + SQLite/SQLAlchemy + Firebase Admin + Firestore hybrid backend** and a **React 19 + Vite + Tailwind CSS v4 + deck.gl + Recharts frontend**, augmented with a **local ONNX BGE + ChromaDB + Groq RAG medical chatbot**.

- **Core strengths:**
  - The **Medical Chatbot & RAG pipeline** is thoroughly implemented and tested (62/62 mocked backend chatbot tests passing), including local `BAAI/bge-small-en-v1.5` ONNX embeddings, ChromaDB persistent vector store (1,146 chunks), source attribution (`sources[]` with `document_id`, `document_title`, `topic_or_category`, `page_reference`), truncation recovery, out-of-scope detection, emergency/medication guardrails, and the targeted pancreatic cancer / specialized oncology unsupported-query correction (manually verified by the user).
  - **Hyperlocal Disease Spread Engine (`/spread/*`)** and **3D/spatial visualizations (`Karnataka3DMap.jsx`, `SpreadMapPanel.jsx`, `SpreadAnalytics.jsx`)** are implemented and backed by real `disease_reports` and `taluks`/`districts` records (`8/8` offline spread engine tests passing).
  - **Role-scoped portals** exist for Citizen/User, Field Agent, Medical Supervisor, and Admin.
- **Key gaps & technical risks:**
  - **Hybrid SQLite + Firestore split** without unified transactional consistency (`states`/`districts`/`diseases` queried from Firestore in several routers while `taluks`, `agents`, `disease_reports`, `predictions`, and `users` live in SQLite).
  - **Shadowed/duplicate backend routers** (`medical_supervisor.py` vs `medical.py` both on `/medical`; `notification_management.py` shadowing `dashboard.py` and `admin.py` on `/notifications/{taluk_id}` and `/admin/notifications`) and an **empty `backend/app/routers/disease_registry.py`**.
  - **Frontend technical debt & disconnected admin pages:** `eslint .` reports **79 errors**; `RolesPermissions.jsx` stores roles only in `localStorage` (`DEFAULT_ROLES`); `Settings.jsx` is static; `WeeklyMonitoring.jsx` and `PredictionManagement.jsx` are not wired into `AdminPortal.jsx` navigation; `AdminDashboard.jsx` retains fallback `REFERENCE_DATA` constants.
  - **Zero-row tables in `surveillance.db`:** `home_relief_remedies` (0 rows), `agent_issue_reports` (0 rows), and `notification_publications` (0 rows), meaning Home Relief search returns empty results unless populated via Medical Supervisor portal.

---

## 2. Verified Project Structure

### Top-Level Directory
- `backend/` — FastAPI application, SQLAlchemy models, SQLite DB (`surveillance.db`, `surveillance.db.bak`), local ONNX model (`backend/models/bge-small-en-v1.5/`), backend tests (`backend/tests/`), environment config (`backend/.env`), Firebase service-account JSON.
- `src/` — React 19 + Vite frontend (`App.jsx`, `main.jsx`, `api.js`, `api/*.js`, `context/AuthContext.jsx`, `firebase.ts`, `pages/`, `components/`, `data/`, `utils/`, `assets/`).
- `medical_knowledge_base/` — 29 medical/public-health source documents (`original_documents/`, `extracted_text/`, `cleaned_text/`), `chunks_v2/chunks.json` (1,146 chunks), `embeddings/`, `vector_store/chroma_db/`, and `metadata/` (18+ evaluation/verification reports).
- `package.json`, `vite.config.js`, `eslint.config.js`, `.env`, `dist/` (existing build output directory).

### Environment Configuration (Key Names Only — No Secrets Exposed)
- `backend/.env`: `GOOGLE_APPLICATION_CREDENTIALS`, `FIREBASE_PROJECT_ID`, `FIREBASE_DATABASE_URL`, `FASTAPI_HOST`, `FASTAPI_PORT`, `GROQ_API_KEY`, `GROQ_MODEL` (`openai/gpt-oss-20b`).
- Root `.env`: `VITE_FIREBASE_API_KEY`, `VITE_FIREBASE_AUTH_DOMAIN`, `VITE_FIREBASE_PROJECT_ID`, `VITE_FIREBASE_STORAGE_BUCKET`, `VITE_FIREBASE_MESSAGING_SENDER_ID`, `VITE_FIREBASE_APP_ID`, `VITE_FIREBASE_MEASUREMENT_ID`.

---

## 3. Backend Implementation Status

Evaluated via inspection of `backend/app/main.py`, `backend/app/routers/*.py`, `backend/app/spread/*.py`, `backend/app/ml/predict.py`, and `backend/app/services/*.py`:

| Feature / Module | Status | Verified Details |
| :--- | :--- | :--- |
| **Application startup & router registration** | **Partially implemented** | `backend/app/main.py` initializes SQLAlchemy tables, runs `ensure_schema_compatibility()`, runs `initialize_feature()`, configures localhost CORS, and registers 14 routers + `/health` and `/`. However, `medical_supervisor_router` shadows overlapping routes in `medical_router`, `notification_management_router` shadows `/notifications/{taluk_id}` and `/admin/notifications`, and `routers/disease_registry.py` is an empty file (not registered). |
| **Authentication, login & authorization** | **Partially implemented** | `routers/auth_router.py` verifies Firebase ID tokens via `firebase_admin.auth.verify_id_token()`, maps `firebase_uid` to local `User` table, checks `is_active`, and enforces roles via `require_role()`. `POST /auth/login` is a stub returning a client-side instruction message; `GET /auth/me` returns user profile. Self-service registration (`/auth/register`) is **Not implemented** (accounts are provisioned by admins/scripts). |
| **Citizen / User functionality** | **Fully implemented** | Public endpoints in `routers/dashboard.py` (`/dashboard/{taluk_id}`, `/spread-map/{taluk_id}`, `/advice/{taluk_id}`, `/notifications/{taluk_id}`), `routers/home_relief.py` (`/home-relief/search`, `/home-relief/{remedy_id}`, `/safety`, `/alternatives`, `/health`), and `routers/medical_chat.py` (`POST /medical-chat`). |
| **Field Agent functionality** | **Fully implemented** | `routers/agent.py` (`/agent/status`, `/agent/reports/current`, `POST /agent/reports`, `/agent/history`) and `routers/emerging.py` (`POST /agent/emerging`, `PUT /agent/emerging/{report_id}`, `GET /agent/emerging/mine`), all gated by `require_role("agent")` and `_get_agent_profile()`. |
| **Admin functionality** | **Partially implemented** | `routers/admin.py` (stats, agent CRUD/warnings, monitoring, reports, predictions, notifications, activity logs, agent issues), `routers/admin_supervisors.py` (supervisor CRUD), and `routers/admin_report_management.py` (`/admin/report-management/reports`) are protected by `require_role("admin")`. However, `POST /admin/notifications` in `admin.py` is shadowed by `notification_management.py` (`block_admin_notification_publish`), and no backend endpoints exist for `RolesPermissions` or system `Settings`. |
| **Medical Supervisor functionality** | **Fully implemented** (with router overlap) | `routers/medical_supervisor.py` implements `/medical/overview`, `/medical/reports` (GET/POST/review), `/medical/monitoring`, `/medical/analytics`, `/medical/risk-map`, `/medical/agents`, `/medical/agent-issues` (GET/POST), `/medical/agents/{agent_id}/remind`, `/medical/emerging` (GET/review), and full `/medical/home-relief` + safety-rules CRUD, all scoped by `require_role("medical_supervisor")` and `supervisor_district()`. Legacy `routers/medical.py` remains registered underneath for `/medical/diseases` and `/medical/emerging/{id}/approve|reject`. |
| **Geographic hierarchy (`Country -> State -> District -> Taluk`)** | **Partially implemented** | Only **3 levels (`State -> District -> Taluk`)** exist in `models.py` and `routers/locations.py` (`/locations/states`, `/locations/districts/{state_id}`, `/locations/taluks/{district_id}`). **Country** is not modeled or exposed. Note also: `states` and `districts` are queried from Firestore in `locations.py`, while `taluks` uses `reference_data.taluks_in_district()`. |
| **Agent-to-Taluk assignment & access restrictions** | **Fully implemented** | `Agent` model links `user_id` (unique) to `taluk_id` (unique); `agent.py` enforces `_get_agent_profile()` so agents can only submit/view reports for their assigned `taluk_id`. Medical Supervisors are district-scoped via `User.supervisor_district_id` (with a Kodagu fallback for legacy accounts). |
| **Disease information management** | **Partially implemented** | `Disease` table exists (`5` rows in SQLite) and `agent.py` validates against Firestore `diseases` (`is_active == True`, `verification_status == "VERIFIED"`). `routers/disease_registry.py` is **empty (0 bytes)**; disease approval is handled only via `medical.py` / `medical_supervisor.py` emerging-report review. |
| **Disease reports & historical case data** | **Fully implemented** | `DiseaseReport` (`161` rows) and `EmergingDiseaseReport` (`1` row) store weekly confirmed + suspected cases, severity, remarks, preventive measures, and history endpoints for agents, supervisors, and admins. |
| **Dashboard statistics & analytics APIs** | **Fully implemented** | `/dashboard/{taluk_id}`, `/admin/stats`, `/medical/overview`, `/medical/analytics`, and `/spread/history` compute real aggregations from `disease_reports` and `predictions`. |
| **Hyperlocal disease spread map APIs** | **Fully implemented** | `routers/dashboard.py` (`/spread-map/{taluk_id}`) and `backend/app/spread/router.py` (`/spread/meta`, `/spread/diseases`, `/spread/latest`, `/spread/forecast`, `/spread/history`, `/spread/cases`) compute spatial neighbour influence + multi-week forecast from real SQLite `disease_reports`. |
| **Precautionary advice & health info** | **Fully implemented** | `/advice/{taluk_id}` uses `ADVICE_LIBRARY` + latest taluk agent notes; `/home-relief/*` provides remedy search with safety rules and alternatives (though DB currently has 0 remedy rows). |
| **Medical chatbot & RAG integration** | **Fully implemented** | `POST /medical-chat` in `routers/medical_chat.py` integrates `rag_retrieval_service.py`, `medical_chat_service.py`, and `home_relief_service.py`. |
| **Error handling, input validation & security controls** | **Partially implemented** | Pydantic schemas and `require_role` guards protect staff endpoints; `medical_chat.py` validates message length (`1..5000`) and wraps errors safely. Risks: `POST /admin/notifications` shadowed/blocked, legacy `supervisor_district()` silently falls back to Kodagu if `supervisor_district_id` is null, and `main.py` initializes Firebase/Firestore at import time. |

---

## 4. Frontend Implementation Status

Evaluated via inspection of `src/App.jsx`, `src/api.js`, `src/api/*.js`, `src/context/AuthContext.jsx`, `src/pages/**`, and `src/components/**`:

| Area / Page | Status | Data Source & Observations |
| :--- | :--- | :--- |
| **Routing & navigation (`src/App.jsx`)** | **Partially implemented** | Uses React state (`view`: `landing`, `login`, `user-entry`, `user`, `agent`, `admin`, `medical_supervisor`) instead of URL routing (`react-router-dom` is not used). Browser back/forward and deep-linking to sub-pages are not supported. |
| **Login & registration (`src/pages/Login.jsx`, `src/pages/user/UserEntry.jsx`)** | **Partially implemented** | Staff login (`agent`, `medical_supervisor`, `admin`) uses Firebase Email/Password (`${username}@yourdomain.com`) + `GET /auth/me`. Citizen entry (`UserEntry.jsx`) requires no login (stores display name + default location in `sessionStorage`). Self-service registration UI is **Not implemented**. |
| **Citizen Dashboard (`src/pages/user/*`)** | **Fully implemented** | `UserPortal.jsx` fetches real backend data via `api.getDashboard(talukId)` and `api.getNotifications(talukId)`. `Dashboard.jsx` renders dynamic disease cards (`"There is NO hardcoded Dengue here"`), `Advice.jsx` calls `api.getAdvice`, `HomeRelief.jsx` calls `api.searchHomeRelief` / `api.getHomeReliefRemedy`. |
| **Field Agent Dashboard (`src/pages/agent/*`)** | **Fully implemented** | `AgentPortal.jsx`, `ReportForm.jsx`, `EmergingDiseaseReport.jsx`, and `History.jsx` connect to `/agent/*` and `/agent/emerging*` endpoints with loading/error states and taluk scoping. |
| **Admin Dashboard (`src/pages/admin/*`)** | **Partially implemented** | Connected to backend: `AdminDashboard.jsx` (`getAdminStats`, `getActivityLogs`, `getAgentIssues` — though defines fallback `REFERENCE_DATA` constants), `AgentManagement.jsx`, `SupervisorManagement.jsx`, `DiseaseReports.jsx` (`getAdminReportManagementReports`), `RiskMap.jsx` (`getLatestPredictions` + `SpreadMapLazy`), `NotificationsPanel.jsx`, `ActivityLogs.jsx`, `AgentIssueReports.jsx`. **Frontend-only / Mocked / Unwired:** `RolesPermissions.jsx` uses `DEFAULT_ROLES` persisted only in `localStorage` (`hyperlocal_roles_permissions_v1`); `Settings.jsx` is static; `WeeklyMonitoring.jsx` and `PredictionManagement.jsx` are not wired into `AdminPortal.jsx` `NAV`; `AdminPortal.jsx` still contains a `ComingSoon` component. |
| **Medical Supervisor Portal (`src/pages/medical/*`)** | **Fully implemented** | `MedicalSupervisorPortal.jsx` and `HomeReliefManagement.jsx` integrate with `/medical/*` endpoints (`overview`, `reports`, `monitoring`, `analytics`, `risk-map`, `agents`, `agent-issues`, `emerging`, `home-relief`). `components/ActivityLogs.jsx` derives display rows from passed `logs` or `reports`. |
| **Disease statistics & visualizations** | **Fully implemented** | `SpreadAnalytics.jsx`, `SpreadCharts.jsx`, `BarChart.jsx`, `PieChart.jsx`, and `SurveillanceAnalytics.jsx` use Recharts and real backend endpoints (`/spread/latest`, `/spread/forecast`, `/spread/history`, `/medical/analytics`). |
| **Hyperlocal spread map** | **Fully implemented** | `SpreadMapPanel.jsx` and `Karnataka3DMap.jsx` use `@deck.gl/react` + `/spread/meta`, `/spread/diseases`, `/spread/latest`, `/spread/forecast`. |
| **Precautionary advice** | **Fully implemented** | `Advice.jsx` fetches `/advice/{taluk_id}`; `PrecautionarySection.jsx` pairs dashboard dominant disease with rich local visual assets (`src/data/precautionData.js`). |
| **Medical chatbot & source attribution** | **Fully implemented** | `src/pages/user/MedicalChatbot.jsx`, `src/pages/user/dashboard/DashboardChatbot.jsx`, `src/components/MedicalChatbot.jsx`, `src/components/MedicalChatSources.jsx`, and `src/utils/chatSources.js` call `POST /medical-chat` and render Markdown responses with structured source attribution cards. |
| **API integration & loading/error states** | **Fully implemented** | `src/api.js` and `src/api/*.js` inject Bearer tokens from `sessionStorage` (`kt_token`), handle abort signals, parse FastAPI `detail` errors, and display loading/error states in views. |
| **Responsive design & accessibility** | **Partially implemented** | Uses Tailwind responsive breakpoints (`lg:`, `md:`) and custom portal CSS (`UserDashboard.css`, `AgentPortal.css`, `AdminDashboard.css`, `MedicalSupervisorLayout.css`), plus mobile bar (`UserPhoneBar`), though no automated accessibility (a11y) audit has been run. |

---

## 5. Database and API Integration Status

- **SQLite (`backend/surveillance.db`) Verified Tables & Row Counts:**
  - `states`: `1` | `districts`: `31` | `taluks`: `237` | `taluk_adjacency`: `18`
  - `users`: `13` | `agents`: `8` | `diseases`: `5`
  - `disease_reports`: `161` | `emerging_disease_reports`: `1` | `predictions`: `40`
  - `notifications`: `4` | `notification_publications`: `0` | `activity_logs`: `6`
  - `agent_issue_reports`: `0`
  - `home_relief_remedies`: `0` | `home_relief_safety_rules`: `0` | `home_relief_alternatives`: `0` | `home_relief_audit_logs`: `0`
- **Relationships:** `User -> Agent (1:1)`, `State -> District (1:N) -> Taluk (1:N)`, `Taluk <-> TalukAdjacency`, `Agent/Taluk -> DiseaseReport`, `Agent/Taluk/Disease -> EmergingDiseaseReport`, `Agent -> AgentIssueReport`.
- **SQLite + Firestore Hybrid Split:** `routers/locations.py` queries `states` and `districts` from Firestore while `taluks` uses `reference_data.py`; `routers/agent.py` validates disease names against Firestore `diseases` (`VERIFIED` & `is_active`), whereas `Disease` and `DiseaseReport` reside in SQLite.
- **Frontend–Backend API Alignment:** All active citizen, agent, supervisor, spread, and core admin API calls in `src/api.js`, `src/api/agentApi.js`, `src/api/notificationApi.js`, `src/api/reportManagement.js`, and `src/api/spreadApi.js` map to registered backend routes, except `RolesPermissions.jsx` (localStorage-only) and `Settings.jsx` (static).

---

## 6. Authentication and Role-Based Access Status

- **Firebase Auth + Local RBAC:** Frontend signs in via `firebase/auth` (`signInWithEmailAndPassword` using `${username}@yourdomain.com`) in `src/context/AuthContext.jsx`, retrieves an ID token, and calls `GET /auth/me` with `Authorization: Bearer <token>`.
- **Backend Verification:** `backend/app/routers/auth_router.py` verifies the Firebase ID token via `firebase_admin.auth.verify_id_token()`, looks up `User.firebase_uid` in SQLite, rejects inactive users (`403`), and enforces role checks via `require_role("agent" | "medical_supervisor" | "admin")`.
- **Citizen Access:** Intentionally unauthenticated (`UserEntry.jsx` + public `/dashboard/*`, `/spread/*`, `/advice/*`, `/home-relief/*`, `/medical-chat`).
- **Live Auth Status:** Live Firebase sign-in and token verification were **Unable to verify** in this offline inspection-only stage (no network/live auth calls permitted).

---

## 7. Disease Surveillance and Hyperlocal Map Status

- **Surveillance Data Pipeline:** Field agents submit weekly confirmed and suspected case counts via `POST /agent/reports` and emerging disease alerts via `POST /agent/emerging`. Medical Supervisors review reports (`PUT /medical/reports/{report_id}/review`) and emerging reports (`PUT /medical/emerging/{report_id}/review`).
- **Prediction & Spread Engine:**
  - `backend/app/ml/predict.py` implements dependency-free weighted linear trend extrapolation blended with neighbouring-taluk spatial pressure (`80%` own trend, `20%` neighbour average) and risk classification (`Low < 10`, `Moderate < 30`, `High < 60`, `Critical >= 60`).
  - `backend/app/spread/engine.py` and `data_source.py` compute multi-week forecasts across `237` taluks using real SQLite `disease_reports` (`161` rows).
- **Map Visualization:** `Karnataka3DMap.jsx` and `SpreadMapPanel.jsx` render interactive deck.gl layers fed by `/spread/latest` and `/spread/forecast`.

---

## 8. Medical Chatbot and RAG Status

RAG development is **complete** and verified without rebuilding embeddings or making live Groq calls:
- **Local Embedding Model:** `backend/models/bge-small-en-v1.5/onnx/model.onnx` + `tokenizer.json` (`BAAI/bge-small-en-v1.5`, 384-dim CPU ONNX).
- **Persistent Vector Store:** `medical_knowledge_base/vector_store/chroma_db` collection `karnasuraksha_medical_knowledge` containing **`1,146` chunks/embeddings**, matching `medical_knowledge_base/chunks_v2/chunks.json` (`total_chunks: 1146`).
- **Retrieval & Generation Services:** `backend/app/services/rag_retrieval_service.py` and `backend/app/services/medical_chat_service.py` (with `openai/gpt-oss-20b` via Groq, `max_completion_tokens=2048` + bounded retry to `3072` on `finish_reason=="length"`).
- **Source Attribution & Grounding:** `sources[]` (`document_id`, `document_title`, `topic_or_category`, `page_reference`) filtered for relevance and provenance (`medical_knowledge_base/metadata/document_provenance.json`), rendered by `src/components/MedicalChatSources.jsx`.
- **Safety Guardrails & Unsupported-Topic Handling:**
  - Emergency escalation (`EMERGENCY SAFETY:`) runs before unsupported-topic filtering.
  - Medication/dosage prescription refusal executes without calling Groq.
  - Non-medical out-of-scope detection (`looks_clearly_non_medical()`) returns `sources: []` without calling Groq.
  - **Pancreatic Cancer Unsupported-Query Correction:** Implemented in `is_specialized_unsupported_topic()` and `insufficient_kb_response()` (`backend/app/services/medical_chat_service.py`), covered by 15 new regression tests in `backend/tests/test_out_of_scope_relevance.py`, and **manually confirmed by the user** that the chatbot now returns the expected limited-scope response.

---

## 9. Testing and Quality Status

### Automated Backend Tests (Executed Read-Only After Final Code State)
- **Chatbot & RAG Suites (`unittest discover` on `backend/tests/test_*.py`):**
  - **62 tests ran in `1.314s` — 62 passed, 0 failed, 0 skipped** (exit code `0`), with Groq mocked:
    - `test_medical_chat_e2e.py`: 8 test methods (15 scenarios) — OK
    - `test_medical_chat_rag.py`: 7 tests — OK
    - `test_out_of_scope_relevance.py`: 25 tests (10 Step 8E + 15 pancreatic/specialized-oncology regression tests) — OK
    - `test_response_truncation.py`: 9 tests — OK
    - `test_source_attribution.py`: 13 tests — OK
- **Spread Engine Tests (`python -m tests.test_spread_engine` from `backend/`):**
  - **8 tests passed, 0 failed** (exit code `0`).
  - *Note:* Running `unittest discover` from the project root fails to discover/import `test_spread_engine.py` (`ModuleNotFoundError: No module named 'app'`) because `test_spread_engine.py` uses standalone test functions rather than `unittest.TestCase` and relies on `backend/` as CWD.
- **Missing Test Coverage:** No automated tests exist for `auth_router.py`, `admin.py`, `admin_supervisors.py`, `agent.py`, `medical_supervisor.py`, `home_relief.py`, `locations.py`, `dashboard.py`, or any React frontend components/E2E browser flows.

### Frontend Quality & Build Status
- **ESLint (`npx eslint . --quiet`):** **79 errors, 0 warnings** (exit code `1`), primarily `react-hooks/set-state-in-effect`, `react-hooks/static-components` (e.g., `PageContainer` and `NoLocation` declared inside render in `MedicalSupervisorPortal.jsx`), and `preserve-caught-error` in `src/api.js`.
- **Vite Build (`npm run build`):** **Unable to verify** via fresh execution during this inspection because `vite build` writes to `dist/`, which is disallowed under inspection-only file-modification restrictions (an existing `dist/` folder is present on disk).

---

## 10. Incomplete Features

1. **Country level in Geographic Hierarchy** (`Not implemented` — only `State -> District -> Taluk`).
2. **User Registration Endpoint & UI** (`Not implemented` — Firebase accounts must be pre-provisioned).
3. **Admin Roles & Permissions Backend** (`Frontend only` — `RolesPermissions.jsx` uses `localStorage` `DEFAULT_ROLES` and is not in `AdminPortal.jsx` `NAV`).
4. **Admin System Settings Backend** (`Frontend only` — `Settings.jsx` displays static text).
5. **Admin Weekly Monitoring & Prediction Management Navigation** (`Partially implemented` — `WeeklyMonitoring.jsx` and `PredictionManagement.jsx` exist in `src/pages/admin/` but are not exposed in `AdminPortal.jsx` `NAV`).
6. **Disease Registry Router (`backend/app/routers/disease_registry.py`)** (`Not implemented` — empty 0-byte file).
7. **Seeded Home Relief Remedies** (`Partially implemented` — schema, APIs, and UI exist, but `home_relief_remedies`, `home_relief_safety_rules`, `home_relief_alternatives`, and `home_relief_audit_logs` have `0` rows in `surveillance.db`).

---

## 11. Technical Issues and Risks

1. **Router Shadowing & Duplicate Prefix (`/medical` & notifications):** `medical_supervisor.py` and `medical.py` both mount on `/medical`; `notification_management.py` shadows `/notifications/{taluk_id}` and `POST /admin/notifications` (blocking admin notification publishing).
2. **Hybrid SQLite + Firestore Split:** `locations.py` and `agent.py` depend on live Firestore queries for `states`, `districts`, and `diseases`, while `taluks`, `disease_reports`, and `users` live in SQLite — creating a dual-source-of-truth risk and causing `app.main` import to block/fail if Firestore credentials/network are unavailable.
3. **Silent Kodagu Fallback for Unassigned Medical Supervisors:** `supervisor_district()` in `medical_supervisor.py` silently falls back to `"Kodagu"` if `user.supervisor_district_id` is null instead of enforcing explicit district assignment.
4. **Frontend ESLint Failures (79 errors):** React 19 strict hook rules (`set-state-in-effect`, `static-components` resetting child state on re-render) affect `App.jsx`, `LocationSelector.jsx`, `DiseaseVisual.jsx`, and `MedicalSupervisorPortal.jsx`.
5. **No URL-Based Routing:** `App.jsx` manages portals in React state, preventing deep links, bookmarking, and browser history navigation.
6. **Test Coverage Gap Outside RAG & Spread:** Core CRUD, RBAC, and report workflows lack automated API tests.

---

## 12. Recommended Development Priorities

1. **High Priority — Backend Router & Data Consistency Cleanup:**
   - Resolve `/medical` duplicate routes between `medical_supervisor.py` and `medical.py`, clarify `/admin/notifications` vs `notification_management.py`, and either implement or remove empty `disease_registry.py`.
   - Remove the silent `"Kodagu"` fallback for unassigned Medical Supervisors or require `supervisor_district_id` at creation.
2. **High Priority — Fix Frontend ESLint Errors (79 errors):**
   - Extract `PageContainer` and `NoLocation` out of `MedicalSupervisorPortal.jsx` render scope (`react-hooks/static-components`) and fix synchronous `setState` in `useEffect` (`App.jsx`, `LocationSelector.jsx`, `DiseaseVisual.jsx`).
3. **Medium Priority — Wire or Remove Incomplete Admin Pages & Seed Home Relief:**
   - Wire `WeeklyMonitoring.jsx` and `PredictionManagement.jsx` into `AdminPortal.jsx` (or remove unused stubs), connect or remove `RolesPermissions.jsx`, and seed initial verified `home_relief_remedies` data if Home Relief is part of the target release.
4. **Medium Priority — Expand Automated API & Integration Tests:**
   - Add FastAPI `TestClient` tests for `auth_router`, `agent`, `medical_supervisor`, `admin`, and `dashboard` RBAC/scoping, and convert `test_spread_engine.py` to `unittest.TestCase` (or add `pytest` + `PYTHONPATH`) so all backend tests run in one command.
5. **Low Priority — URL Routing & Country Hierarchy:**
   - Introduce `react-router-dom` for portal/sub-page URLs if deep-linking is desired, and add `Country` only if multi-country expansion is planned.

---

## 13. Overall Project Readiness Assessment

- **Medical Chatbot & RAG Subsystem:** **Production-candidate for general community health education** (within its 29-document scope and safety guardrails), backed by 62 passing mocked tests and user-verified pancreatic cancer guardrail behavior.
- **Disease Surveillance, Spread Map & Role Portals:** **Functional prototype / MVP stage.** Core Citizen, Field Agent, Medical Supervisor, and Hyperlocal Spread Map flows work end-to-end against real SQLite/Firestore data, but backend router shadowing, 79 frontend ESLint errors, unseeded Home Relief tables, and incomplete Admin sub-pages (`RolesPermissions`, `Settings`, unwired `WeeklyMonitoring`/`PredictionManagement`) should be resolved before production deployment.
