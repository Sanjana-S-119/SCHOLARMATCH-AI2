"""Recommendation generation, eligibility rules and explainability."""

from extensions import mongo
from services.eligibility_service import evaluate
from tests.conftest import VALID_SCHOLARSHIP


def test_eligibility_all_criteria_match(complete_profile, scholarship):
    from models import education_model, student_model

    result = evaluate(
        student_model.get_by_user_id(complete_profile.get("/api/auth/me").json["data"]["id"]),
        education_model.get_by_user_id(complete_profile.get("/api/auth/me").json["data"]["id"]),
        scholarship,
    )
    assert result["eligibility_status"] == "eligible"
    assert result["criteria_evaluated"] >= 6
    assert result["matching_score"] <= 95
    assert any("percentage" in reason for reason in result["matching_reasons"])
    assert any("official source" in item.lower() for item in result["missing_requirements"])


def test_eligibility_detects_hard_failures(complete_profile):
    user_id = complete_profile.get("/api/auth/me").json["data"]["id"]
    from models import education_model, student_model

    student = student_model.get_by_user_id(user_id)
    education = education_model.get_by_user_id(user_id)
    strict = dict(VALID_SCHOLARSHIP)
    strict["minimum_percentage"] = 95
    strict["maximum_family_income"] = 100000
    strict["eligible_genders"] = ["Male"]
    strict["eligible_states"] = ["Tamil Nadu"]
    result = evaluate(student, education, strict)
    assert result["eligibility_status"] == "ineligible"
    assert len(result["ineligibility_reasons"]) >= 3


def test_eligibility_reports_missing_information(logged_in_client):
    user_id = logged_in_client.get("/api/auth/me").json["data"]["id"]
    from models import education_model, student_model

    result = evaluate(
        student_model.get_by_user_id(user_id), education_model.get_by_user_id(user_id), VALID_SCHOLARSHIP
    )
    assert result["eligibility_status"] == "partial"
    assert any("missing" in item.lower() for item in result["missing_requirements"])


def test_generate_persists_recommendations(complete_profile, scholarship):
    response = complete_profile.post("/api/recommendations/generate", json={})
    assert response.status_code == 200, response.json
    assert response.json["data"]["generated"] == 1
    assert response.json["data"]["method"] == "rule_based"
    user_id = response.json["data"]
    stored = mongo.db.recommendations.find_one({"scholarship_id": scholarship["_id"]})
    assert stored is not None
    assert stored["recommendation_method"] == "rule_based"
    assert stored["matching_score"] <= 95


def test_recommendation_list_and_duplicate_prevention(complete_profile, scholarship):
    complete_profile.post("/api/recommendations/generate", json={})
    complete_profile.post("/api/recommendations/generate", json={})
    assert mongo.db.recommendations.count_documents({}) == 1
    response = complete_profile.get("/api/recommendations")
    assert response.status_code == 200
    item = response.json["data"]["items"][0]
    assert item["scholarship"]["scholarship_name"] == scholarship["scholarship_name"]
    assert item["matching_reasons"]
    assert item["missing_requirements"]


def test_expired_and_unverified_scholarships_are_excluded(admin_client, complete_profile):
    from models.scholarship_model import create_scholarship

    expired = dict(VALID_SCHOLARSHIP)
    expired.update({"scholarship_name": "Old Scheme", "application_deadline": "2020-01-01", "application_start_date": "2019-01-01"})
    create_scholarship(expired)
    unverified = dict(VALID_SCHOLARSHIP)
    unverified.update({"scholarship_name": "Unverified Scheme", "verification_status": "pending"})
    create_scholarship(unverified)
    response = complete_profile.post("/api/recommendations/generate", json={})
    assert response.json["data"]["generated"] == 0


def test_eligibility_checker_does_not_save(complete_profile, scholarship):
    assert mongo.db.recommendations.count_documents({}) == 0
    response = complete_profile.post("/api/scholarships/" + str(scholarship["_id"]) + "/check", json={})
    assert response.status_code == 200
    assert response.json["data"]["method"] == "rule_based"
    assert mongo.db.recommendations.count_documents({}) == 0
