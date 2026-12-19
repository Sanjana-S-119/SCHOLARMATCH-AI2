"""Server-rendered pages and static assets must actually load."""

PUBLIC_PAGES = ("/", "/login", "/register", "/verify-email")
STUDENT_PAGES = (
    "/dashboard", "/profile", "/education", "/scholarships",
    "/recommendations", "/saved-scholarships", "/applications",
)
ADMIN_PAGES = (
    "/admin", "/admin/scholarships", "/admin/scholarships/add",
    "/admin/students", "/admin/applications",
)
STATIC_ASSETS = (
    "/static/css/style.css", "/static/css/dashboard.css", "/static/css/responsive.css",
    "/static/js/main.js", "/static/js/auth.js", "/static/js/dashboard.js",
    "/static/js/scholarships.js", "/static/js/recommendations.js",
    "/static/js/applications.js", "/static/js/admin.js",
)


def assert_page(response, path):
    assert response.status_code == 200, (path, response.status_code)
    body = response.get_data(as_text=True)
    assert '<meta name="csrf-token"' in body, path
    assert 'js/main.js' in body, path


def test_public_pages_render(client):
    for path in PUBLIC_PAGES:
        assert_page(client.get(path), path)


def test_static_assets_are_served(client):
    for path in STATIC_ASSETS:
        response = client.get(path)
        assert response.status_code == 200, path
        assert len(response.data) > 50, path


def test_student_pages_render(logged_in_client, scholarship):
    for path in STUDENT_PAGES + ("/scholarships/" + str(scholarship["_id"]),):
        assert_page(logged_in_client.get(path), path)


def test_admin_pages_render(admin_client, scholarship):
    for path in ADMIN_PAGES + ("/admin/scholarships/" + str(scholarship["_id"]) + "/edit",):
        assert_page(admin_client.get(path), path)


def test_error_pages_render(client):
    missing = client.get("/this-page-does-not-exist")
    assert missing.status_code == 404
    assert "Page not found" in missing.get_data(as_text=True)


def test_frontend_controllers_match_their_pages(logged_in_client, admin_client, scholarship):
    expected = {
        "/dashboard": "js/dashboard.js",
        "/profile": "js/auth.js",
        "/education": "js/auth.js",
        "/scholarships": "js/scholarships.js",
        "/scholarships/" + str(scholarship["_id"]): "js/scholarships.js",
        "/recommendations": "js/recommendations.js",
        "/saved-scholarships": "js/recommendations.js",
        "/applications": "js/applications.js",
    }
    for path, script in expected.items():
        assert script in logged_in_client.get(path).get_data(as_text=True), path
    for path in ("/admin", "/admin/scholarships", "/admin/scholarships/add",
                 "/admin/scholarships/" + str(scholarship["_id"]) + "/edit",
                 "/admin/students", "/admin/applications"):
        assert "js/admin.js" in admin_client.get(path).get_data(as_text=True), path
