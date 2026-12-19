"""Isolated in-memory MongoDB fixtures.

Tests never touch production data. mongomock implements the real PyMongo API
used by the application, so models, queries and indexes are exercised without
requiring a live Atlas cluster. Set TEST_MONGODB_URI to a real local MongoDB
instance to run the same suite against a real server.
"""

import os

import mongomock
import pytest

os.environ.setdefault("FLASK_CONFIG", "testing")
os.environ.setdefault("TEST_MONGODB_URI", "mongodb://127.0.0.1:27017")
os.environ.setdefault("TEST_MONGODB_DB", "scholarmatch_test")

from extensions import mongo  # noqa: E402


def _mock_init(app, uri=None, *args, **kwargs):
    mongo.cx = mongomock.MongoClient()
    mongo.db = mongo.cx[app.config["MONGODB_DB"]]


if os.environ.get("USE_REAL_MONGO_FOR_TESTS") != "1":
    mongo.init_app = _mock_init

import app as app_module  # noqa: E402
from models import initialize_indexes  # noqa: E402
from models import user_model  # noqa: E402
from utils.helpers import utcnow  # noqa: E402

COLLECTIONS = (
    "users", "students", "education", "scholarships", "applications",
    "saved_scholarships", "recommendations", "audit_log",
)

VALID_SCHOLARSHIP = {
    "scholarship_name": "Test Merit Scholarship",
    "provider_name": "Test Education Board",
    "description": "Merit scholarship for undergraduate students.",
    "scholarship_category": "Merit",
    "education_levels": ["Undergraduate"],
    "eligible_courses": ["Computer Science"],
    "eligible_states": ["Kerala", "All India"],
    "eligible_categories": ["General", "OBC"],
    "eligible_genders": [],
    "minimum_percentage": 75,
    "maximum_family_income": 500000,
    "award_amount": "₹50,000 per year",
    "application_start_date": "2026-01-01",
    "application_deadline": "2027-12-31",
    "required_documents": ["Marksheet", "Income certificate"],
    "official_application_url": "https://example.gov.in/apply",
    "official_source_url": "https://example.gov.in/scheme",
    "eligibility_conditions": [],
    "verification_status": "verified",
    "is_active": True,
}


@pytest.fixture
def app():
    application = app_module.app
    for name in COLLECTIONS:
        mongo.db[name].delete_many({})
    initialize_indexes(mongo.db)
    application.config["DATABASE_AVAILABLE"] = True
    return application


@pytest.fixture
def client(app):
    return app.test_client()


@pytest.fixture
def admin(app):
    return user_model.create_user(
        "Test Administrator", "admin@scholarmatch.test", "AdminPass1!", role="admin", email_verified=True
    )


@pytest.fixture
def admin_client(app, admin):
    test_client = app.test_client()
    response = test_client.post(
        "/api/auth/login", json={"email": "admin@scholarmatch.test", "password": "AdminPass1!"}
    )
    assert response.status_code == 200, response.json
    return test_client


@pytest.fixture
def student(client):
    response = client.post(
        "/api/auth/register",
        json={
            "full_name": "Test Student",
            "email": "student@scholarmatch.test",
            "password": "StudentPass1!",
        },
    )
    assert response.status_code == 201, response.json
    return response.json["data"]


@pytest.fixture
def logged_in_client(client, student):
    response = client.post(
        "/api/auth/login", json={"email": student["email"], "password": "StudentPass1!"}
    )
    assert response.status_code == 200, response.json
    return client


@pytest.fixture
def scholarship(admin):
    from models.scholarship_model import create_scholarship

    return create_scholarship(dict(VALID_SCHOLARSHIP), actor_id=admin["_id"])


@pytest.fixture
def complete_profile(logged_in_client):
    logged_in_client.put(
        "/api/student/profile",
        json={
            "date_of_birth": "2004-05-10", "gender": "Female", "phone_number": "9876543210",
            "state": "Kerala", "district": "Ernakulam", "community_category": "OBC",
            "annual_family_income": 300000, "first_graduate_status": True,
        },
    )
    logged_in_client.put(
        "/api/student/education",
        json={
            "education_level": "Undergraduate", "course_name": "Computer Science",
            "institution_name": "Test College", "percentage": 85, "current_year": 2,
            "academic_year": "2026-27",
        },
    )
    return logged_in_client
