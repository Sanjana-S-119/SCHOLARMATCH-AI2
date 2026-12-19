"""Registration, login, rate limiting and password/email account workflows."""

from datetime import timedelta
from secrets import token_urlsafe

from extensions import mongo
from models import user_model
from utils.helpers import log_event, send_verification_email, utcnow
from utils.validators import ValidationError, validate_email, validate_password, validate_person_name


class RateLimitError(Exception):
    def __init__(self, retry_after):
        super().__init__("Too many failed login attempts")
        self.retry_after = retry_after


def register_student(payload):
    full_name = validate_person_name(payload.get("full_name"))
    email = validate_email(payload.get("email"))
    password = validate_password(payload.get("password"))
    if user_model.email_exists(email):
        raise ValidationError("An account with this email already exists")

    user = user_model.create_user(full_name, email, password, role="student")
    # One profile document per user prevents duplicate records.
    from models import education_model, student_model

    student_model.ensure_student(user["_id"])
    education_model.ensure_education(user["_id"])

    token = token_urlsafe(32)
    user_model.set_verification_token(user["_id"], token)
    send_verification_email(email, token)
    return user


def authenticate(email, password, ip_address="unknown"):
    from flask import current_app

    email = normalize = (email or "").strip().lower()
    app = current_app._get_current_object()
    window = timedelta(seconds=app.config.get("LOGIN_LOCKOUT_SECONDS", 900))
    cutoff = utcnow() - window
    failures = mongo.db.audit_log.count_documents(
        {
            "event_type": "failed_login",
            "created_at": {"$gte": cutoff},
            "$or": [{"ip_address": ip_address}, {"metadata.email": email}],
        }
    )
    if failures >= app.config.get("LOGIN_MAX_FAILED_ATTEMPTS", 10):
        raise RateLimitError(int(window.total_seconds()))

    user = user_model.find_by_email(normalize)
    if not user_model.check_password(user, password):
        log_event(
            "failed_login",
            f"Failed login attempt for {email}",
            metadata={"email": email},
            severity="warning",
        )
        return None
    if not user.get("is_active"):
        log_event("blocked_login", f"Inactive account attempted login: {email}", severity="warning")
        return None
    log_event("successful_login", f"Successful login for {email}", actor_id=str(user["_id"]))
    return user


def change_password(user_id, current_password, new_password):
    user = user_model.find_by_id(user_id)
    if not user_model.check_password(user, current_password):
        raise ValidationError("Current password is incorrect")
    new_password = validate_password(new_password, "new_password")
    if current_password == new_password:
        raise ValidationError("New password must be different from the current password")
    return user_model.update_password(user_id, new_password)


def resend_verification(user_id):
    user = user_model.find_by_id(user_id)
    if not user:
        raise ValidationError("Account not found")
    if user.get("email_verified"):
        return False
    token = token_urlsafe(32)
    user_model.set_verification_token(user_id, token)
    return send_verification_email(user["email"], token)
