"""Regression tests for Step 9D: Medical Router Conflict Resolution.

Verifies that:
- Duplicate /medical routes from legacy routers/medical.py are eliminated.
- GET /medical/diseases is preserved in medical_supervisor.py with its
  exact frontend-expected response contract and supervisor-only auth.
- Emerging disease review (PUT /medical/emerging/{report_id}/review) works
  with role authorization and strict district isolation.
- Step 9C supervisor authorization behavior remains intact.
"""

import sys
import unittest
from collections import Counter
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import MagicMock, patch

from fastapi import HTTPException
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool

BACKEND_DIR = Path(__file__).resolve().parent.parent
if str(BACKEND_DIR) not in sys.path:
    sys.path.insert(0, str(BACKEND_DIR))

from app import models, schemas  # noqa: E402
from app.database import Base  # noqa: E402

# Prevent Firebase Admin / Firestore network initialization during offline tests
with (
    patch("firebase_admin.get_app", return_value=SimpleNamespace(name="[DEFAULT]")),
    patch("firebase_admin.firestore.client", return_value=MagicMock()),
):
    import app.firestore_db  # noqa: E402
    from app.main import app  # noqa: E402
    from app.routers import medical_supervisor  # noqa: E402


def _make_firestore_mock(districts_by_id, diseases_by_id):
    """Build a minimal mock Firestore client for districts and diseases."""

    class MockDoc:
        def __init__(self, doc_id, data):
            self.id = str(doc_id)
            self._data = data
            self.exists = data is not None

        def to_dict(self):
            return dict(self._data) if self._data is not None else None

    class MockQuery:
        def __init__(self, items):
            self._items = items

        def order_by(self, field):
            return MockQuery(
                sorted(
                    self._items,
                    key=lambda kv: str((kv[1] or {}).get(field, "")).lower(),
                )
            )

        def stream(self):
            return [MockDoc(k, v) for k, v in self._items]

    class MockCollection:
        def __init__(self, store):
            self._store = store

        def document(self, doc_id):
            key = str(doc_id)

            def _set(val):
                self._store[key] = dict(val)

            return SimpleNamespace(
                get=lambda: MockDoc(key, self._store.get(key)),
                set=_set,
            )

        def order_by(self, field):
            return MockQuery(list(self._store.items())).order_by(field)

        def stream(self):
            return [MockDoc(k, v) for k, v in self._store.items()]

    stores = {
        "districts": {str(k): dict(v) for k, v in districts_by_id.items()},
        "diseases": {str(k): dict(v) for k, v in diseases_by_id.items()},
    }
    return SimpleNamespace(
        collection=lambda name: MockCollection(stores.setdefault(name, {}))
    )


class TestMedicalRouterConsolidation(unittest.TestCase):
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

        state = models.State(id=1, name="Karnataka")
        d1 = models.District(id=1, name="Mysuru", state_id=1)
        d2 = models.District(id=2, name="Kodagu", state_id=1)
        t1 = models.Taluk(id=10, name="Mysuru Taluk", district_id=1)
        t2 = models.Taluk(id=20, name="Madikeri", district_id=2)

        self.sup_mysuru = models.User(
            id=1,
            username="sup_mysuru",
            full_name="Sup Mysuru",
            role="medical_supervisor",
            is_active=True,
            firebase_uid="fb-sup-1",
            supervisor_district_id=1,
        )
        self.sup_unassigned = models.User(
            id=2,
            username="sup_unassigned",
            full_name="Sup Unassigned",
            role="medical_supervisor",
            is_active=True,
            firebase_uid="fb-sup-none",
            supervisor_district_id=None,
        )
        self.agent_user_1 = models.User(
            id=3,
            username="agent_mysuru",
            full_name="Agent Mysuru",
            role="agent",
            is_active=True,
            firebase_uid="fb-agent-1",
        )
        self.agent_user_2 = models.User(
            id=4,
            username="agent_kodagu",
            full_name="Agent Kodagu",
            role="agent",
            is_active=True,
            firebase_uid="fb-agent-2",
        )
        self.citizen_user = models.User(
            id=5,
            username="citizen1",
            full_name="Citizen One",
            role="citizen",
            is_active=True,
            firebase_uid="fb-cit-1",
        )
        self.admin_user = models.User(
            id=6,
            username="admin1",
            full_name="Admin One",
            role="admin",
            is_active=True,
            firebase_uid="fb-adm-1",
        )

        self.db.add_all(
            [
                state,
                d1,
                d2,
                t1,
                t2,
                self.sup_mysuru,
                self.sup_unassigned,
                self.agent_user_1,
                self.agent_user_2,
                self.citizen_user,
                self.admin_user,
            ]
        )
        self.db.flush()

        self.agent_1 = models.Agent(id=1, user_id=self.agent_user_1.id, taluk_id=10)
        self.agent_2 = models.Agent(id=2, user_id=self.agent_user_2.id, taluk_id=20)
        self.db.add_all([self.agent_1, self.agent_2])
        self.db.flush()

        self.emerging_mysuru = models.EmergingDiseaseReport(
            id=1,
            agent_id=self.agent_1.id,
            taluk_id=10,
            reported_name="Mystery Fever A",
            suspected_cases=4,
            symptoms="High fever",
            description="Cluster in Mysuru",
            status="PENDING",
        )
        self.emerging_kodagu = models.EmergingDiseaseReport(
            id=2,
            agent_id=self.agent_2.id,
            taluk_id=20,
            reported_name="Mystery Rash B",
            suspected_cases=6,
            symptoms="Skin rash",
            description="Cluster in Kodagu",
            status="PENDING",
        )
        self.db.add_all([self.emerging_mysuru, self.emerging_kodagu])
        self.db.commit()

        self.mock_fs = _make_firestore_mock(
            districts_by_id={
                "1": {"id": 1, "name": "Mysuru", "state_id": 1},
                "2": {"id": 2, "name": "Kodagu", "state_id": 1},
            },
            diseases_by_id={
                "2": {
                    "id": 2,
                    "name": "Malaria",
                    "description": "Vector-borne",
                    "is_active": True,
                },
                "1": {
                    "id": 1,
                    "name": "Dengue",
                    "description": "Mosquito-borne",
                },
            },
        )

    def tearDown(self):
        self.db.close()
        self.engine.dispose()

    def test_01_no_duplicate_medical_routes_and_legacy_router_unregistered(self):
        med_routes = []
        for route in app.routes:
            path = getattr(route, "path", "")
            if path.startswith("/medical") and not path.startswith("/medical-chat"):
                for method in getattr(route, "methods", set()):
                    med_routes.append(
                        (
                            method,
                            path,
                            route.endpoint.__module__,
                            route.endpoint.__name__,
                        )
                    )

        counts = Counter((m, p) for m, p, _, _ in med_routes)
        duplicates = {k: v for k, v in counts.items() if v > 1}
        self.assertEqual(duplicates, {})

        legacy_routes = [r for r in med_routes if r[2] == "app.routers.medical"]
        self.assertEqual(legacy_routes, [])

        # GET /medical/diseases is served by medical_supervisor
        diseases_handlers = [
            (m, p, mod, fn)
            for m, p, mod, fn in med_routes
            if (m, p) == ("GET", "/medical/diseases")
        ]
        self.assertEqual(
            diseases_handlers,
            [("GET", "/medical/diseases", "app.routers.medical_supervisor", "medical_diseases")],
        )

        # Legacy un-isolated emerging approve/reject endpoints are not registered
        self.assertNotIn(("POST", "/medical/emerging/{report_id}/approve"), counts)
        self.assertNotIn(("POST", "/medical/emerging/{report_id}/reject"), counts)

    def test_02_get_medical_diseases_preserves_frontend_schema(self):
        with patch("app.firestore_db.db", self.mock_fs):
            result = medical_supervisor.medical_diseases(
                db=self.db,
                user=self.sup_mysuru,
            )

        self.assertIsInstance(result, list)
        self.assertEqual(len(result), 2)
        # Ordered by name: Dengue before Malaria
        self.assertEqual(
            result[0],
            {
                "id": 1,
                "name": "Dengue",
                "description": "Mosquito-borne",
                "is_active": True,
            },
        )
        self.assertEqual(
            result[1],
            {
                "id": 2,
                "name": "Malaria",
                "description": "Vector-borne",
                "is_active": True,
            },
        )

    def test_03_only_medical_supervisor_authorized(self):
        for unauthorized in (self.citizen_user, self.agent_user_1, self.admin_user):
            with self.assertRaises(HTTPException) as ctx:
                medical_supervisor.supervisor_only(current_user=unauthorized)
            self.assertEqual(ctx.exception.status_code, 403)

        allowed = medical_supervisor.supervisor_only(current_user=self.sup_mysuru)
        self.assertEqual(allowed.id, self.sup_mysuru.id)

    def test_04_emerging_review_verify_existing_and_reject(self):
        with patch("app.firestore_db.db", self.mock_fs):
            verified = medical_supervisor.review_emerging(
                report_id=1,
                payload=schemas.EmergingDiseaseReview(
                    decision="VERIFY_EXISTING",
                    mapped_disease_id=1,
                    review_notes="Confirmed dengue cluster",
                ),
                db=self.db,
                user=self.sup_mysuru,
            )
            self.assertEqual(verified["status"], "APPROVED")
            self.assertEqual(verified["mapped_disease_id"], 1)
            self.assertEqual(verified["review_notes"], "Confirmed dengue cluster")

            rejected = medical_supervisor.review_emerging(
                report_id=1,
                payload=schemas.EmergingDiseaseReview(
                    decision="REJECT",
                    review_notes="Duplicate entry",
                ),
                db=self.db,
                user=self.sup_mysuru,
            )
            self.assertEqual(rejected["status"], "REJECTED")
            self.assertEqual(rejected["review_notes"], "Duplicate entry")

    def test_05_emerging_review_verify_new_registers_disease(self):
        with (
            patch("app.firestore_db.db", self.mock_fs),
            patch("app.firestore_db.get_next_id", return_value=99),
        ):
            res = medical_supervisor.review_emerging(
                report_id=1,
                payload=schemas.EmergingDiseaseReview(
                    decision="VERIFY_NEW",
                    new_disease_name="Kyasanur Novel",
                    new_disease_description="Emerging tick-borne",
                    review_notes="New disease registered",
                ),
                db=self.db,
                user=self.sup_mysuru,
            )

        self.assertEqual(res["status"], "APPROVED")
        self.assertEqual(res["mapped_disease_id"], 99)

        with patch("app.firestore_db.db", self.mock_fs):
            diseases = medical_supervisor.medical_diseases(
                db=self.db, user=self.sup_mysuru
            )
        names = [d["name"] for d in diseases]
        self.assertIn("Kyasanur Novel", names)

    def test_06_emerging_district_isolation_enforced(self):
        with patch("app.firestore_db.db", self.mock_fs):
            visible = medical_supervisor.emerging(
                status=None,
                taluk_id=None,
                db=self.db,
                user=self.sup_mysuru,
            )
            self.assertEqual([r["id"] for r in visible], [1])

            with self.assertRaises(HTTPException) as ctx:
                medical_supervisor.review_emerging(
                    report_id=2,
                    payload=schemas.EmergingDiseaseReview(
                        decision="REJECT",
                        review_notes="Cross-district attempt",
                    ),
                    db=self.db,
                    user=self.sup_mysuru,
                )
            self.assertEqual(ctx.exception.status_code, 404)

    def test_07_existing_supervisor_overview_and_unassigned_403_intact(self):
        with patch("app.firestore_db.db", self.mock_fs):
            ov = medical_supervisor.overview(
                db=self.db,
                user=self.sup_mysuru,
            )
            self.assertEqual(ov["district"]["name"], "Mysuru")

            with self.assertRaises(HTTPException) as ctx:
                medical_supervisor.overview(
                    db=self.db,
                    user=self.sup_unassigned,
                )
            self.assertEqual(ctx.exception.status_code, 403)


if __name__ == "__main__":
    unittest.main(verbosity=2)
