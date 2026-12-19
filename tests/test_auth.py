"""Application startup, registration, login, logout and session security tests."""

from flask import Flask

from app import initialize_database
from config import TestingConfig
from extensions import mongo
from tests.conftest import COLLECTIONS


def test_application_startup_and_health(client, app):
    assert app.config["TESTING"] is True
    response = client.get("/health")
    assert response.status_code == 200
    assert response.json["data"]["status"] == "ok"


def test_missing_mongodb_uri_is_reported_not_faked():
    probe = Flask(__name__)
    probe.config.from_object(TestingConfig)
    probe.config["MONGODB_URI"] = ""
    assert initialize_database(probe) is False
    assert probe.config["DATABASE_AVAILABLE"] is False


def test_database_unavailable_returns_503(client, app):
    app.config["DATABASE_AVAILABLE"] = False
    response = client.get("/api/scholarships")
    assert response.status_code == 503
    assert "MONGODB_URI" in response.json["message"]
    app.config["DATABASE_AVAILABLE"] = True


def test_registration_creates_user_profile_and_education(client):
    response = client.post(
        "/api/auth/register",
        json={"full_name": "New Student", "email": "new@student.test", "password": "StrongPass1!"},
    )
    assert response.status_code == 201
    assert response.json["data"]["role"] == "student"
    assert "password_hash" not in response.json["data"]
    user = mongo.db.users.find_one({"email": "new@student.test"})
    assert user is not None
    assert mongo.db.students.count_documents({"user_id": user["_id"]}) == 1
    assert mongo.db.education.count_documents({"user_id": user["_id"]}) == 1


def test_duplicate_email_is_rejected(client, student):
    response = client.post(
        "/api/auth/register",
        json={"full_name": "Another Student", "email": student["email"], "password": "StrongPass1!"},
    )
    assert response.status_code == 400
    assert "already" in str(response.json["errors"]).lower()


def test_password_is_hashed_not_plaintext(client):
    client.post(
        "/api/auth/register",
        json={"full_name": "Hash Test", "email": "hash@student.test", "password": "StrongPass1!"},
    )
    user = mongo.db.users.find_one({"email": "hash@student.test"})
    assert user["password_hash"] != "StrongPass1!"
    assert user["password_hash"].startswith("$2")


def test_invalid_registration_payload(client):
    response = client.post(
        "/api/auth/register", json={"full_name": "A", "email": "bad-email", "password": "weak"}
    )
    assert response.status_code == 400
    assert response.json["success"] is False


def test_login_and_me(client, student):
    response = client.post(
        "/api/auth/login", json={"email": student["email"], "password": "StudentPass1!"}
    )
    assert response.status_code == 200
    me = client.get("/api/auth/me")
    assert me.status_code == 200
    assert me.json["data"]["email"] == student["email"]


def test_wrong_password_fails(client, student):
    response = client.post(
        "/api/auth/login", json={"email": student["email"], "password": "WrongPass1!"}
    )
    assert response.status_code == 401


def test_logout_destroys_session(logged_in_client, student):
    assert logged_in_client.get("/api/auth/me").status_code == 200
    response = logged_in_client.post("/api/auth/logout")
    assert response.status_code == 200
    assert logged_in_client.get("/api/auth/me").status_code == 401


def test_protected_pages_require_login(client):
    for path in ("/dashboard", "/profile", "/education", "/applications", "/recommendations", "/admin"):
        response = client.get(path)
        assert response.status_code in (302, 403), (path, response.status_code)


def test_login_rate_limit(client, student, app):
    for _ in range(app.config["LOGIN_MAX_FAILED_ATTEMPTS"]):
        client.post("/api/auth/login", json={"email": student["email"], "password": "nope"})
    response = client.post(
        "/api/auth/login", json={"email": student["email"], "password": "StudentPass1!"}
    )
    assert response.status_code == 429


def test_csrf_enabled_in_non_test_config():
    from config import ProductionConfig

    assert ProductionConfig.WTF_CSRF_ENABLED is True
    assert ProductionConfig.SESSION_COOKIE_HTTPONLY is True
    assert ProductionConfig.SESSION_COOKIE_SAMESITE == "Lax"


def test_all_seven_collections_exist(client):
    for name in COLLECTIONS:
        assert name in mongo.db.list_collection_names()
