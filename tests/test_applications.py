"""Application tracking, ownership, timeline and bookmark tests."""

from extensions import mongo


def test_create_track_update_and_delete(logged_in_client, scholarship):
    response = logged_in_client.post(
        "/api/applications", json={"scholarship_id": str(scholarship["_id"]), "notes": "Collecting documents"}
    )
    assert response.status_code == 201, response.json
    app_id = response.json["data"]["_id"]
    assert response.json["data"]["application_status"] == "Interested"
    assert "SM-" in response.json["data"]["application_reference"]

    updated = logged_in_client.put(
        "/api/applications/" + app_id,
        json={"application_status": "Applied", "notes": "Applied on official portal"},
    )
    assert updated.status_code == 200
    assert len(updated.json["data"]["status_history"]) == 2
    assert logged_in_client.delete("/api/applications/" + app_id).status_code == 200


def test_duplicate_tracking_is_prevented(logged_in_client, scholarship):
    payload = {"scholarship_id": str(scholarship["_id"])}
    assert logged_in_client.post("/api/applications", json=payload).status_code == 201
    duplicate = logged_in_client.post("/api/applications", json=payload)
    assert duplicate.status_code == 409
    assert mongo.db.applications.count_documents({}) == 1


def test_application_ownership_is_enforced(client, logged_in_client, scholarship, student):
    client.post(
        "/api/auth/register",
        json={"full_name": "Other Student", "email": "other@student.test", "password": "StrongPass1!"},
    )
    first = logged_in_client.post("/api/applications", json={"scholarship_id": str(scholarship["_id"])})
    assert first.status_code == 201
    app_id = first.json["data"]["_id"]
    client.post("/api/auth/logout")
    client.post("/api/auth/login", json={"email": "other@student.test", "password": "StrongPass1!"})
    assert client.put("/api/applications/" + app_id, json={"application_status": "Applied"}).status_code == 403
    assert client.delete("/api/applications/" + app_id).status_code == 403


def test_invalid_status_and_scholarship(logged_in_client, scholarship):
    assert logged_in_client.post(
        "/api/applications", json={"scholarship_id": str(scholarship["_id"]), "application_status": "Unknown"}
    ).status_code == 400
    assert logged_in_client.post("/api/applications", json={"scholarship_id": "bad-id"}).status_code == 400


def test_save_and_remove_bookmark(logged_in_client, scholarship):
    saved = logged_in_client.post("/api/saved-scholarships", json={"scholarship_id": str(scholarship["_id"])})
    assert saved.status_code == 201
    duplicate = logged_in_client.post("/api/saved-scholarships", json={"scholarship_id": str(scholarship["_id"])})
    assert duplicate.status_code == 200
    items = logged_in_client.get("/api/saved-scholarships").json["data"]
    assert len(items) == 1
    assert items[0]["scholarship"]["scholarship_name"] == scholarship["scholarship_name"]
    assert logged_in_client.delete("/api/saved-scholarships/" + items[0]["_id"]).status_code == 200
    assert logged_in_client.get("/api/saved-scholarships").json["data"] == []


def test_admin_can_update_any_application(admin_client, logged_in_client, scholarship):
    created = logged_in_client.post("/api/applications", json={"scholarship_id": str(scholarship["_id"])})
    app_id = created.json["data"]["_id"]
    response = admin_client.put(
        "/api/admin/applications/" + app_id, json={"application_status": "Under Review"}
    )
    assert response.status_code == 200
    assert response.json["data"]["application_status"] == "Under Review"
