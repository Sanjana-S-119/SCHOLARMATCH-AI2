"""Scholarship CRUD, real search/filtering, details and empty states."""

from tests.conftest import VALID_SCHOLARSHIP


def create(admin_client, **overrides):
    payload = dict(VALID_SCHOLARSHIP)
    payload.update(overrides)
    response = admin_client.post("/api/scholarships", json=payload)
    assert response.status_code == 201, response.json
    return response.json["data"]


def test_empty_database_shows_empty_state(client):
    response = client.get("/api/scholarships")
    assert response.status_code == 200
    assert response.json["data"]["items"] == []
    assert response.json["data"]["total"] == 0


def test_admin_can_create_scholarship(admin_client):
    created = create(admin_client)
    assert created["verification_status"] == "verified"
    assert created["official_source_url"].startswith("https://")


def test_student_cannot_create_scholarship(logged_in_client):
    response = logged_in_client.post("/api/scholarships", json=VALID_SCHOLARSHIP)
    assert response.status_code == 403


def test_create_requires_official_source_url(admin_client):
    payload = dict(VALID_SCHOLARSHIP)
    payload.pop("official_source_url")
    response = admin_client.post("/api/scholarships", json=payload)
    assert response.status_code == 400
    assert "source" in str(response.json["errors"]).lower()


def test_invalid_url_and_dates_are_rejected(admin_client):
    payload = dict(VALID_SCHOLARSHIP)
    payload["official_source_url"] = "not-a-url"
    assert admin_client.post("/api/scholarships", json=payload).status_code == 400
    payload = dict(VALID_SCHOLARSHIP)
    payload["application_deadline"] = "2020-01-01"
    payload["application_start_date"] = "2021-01-01"
    assert admin_client.post("/api/scholarships", json=payload).status_code == 400


def test_search_and_filters_change_database_results(admin_client, client):
    create(admin_client)
    create(
        admin_client, scholarship_name="Kerala State Aid", provider_name="State Board",
        education_levels=["Class 12"], eligible_states=["Kerala"], scholarship_category="State",
        maximum_family_income=200000, minimum_percentage=60,
    )
    assert client.get("/api/scholarships?q=Kerala").json["data"]["total"] == 1
    assert client.get("/api/scholarships?level=Class+12").json["data"]["total"] == 1
    assert client.get("/api/scholarships?category=State").json["data"]["total"] == 1
    assert client.get("/api/scholarships?state=Kerala").json["data"]["total"] == 2
    assert client.get("/api/scholarships?income=250000").json["data"]["total"] == 1
    assert client.get("/api/scholarships?income=600000").json["data"]["total"] == 0
    # The percentage filter returns scholarships whose minimum requirement is <= the supplied value.
    assert client.get("/api/scholarships?percentage=80").json["data"]["total"] == 2
    assert client.get("/api/scholarships?percentage=70").json["data"]["total"] == 1
    assert client.get("/api/scholarships?percentage=50").json["data"]["total"] == 0
    assert client.get("/api/scholarships?status=inactive").json["data"]["total"] == 0


def test_sorting_and_pagination(admin_client, client):
    create(admin_client, scholarship_name="Alpha Fund")
    create(admin_client, scholarship_name="Beta Fund")
    response = client.get("/api/scholarships?sort=name&limit=1&page=2")
    data = response.json["data"]
    assert data["total"] == 2 and data["pages"] == 2
    assert data["items"][0]["scholarship_name"] == "Beta Fund"


def test_details_include_official_links_and_flags(admin_client, logged_in_client):
    created = create(admin_client)
    response = logged_in_client.get("/api/scholarships/" + str(created["_id"]))
    assert response.status_code == 200
    data = response.json["data"]
    assert data["official_application_url"].startswith("https://")
    assert data["official_source_url"].startswith("https://")
    assert data["is_open"] is True
    assert "last" in data["verified_at"] or "T" in str(data["verified_at"])
    assert data["is_saved"] is False


def test_expired_scholarship_is_not_open(admin_client, client):
    created = create(
        admin_client, scholarship_name="Expired Fund", application_start_date="2020-01-01",
        application_deadline="2020-12-31",
    )
    response = client.get("/api/scholarships/" + str(created["_id"]))
    assert response.json["data"]["is_open"] is False
    assert response.json["data"]["is_expired"] is True
    assert client.get("/api/scholarships?status=open").json["data"]["total"] == 0


def test_update_and_delete_scholarship(admin_client, client):
    created = create(admin_client)
    updated = admin_client.put(
        "/api/scholarships/" + str(created["_id"]), json={"scholarship_name": "Renamed Scholarship"}
    )
    assert updated.status_code == 200
    assert updated.json["data"]["scholarship_name"] == "Renamed Scholarship"
    assert admin_client.delete("/api/scholarships/" + str(created["_id"])).status_code == 200
    assert client.get("/api/scholarships/" + str(created["_id"])).status_code == 404


def test_invalid_object_id_returns_400(client):
    response = client.get("/api/scholarships/not-an-id")
    assert response.status_code == 400
