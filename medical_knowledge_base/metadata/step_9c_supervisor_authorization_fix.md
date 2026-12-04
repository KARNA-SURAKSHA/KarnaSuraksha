# Step 9C — Medical Supervisor District Authorization Fix

**Date:** 2026-11-26  
**Project root:** `C:\Users\askir\Downloads\Karna Suraksha RAG\KarnaSuraksha`  
**Reference investigation:** `step_9b_backend_architecture_investigation.md`

---

## 1. Defect Summary (from Step 9B)

The `supervisor_district()` function in `backend/app/routers/medical_supervisor.py` contained a Kodagu fallback: if the authenticated supervisor had no assigned district (`supervisor_district_id` was `None` or resolved to a missing Firestore document), the function silently granted access to the Kodagu district by default.

This meant that any unassigned supervisor could read and act on data belonging to Kodagu without any explicit authorization decision by an administrator.

---

## 2. Work Completed Before Resuming

The following changes were already applied before this session resumed (confirmed by inspecting source files and git diff):

| # | Change | File | Status |
|---|--------|------|--------|
| 1 | Removed Kodagu fallback from `supervisor_district()` — now raises HTTP 403 for `None` or missing district | `medical_supervisor.py` | ✅ Done |
| 2 | Made `SupervisorCreate.district_id` mandatory (`int = Field(..., ge=1)`) | `admin_supervisors.py` | ✅ Done |
| 3 | Kept `SupervisorUpdate.district_id` optional (`Optional[int]`) — correct, updates may omit district reassignment | `admin_supervisors.py` | ✅ Done |
| 4 | Removed `if payload.district_id is not None:` guard from `create_supervisor()` — district is always validated | `admin_supervisors.py` | ✅ Done |
| 5 | Updated `update_supervisor()` district logic to conditionally apply district update with Firestore validation | `admin_supervisors.py` | ✅ Done |
| 6 | Written 7 regression tests (test_01 through test_07); tests 01–03, 05–07 all passed | `tests/test_supervisor_authorization.py` | ✅ Done |

---

## 3. Work Completed During This Session

**Fixed `test_04_district_a_supervisor_cannot_access_district_b_data`:**

- **Root cause of ERROR:** The test called `medical_supervisor.reports()` with `review_status=None` as a keyword argument, but the actual `reports()` function signature uses `status=` (not `review_status=`). It also called `review_disease_report()` with a `ReportReviewRequest` Pydantic model, but the actual function accepts `payload: dict` and uses `payload.get("decision")`.
- **Fix applied:** Corrected the kwarg name from `review_status=None` to `status=None`, and replaced the Pydantic model with a plain dict `{"decision": "APPROVE", "review_notes": "Checked"}`.

---

## 4. Files Modified

| File | Purpose | Change |
|------|---------|--------|
| `backend/app/routers/medical_supervisor.py` | Supervisor endpoint | Removed Kodagu fallback from `supervisor_district()` |
| `backend/app/routers/admin_supervisors.py` | Admin supervisor management | Made `district_id` mandatory on creation; added unconditional district Firestore validation |
| `backend/tests/test_supervisor_authorization.py` | Regression tests (new file) | 7 tests covering authorization defect, schema enforcement, and district isolation |

No other application files were modified during Step 9C.

---

## 5. Authorization Behavior — Before vs. After

### Before (defective)

```python
# medical_supervisor.py — supervisor_district() — BEFORE
district_id = user.supervisor_district_id or "Kodagu"  # ← silent fallback
doc = db_client.collection("districts").document(str(district_id)).get()
```

- Unassigned supervisor (`supervisor_district_id = None`) → automatically received Kodagu access.
- Supervisor with invalid district ID → fell back to Kodagu access.
- No HTTP error was ever raised for missing or null district assignment.

### After (fixed)

```python
# medical_supervisor.py — supervisor_district() — AFTER
if not user.supervisor_district_id:
    raise HTTPException(status_code=403,
        detail="Your account has no assigned district. Contact an administrator.")

doc = firestore_db.db.collection("districts").document(str(user.supervisor_district_id)).get()
district_data = doc.to_dict() if doc.exists else None

if not district_data or district_data.get("id") is None:
    raise HTTPException(status_code=403,
        detail="Assigned district is invalid or could not be resolved.")
```

- Unassigned supervisor (`None`) → HTTP 403 immediately.
- Invalid/missing district in Firestore → HTTP 403.
- Valid assigned supervisor → continues normally.
- No Kodagu fallback exists anywhere in the function.

---

## 6. Regression Test Results

**Test file:** `backend/tests/test_supervisor_authorization.py`

| Test | Description | Result |
|------|-------------|--------|
| `test_01` | Assigned supervisor can access their assigned district | ✅ PASS |
| `test_02` | Unassigned supervisor receives HTTP 403, Kodagu not in error message | ✅ PASS |
| `test_03` | Supervisor with invalid district_id (9999) receives HTTP 403 | ✅ PASS |
| `test_04` | District A supervisor sees 0 reports from District B; reviewing District B report raises HTTP 403 | ✅ PASS |
| `test_05` | Creating supervisor without `district_id`, with `None`, or with `0` raises `ValidationError` | ✅ PASS |
| `test_06` | Creating supervisor with nonexistent district_id raises HTTP 404 | ✅ PASS |
| `test_07` | Creating supervisor with valid district_id succeeds (mocked Firebase Auth + Firestore) | ✅ PASS |

**Full test suite:**

| Suite | Tests | Result |
|-------|-------|--------|
| All backend tests (`unittest discover`) | 69 | ✅ 69/69 OK |
| Spread engine (`tests.test_spread_engine`) | 8 | ✅ 8/8 PASS |
| **Total** | **77** | **✅ 77/77** |

---

## 7. Frontend Compatibility

**No frontend changes were required.**

Inspection of `src/pages/admin/SupervisorManagement.jsx` confirmed:

- Lines 737–747: The form validates `districtId > 0` before allowing the create button to submit.
- The API call always includes `district_id: districtId` in the payload.
- The frontend was already compatible with the new mandatory `district_id` backend schema.

---

## 8. Database Records

**No existing SQLite records were modified.**

Pre-inspection confirmed that all 3 existing `medical_supervisor` users in `surveillance.db` have non-null `supervisor_district_id` values. The authorization fix applies only to the runtime enforcement path and does not alter any stored data.

---

## 9. Technical Notes

### Why `TestClient` was not used

On Windows with Python 3.14, `starlette.testclient.TestClient` triggers `asyncio.ProactorEventLoop._make_self_pipe()` → `socket.accept()`, which hangs indefinitely. Tests call FastAPI endpoint functions directly with mocked dependencies instead.

### How Firebase Admin import-time initialization was bypassed

`auth_router.py` calls `firebase_admin.get_app()` at module import time and raises `RuntimeError` if credentials are not configured. The test module wraps the router imports in a `patch("firebase_admin.get_app", ...)` and `patch("firebase_admin.firestore.client", ...)` context manager to prevent any network calls during the offline unit test run.

### SQLAlchemy deprecation warnings

Two `DeprecationWarning` messages appeared (Python 3.14 deprecating `datetime.utcnow()` in `app/utils.py` and SQLAlchemy's `SADeprecationWarning` about integer column subscript in `admin_supervisors.py`). These are pre-existing warnings, not introduced by Step 9C, and they do not affect test outcomes.

---

## 10. Remaining Issues

**None identified.**

All 7 regression tests pass. The existing 70 tests (62 chatbot + 8 spread engine) continue to pass. The Kodagu fallback has been fully eliminated. The frontend is compatible.

---

## 11. Completion Status

**Step 9C is complete.**

| Requirement | Status |
|-------------|--------|
| `supervisor_district()` raises HTTP 403 for unassigned supervisor | ✅ |
| `supervisor_district()` raises HTTP 403 for invalid/missing district | ✅ |
| No Kodagu fallback anywhere in `supervisor_district()` | ✅ |
| `district_id` mandatory in `SupervisorCreate` | ✅ |
| `district_id` optional in `SupervisorUpdate` | ✅ |
| 7 regression tests all pass | ✅ |
| Existing 69 backend tests still pass | ✅ |
| Existing 8 spread engine tests still pass | ✅ |
| No existing SQLite records modified | ✅ |
| No live Firebase/Groq calls made | ✅ |
| Frontend already compatible | ✅ |
