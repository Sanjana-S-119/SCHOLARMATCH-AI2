"""Student profile, education and ownership tests."""

from extensions import mongo


def test_profile_document_created_once(logged_in_client, student):
    profile = logged_in_client.get("/api/student/profile")
    assert profile.status_code == 200
    user = mongo.db.users.find_one({"email": student["email"]})
    assert mongo.db.students.count_documents({"user_id": user["_id"]}) == 1


def test_profile_update_persists_in_database(logged_in_client):
    response = logged_in_client.put(
        "/api/student/profile",
        json={"state": "Karnataka", "district": "Bengaluru", "community_category": "SC",
              "annual_family_income": 250000, "gender": "Female"},
    )
    assert response.status_code == 200
    saved = logged_in_client.get("/api/student/profile").json["data"]["student"]
    assert saved["state"] == "Karnataka"
    assert saved["annual_family_income"] == 250000


def test_profile_update_rejects_invalid_values(logged_in_client):
    response = logged_in_client.put("/api/student/profile", json={"community_category": "Unknown"})
    assert response.status_code == 400
    bad_income = logged_in_client.put("/api/student/profile", json={"annual_family_income": -5})
    assert bad_income.status_code == 400


def test_education_record_created_and_updated(logged_in_client):
    initial = logged_in_client.get("/api/student/education")
    assert initial.status_code == 200
    assert initial.json["data"]
    response = logged_in_client.put(
        "/api/student/education",
        json={"education_level": "Undergraduate", "course_name": "Medicine", "percentage": 91.5, "cgpa": 9.1},
    )
    assert response.status_code == 200
    saved = logged_in_client.get("/api/student/education").json["data"]
    assert saved["course_name"] == "Medicine"
    assert saved["percentage"] == 91.5


def test_education_validation(logged_in_client):
    assert logged_in_client.put("/api/student/education", json={"percentage": 150}).status_code == 400
    assert logged_in_client.put("/api/student/education", json={"education_level": "PhD"}).status_code == 400


def test_student_cannot_see_another_student_profile(client, student, logged_in_client):
    client.post(
        "/api/auth/register",
        json={"full_name": "Second Student", "email": "second@student.test", "password": "StrongPass1!"},
    )
    profile = logged_in_client.get("/api/student/profile").json["data"]
    assert profile["student"]["user_id"] != ""
    assert "second@student.test" not in str(profile)


def test_dashboard_uses_real_database_values(complete_profile, scholarship):
    response = complete_profile.get("/api/student/dashboard")
    assert response.status_code == 200
    data = response.json["data"]
    assert data["counts"]["eligible_scholarships"] == 1
    assert data["profile"]["percentage"] > 0
    assert data["recent_scholarships"][0]["scholarship_name"] == scholarship["scholarship_name"]
