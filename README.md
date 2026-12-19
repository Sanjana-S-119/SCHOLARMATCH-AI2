# ScholarMatch AI

A full-stack, database-backed scholarship discovery and application-tracking application. Students build a verified profile, see transparent rule-based eligibility matches, bookmark opportunities, and track their own application progress. Administrators manage scholarship records from protected pages; every record must have an official source URL before it can be published.

**This is guidance software.** Matching scores are explanations, not eligibility guarantees. The app never submits applications to external portals; it links to the official website and tracks your progress privately.

---

## 1. What is implemented

- Flask REST API with server-rendered Bootstrap 5 pages and vanilla JavaScript controllers.
- MongoDB Atlas via Flask-PyMongo/PyMongo. Real connection ping and index creation at startup; no fake fallback database.
- Eight collections: the seven required domain collections (`users`, `students`, `education`, `scholarships`, `applications`, `saved_scholarships`, `recommendations`) plus `audit_log` for security events and the administrator audit trail.
- Bcrypt password hashing, Flask-Login sessions, global CSRF protection (`X-CSRF-Token`), role checks, ownership checks, login lockout, `HttpOnly`/`SameSite` cookies, and security response headers.
- Administrator account created only from environment variables via `seed_data.py init-admin`. There is no public admin registration endpoint.
- Transparent rule-based recommendation engine with capped scores (max 95), `eligible` / `partial` / `ineligible` statuses, per-criterion reasons, missing-information lists, and a mandatory "verify on official source" advisory. Optional external AI explanations are used only when `AI_API_KEY` and `AI_API_URL` are configured and the call succeeds; failures fall back to rule-based output.
- No invented scholarship seed records. Scholarships enter the database only through the admin UI or a verified JSON import that requires `official_source_url`.
- Pytest suite using `mongomock` by default so tests never touch production data.

---

## 2. Local setup

### Prerequisites

- Python 3.11 or newer
- A MongoDB Atlas cluster (or a local MongoDB instance for development)
- SMTP credentials only if you want real verification emails

```powershell
cd "C:\Users\DELL\Desktop\scholarmatch ai\ScholarMatch-AI"
py -3.11 -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install --upgrade pip
python -m pip install -r requirements.txt
python -m pip install -r requirements-dev.txt   # tests only
```

Copy the environment template and fill in real values:

```powershell
Copy-Item .env.example .env
```

Generate a production `SECRET_KEY`:

```powershell
python -c "import secrets; print(secrets.token_hex(32))"
```

### MongoDB Atlas configuration

1. Create a cluster and a database user with read/write access to the database.
2. Under **Network Access**, allow your current IP (local development) and Render's egress IPs (deployment), or `0.0.0.0/0` if you accept the broader exposure.
3. Copy the connection string and include the database name, for example:
   `mongodb+srv://USER:PASSWORD@cluster.mongodb.net/scholarmatch_ai?retryWrites=true&w=majority`
4. Set `MONGODB_URI` to that string in `.env`.

Startup verifies the connection with `ping` and creates indexes. If `MONGODB_URI` is missing or unreachable, `/health` returns HTTP 503 and database-backed endpoints return HTTP 503 with an explicit configuration message. The app does **not** silently switch to fake data. To rebuild indexes manually:

```powershell
flask --app app init-db
```

### Administrator bootstrap

Set `ADMIN_EMAIL` and `ADMIN_PASSWORD` in `.env`, then run:

```powershell
python seed_data.py init-admin
```

The command is idempotent: if the email already exists, nothing is changed. The password is validated and bcrypt-hashed. To create additional administrators, change the environment values and run the command again with a different email.

### Importing verified scholarships

Use the admin pages (`/admin/scholarships/add`) for individual records. For bulk import, prepare a JSON **array** of objects containing the fields below (placeholder values shown; they are not real scholarship data):

```json
[
  {
    "scholarship_name": "<name from the official notice>",
    "provider_name": "<official provider>",
    "description": "<summary from the official notice>",
    "scholarship_category": "<Merit | Need-based | Government | State | Corporate | Other>",
    "education_levels": ["<level>"],
    "eligible_courses": ["<course or leave array empty>"],
    "eligible_states": ["<state or All India>"],
    "eligible_categories": ["<General | OBC | SC | ST | EWS | Minority | Other>"],
    "eligible_genders": [],
    "minimum_percentage": 0,
    "maximum_family_income": 0,
    "award_amount": "<amount as published>",
    "application_start_date": "YYYY-MM-DD",
    "application_deadline": "YYYY-MM-DD",
    "required_documents": ["<document>"],
    "eligibility_conditions": [],
    "official_source_url": "https://<official-domain>/<notice>",
    "official_application_url": "https://<official-domain>/<apply>",
    "is_active": true,
    "verification_notes": "<what you checked and when>"
  }
]
```

Then run:

```powershell
python seed_data.py import-scholarships path\to\verified-scholarships.json
```

The importer forces `verification_status` to `verified`, rejects any record without `official_source_url`, validates all fields, and audits the operation. Only import records you have actually checked against the official source.

### Run locally

```powershell
flask --app app run --debug
```

Open <http://127.0.0.1:5000>. Set `FLASK_CONFIG=production` only when `SECRET_KEY` is set and `COOKIE_SECURE=true` (HTTPS).

---

## 3. Main routes

| Page | Purpose |
| --- | --- |
| `/` | Public landing page |
| `/login`, `/register`, `/verify-email` | Authentication |
| `/dashboard` | Live counts, profile progress, matches, recent scholarships |
| `/profile`, `/education` | Student profile and education details |
| `/scholarships`, `/scholarships/<id>` | Search, filters, details, eligibility check, bookmark, tracking |
| `/recommendations`, `/saved-scholarships`, `/applications` | Matches, bookmarks, private application tracker |
| `/admin`, `/admin/scholarships`, `/admin/scholarships/add`, `/admin/scholarships/<id>/edit`, `/admin/students`, `/admin/applications` | Administrator-only pages |
| `/health` | Database-aware health check |

JSON APIs live under `/api/...`: `auth`, `student/profile`, `student/education`, `student/dashboard`, `scholarships`, `saved-scholarships`, `applications`, `recommendations`, and `admin/*`. All state-changing browser requests send the CSRF token from `<meta name="csrf-token">` in the `X-CSRF-Token` header; `GET /api/csrf-token` issues a refreshed token after login.

---

## 4. Testing

```powershell
python -m pytest -q
```

The suite defaults to `mongomock`, exercising real model/query code in memory. To run the same suite against a real MongoDB server (never point this at a production Atlas database):

```powershell
$env:USE_REAL_MONGO_FOR_TESTS='1'
$env:TEST_MONGODB_URI='mongodb://127.0.0.1:27017'
python -m pytest -q
```

Coverage includes startup/health, missing-database handling, registration/login/logout, hashing, rate limiting, profile and education validation, scholarship CRUD/search/sort/pagination, official-link requirements, eligibility rules, recommendation persistence and de-duplication, bookmarks, application ownership/timeline, admin authorization/statistics/auditing, and server-rendered pages/static assets.

### Final testing report — 18 December 2026

| Check | Command | Result |
| --- | --- | --- |
| Syntax compile | `python -m compileall -q .` | **PASS** |
| Full Pytest suite | `python -m pytest -q` | **60 passed in 47.36s** (final rerun) |
| Health check with isolated DB | `GET /health` in startup smoke test | **200, `{"status":"ok","database":"connected"}`** |
| Missing `MONGODB_URI` | Automated test | **Database disabled; endpoints return 503 (no fake data)** |
| CSRF enabled outside testing | Automated test | **PASS** |
| Gunicorn config check | `python -m gunicorn --check-config app:app` | **Not runnable on this Windows host** (`fcntl` is Linux-only); intended for Linux/Render |

Honest limitations: no MongoDB Atlas credentials were supplied, so a live Atlas connection was **not** verified. Tests ran under `mongomock`, not a real MongoDB server. A local MongoDB Server installation attempt timed out. No live SMTP or external AI provider was configured or tested. No GitHub push or Render deployment was performed from this environment. Do not treat this report as evidence of a deployed service.

---

## 5. Deploy to Render

1. Push the project to a GitHub repository (see below).
2. In Render, create a **Web Service** pointing at that repository.
3. Runtime: **Python 3.11+**.
4. Build command: `pip install -r requirements.txt`
5. Start command: `gunicorn app:app` (also declared in `Procfile`).
6. Add environment variables in the Render dashboard: `FLASK_CONFIG=production`, `MONGODB_URI`, `MONGODB_DB`, `SECRET_KEY`, `COOKIE_SECURE=true`, `ADMIN_EMAIL`, `ADMIN_PASSWORD`, and optional `MAIL_*` / `AI_*` values.
7. Allow Render's egress IPs in Atlas Network Access.
8. After the first deploy, run the admin bootstrap and import from a local shell that has the **same** `MONGODB_URI`, or use Render's Shell tab:
   `python seed_data.py init-admin` and `python seed_data.py import-scholarships <file>`.
9. Verify `https://<your-service>.onrender.com/health` returns `status: ok`.

Render's free-tier filesystem is ephemeral, but this app stores all persistent state in MongoDB Atlas. Session cookies are signed with `SECRET_KEY`; cookies are `Secure`, `HttpOnly`, and `SameSite=Lax` in production.

---

## 6. Push to GitHub

Git is **not installed** in the current environment, so no repository, commit, or push has been made. On a machine with Git:

```powershell
cd "C:\Users\DELL\Desktop\scholarmatch ai\ScholarMatch-AI"
git init
git add .
git commit -m "ScholarMatch AI: MongoDB-backed scholarship platform"
git remote add origin https://github.com/<your-account>/<your-repo>.git
git branch -M main
git push -u origin main
```

`.gitignore` excludes `.env`, caches, virtual environments, and logs. Confirm with `git status` that no `.env` or credentials are staged before pushing.

---

## 7. Security and honesty notes

- Passwords are bcrypt hashes; plaintext passwords are never stored or returned.
- Admin role cannot be obtained through registration or a JSON payload.
- Failed logins are counted in `audit_log`; repeated failures trigger HTTP 429.
- Every scholarship displayed in discovery/recommendations must be active, verified, and not expired; official source links are shown on the detail page.
- Matching is explainable and capped below 100%. Missing profile data produces `partial` results rather than a false "eligible" claim.
- Email verification links only work when SMTP is configured; without it the app logs that the email was not sent and leaves the account unverified.
- External AI is strictly optional. If it is not configured or fails, results are transparently labelled `rule_based`.
