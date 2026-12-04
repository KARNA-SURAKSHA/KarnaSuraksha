"""Regression tests for Step 9C: Medical Supervisor District Authorization Fix.

Uses an in-memory SQLite database and mocked Firebase/Firestore services.
Calls Pydantic schemas and FastAPI endpoint functions directly (no live sockets,
no surveillance.db modifications, and no live Firebase/Groq calls).
"""

import sys
import unittest
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import MagicMock, patch

from fastapi import HTTPException
from pydantic import ValidationError
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool

BACKEND_DIR = Path(__file__).resolve().parent.parent
if str(BACKEND_DIR) not in sys.path:
    sys.path.insert(0, str(BACKEND_DIR))

from app import models  # noqa: E402
from app.database import Base  # noqa: E402

# Prevent Firebase Admin / Firestore network initialization during offline unit tests
with (
    patch("firebase_admin.get_app", return_value=SimpleNamespace(name="[DEFAULT]")),
    patch("firebase_admin.firestore.client", return_value=MagicMock()),
):
    import app.firestore_db  # noqa: E402
    from app.routers import admin_supervisors, medical_supervisor  # noqa: E402


def _make_firestore_mock(districts_by_id):
    """Build a minimal mock Firestore client serving `districts` by document ID."""

    class MockDoc:
        def __init__(self, data):
            self._data = data
            self.exists = data is not None

        def to_dict(self):
            return dict(self._data) if self._data is not None else None

    class MockCollection:
        def document(self, doc_id):
            return SimpleNamespace(
                get=lambda: MockDoc(districts_by_id.get(str(doc_id)))
            )

        def stream(self):
            return [MockDoc(d) for d in districts_by_id.values()]

    return SimpleNamespace(collection=lambda name: MockCollection())


class TestMedicalSupervisorAuthorization(unittest.TestCase):
    def setUp(self):
        self.engine = create_engine(
            "sqlite:///:memory:",
            connect_args={"check_same_thread": False},
            poolclass=StaticPool,
        )
        Base.metadata.create_all(bind=self.engine)
        self.SessionLocal = sessionmaker(
            autocommit=False, autoflush=False, bind=self.engine
        )
        self.db = self.SessionLocal()

        # Seed two districts (1 = Mysuru, 2 = Kodagu) and one taluk in each
        state = models.State(id=1, name="Karnataka")
        d1 = models.District(id=1, name="Mysuru", state_id=1)
        d2 = models.District(id=2, name="Kodagu", state_id=1)
        t1 = models.Taluk(id=10, name="Mysuru Taluk", district_id=1)
        t2 = models.Taluk(id=20, name="Madikeri", district_id=2)

        self.admin_user = models.User(
            id=1,
            username="admin1",
            full_name="Admin One",
            role="admin",
            is_active=True,
            firebase_uid="fb-admin-1",
        )
        self.sup_district_1 = models.User(
            id=2,
            username="sup_mysuru",
            full_name="Sup Mysuru",
            role="medical_supervisor",
            is_active=True,
            firebase_uid="fb-sup-1",
            supervisor_district_id=1,
        )
        self.sup_unassigned = models.User(
            id=3,
            username="sup_none",
            full_name="Sup Unassigned",
            role="medical_supervisor",
            is_active=True,
            firebase_uid="fb-sup-none",
            supervisor_district_id=None,
        )
        self.sup_invalid = models.User(
            id=4,
            username="sup_invalid",
            full_name="Sup Invalid",
            role="medical_supervisor",
            is_active=True,
            firebase_uid="fb-sup-invalid",
            supervisor_district_id=9999,
        )
        self.agent_user_d2 = models.User(
            id=5,
            username="agent_kodagu",
            full_name="Agent Kodagu",
            role="agent",
            is_active=True,
            firebase_uid="fb-agent-2",
        )
        self.db.add_all(
            [
                state,
                d1,
                d2,
                t1,
                t2,
                self.admin_user,
                self.sup_district_1,
                self.sup_unassigned,
                self.sup_invalid,
                self.agent_user_d2,
            ]
        )
        self.db.flush()

        self.agent_d2 = models.Agent(id=1, user_id=self.agent_user_d2.id, taluk_id=20)
        self.report_d2 = models.DiseaseReport(
            id=1,
            agent_id=1,
            taluk_id=20,
            disease="Dengue",
            cases=12,
            suspected_cases=3,
            severity="Moderate",
            week_number=202640,
            year=2026,
        )
        self.db.add_all([self.agent_d2, self.report_d2])
        self.db.commit()

        self.mock_fs = _make_firestore_mock(
            {
                "1": {"id": 1, "name": "Mysuru", "state_id": 1},
                "2": {"id": 2, "name": "Kodagu", "state_id": 1},
            }
        )

    def tearDown(self):
        self.db.close()
        self.engine.dispose()

    def test_01_assigned_supervisor_can_access_assigned_district(self):
        with patch("app.firestore_db.db", self.mock_fs):
            district = medical_supervisor.supervisor_district(self.db, self.sup_district_1)
            _, taluk_ids = medical_supervisor.district_taluk_ids(self.db, self.sup_district_1)
        self.assertEqual(district["id"], 1)
        self.assertEqual(district["name"], "Mysuru")
        self.assertEqual(taluk_ids, [10])

    def test_02_unassigned_supervisor_receives_403_no_kodagu_fallback(self):
        with patch("app.firestore_db.db", self.mock_fs):
            with self.assertRaises(HTTPException) as ctx:
                medical_supervisor.supervisor_district(self.db, self.sup_unassigned)
        self.assertEqual(ctx.exception.status_code, 403)
        self.assertNotIn("Kodagu", str(ctx.exception.detail))

    def test_03_invalid_district_receives_403_no_kodagu_fallback(self):
        with patch("app.firestore_db.db", self.mock_fs):
            with self.assertRaises(HTTPException) as ctx:
                medical_supervisor.supervisor_district(self.db, self.sup_invalid)
        self.assertEqual(ctx.exception.status_code, 403)

    def test_04_district_a_supervisor_cannot_access_district_b_data(self):
        with patch("app.firestore_db.db", self.mock_fs):
            # Mysuru supervisor only sees Mysuru taluks; report_d2 is in Kodagu taluk 20
            # so the filtered list should be empty (taluk 10 has no reports).
            reports_list = medical_supervisor.reports(
                taluk_id=None,
                disease=None,
                status=None,
                week_number=None,
                limit=50,
                db=self.db,
                user=self.sup_district_1,
            )
            self.assertEqual(reports_list, [])

            # Attempting to review Kodagu report_d2 must be denied (403).
            # review_disease_report() accepts a plain dict as payload.
            with self.assertRaises(HTTPException) as ctx:
                medical_supervisor.review_disease_report(
                    report_id=1,
                    payload={"decision": "APPROVE", "review_notes": "Checked"},
                    db=self.db,
                    user=self.sup_district_1,
                )
            self.assertEqual(ctx.exception.status_code, 403)

    def test_05_create_supervisor_without_district_id_rejected(self):
        with self.assertRaises(ValidationError):
            admin_supervisors.SupervisorCreate(
                username="new_sup_missing",
                password="Password123",
                full_name="New Sup",
            )
        with self.assertRaises(ValidationError):
            admin_supervisors.SupervisorCreate(
                username="new_sup_null",
                password="Password123",
                full_name="New Sup",
                district_id=None,
            )
        with self.assertRaises(ValidationError):
            admin_supervisors.SupervisorCreate(
                username="new_sup_zero",
                password="Password123",
                full_name="New Sup",
                district_id=0,
            )

    def test_06_create_supervisor_with_invalid_district_rejected(self):
        payload = admin_supervisors.SupervisorCreate(
            username="new_sup_bad_dist",
            password="Password123",
            full_name="New Sup",
            district_id=9999,
        )
        with patch("app.firestore_db.db", self.mock_fs):
            with self.assertRaises(HTTPException) as ctx:
                admin_supervisors.create_supervisor(
                    payload=payload, db=self.db, user=self.admin_user
                )
        self.assertEqual(ctx.exception.status_code, 404)

    def test_07_create_supervisor_with_valid_district_succeeds(self):
        payload = admin_supervisors.SupervisorCreate(
            username="new_sup_valid",
            password="Password123",
            full_name="Valid Supervisor",
            district_id=1,
        )
        mock_fb_auth = MagicMock()
        mock_fb_auth.EmailAlreadyExistsError = type(
            "EmailAlreadyExistsError", (Exception,), {}
        )
        mock_fb_auth.create_user.return_value = SimpleNamespace(uid="fb-new-sup-1")

        with (
            patch("app.firestore_db.db", self.mock_fs),
            patch("firebase_admin.auth", mock_fb_auth),
        ):
            body = admin_supervisors.create_supervisor(
                payload=payload, db=self.db, user=self.admin_user
            )
        self.assertEqual(body["username"], "new_sup_valid")
        self.assertEqual(body["district_id"], 1)


if __name__ == "__main__":
    unittest.main(verbosity=2)
