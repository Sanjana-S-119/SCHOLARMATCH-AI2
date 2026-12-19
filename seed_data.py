"""Administrative setup utilities.

This file deliberately contains NO scholarship records. Scholarships enter the
database only through the protected admin dashboard or a verified JSON import
with official source URLs.

Usage:
    python seed_data.py init-admin
    python seed_data.py import-scholarships path/to/verified-scholarships.json
"""

import json
import sys

from app import app, initialize_database
from models import scholarship_model, user_model
from utils.helpers import log_event
from utils.validators import ValidationError, validate_email, validate_password, validate_person_name


def init_admin():
    email = validate_email(app.config.get("ADMIN_EMAIL"), "ADMIN_EMAIL")
    password = validate_password(app.config.get("ADMIN_PASSWORD"), "ADMIN_PASSWORD")
    name = app.config.get("ADMIN_NAME") or "ScholarMatch Administrator"
    name = validate_person_name(name, "ADMIN_NAME")
    with app.app_context():
        if not initialize_database(app):
            raise RuntimeError("Cannot create administrator: MongoDB is unavailable")
        if user_model.find_by_email(email):
            print("An account with this email already exists; administrator was not modified.")
            return False
        # Admin role can only be created from environment variables via this CLI.
        user_model.create_user(name, email, password, role="admin", email_verified=True)
        log_event("admin_bootstrapped", "Initial administrator created from environment variables")
        print("Administrator account created successfully.")
        return True


def import_scholarships(path):
    with app.app_context():
        if not initialize_database(app):
            raise RuntimeError("Cannot import scholarships: MongoDB is unavailable")
        with open(path, "r", encoding="utf-8") as handle:
            records = json.load(handle)
        if not isinstance(records, list):
            raise ValidationError("Import file must contain a JSON array")
        created = 0
        for record in records:
            record["verification_status"] = "verified"
            if not record.get("official_source_url"):
                raise ValidationError("Every imported scholarship must include an official source URL")
            scholarship_model.create_scholarship(record)
            created += 1
        log_event("scholarships_imported", f"Imported {created} verified scholarship records")
        print(f"Imported {created} verified scholarship records.")
        return created


if __name__ == "__main__":
    command = sys.argv[1] if len(sys.argv) > 1 else ""
    try:
        if command == "init-admin":
            init_admin()
        elif command == "import-scholarships" and len(sys.argv) > 2:
            import_scholarships(sys.argv[2])
        else:
            print(__doc__)
            sys.exit(1)
    except (ValidationError, RuntimeError, OSError, json.JSONDecodeError) as error:
        print(f"Error: {error}")
        sys.exit(1)
