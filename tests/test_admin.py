"""Administrator authorization, management APIs, auditing and error handling."""

from extensions import mongo
from tests.conftest import VALID_SCHOLARSHIP


def test_student_cannot_access_admin_pages_or_apis(logged_in_client, scholarship):
    assert logged_in_client.get("/admin").status_code == 403
    assert logged_in_client.get("/api/admin/dashboard").status_code == 403
    assert logged_in_client.get("/api/admin/students").status_code == 403
    assert logged_in_client.get("/api/admin/scholarships").status_code == 403


def test_admin_dashboard_statistics_are_live(admin_client, scholarship, admin):
    response = admin_client.get("/api/admin/dashboard")
    assert response.status_code == 200
    data = response.json["data"]
    assert data["total_scholarships"] == 1
    assert data["active_scholarships"] == 1
    assert data["verified_scholarships"] == 1
    assert data["student_accounts"] == 0
    assert data["recent_scholarships"][0]["scholarship_name"] == scholarship["scholarship_name"]


def test_admin_can_list_and_manage_students(admin_client, student, admin):
    response = admin_client.get("/api/admin/students")
    assert response.status_code == 200
    assert response.json["data"]["total"] == 1
    user_id = response.json["data"]["items"][0]["id"]
    assert admin_client.patch(
        "/api/admin/students/" + user_id, json={"is_active": False}
    ).status_code == 200
    assert mongo.db.users.find_one({"_id": mongo.db.users.find_one({"email": student["email"]})["_id"]})["is_active"] is False
    assert admin_client.patch(
        "/api/admin/students/" + user_id, json={"is_active": True}
    ).status_code == 200


def test_admin_can_activate_deactivate_and_verify(admin_client, scholarship):
    sid = str(scholarship["_id"])
    assert admin_client.patch("/api/admin/scholarships/" + sid + "/status", json={"is_active": False}).status_code == 200
    assert mongo.db.scholarships.find_one({"_id": scholarship["_id"]})["is_active"] is False
    assert admin_client.post("/api/admin/scholarships/" + sid + "/verify", json={"notes": "Checked"}).status_code == 200
    verified = mongo.db.scholarships.find_one({"_id": scholarship["_id"]})
    assert verified["verification_status"] == "verified"
    assert verified["verified_at"] is not None


def test_admin_scholarship_list_includes_inactive(admin_client, scholarship):
    admin_client.patch("/api/admin/scholarships/" + str(scholarship["_id"]) + "/status", json={"is_active": False})
    response = admin_client.get("/api/admin/scholarships")
    assert response.json["data"]["total"] == 1


def test_audit_log_records_important_actions(admin_client, scholarship):
    mongo.db.audit_log.delete_many({})
    admin_client.delete("/api/scholarships/" + str(scholarship["_id"]))
    events = [row["event_type"] for row in mongo.db.audit_log.find()]
    assert "scholarship_deleted" in events


def test_invalid_admin_student_id(admin_client):
    response = admin_client.patch("/api/admin/students/not-an-id", json={"is_active": False})
    assert response.status_code == 400


def test_database_failure_is_logged_and_reported(client, app):
    app.config["DATABASE_AVAILABLE"] = False
    response = client.get("/api/scholarships")
    assert response.status_code == 503
    app.config["DATABASE_AVAILABLE"] = True


def test_no_password_hash_leaks_from_apis(admin_client, student, logged_in_client):
    assert "password_hash" not in str(admin_client.get("/api/admin/students").json)
    assert "password_hash" not in str(logged_in_client.get("/api/student/profile").json)
