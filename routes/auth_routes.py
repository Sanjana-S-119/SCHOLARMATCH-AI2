"""Authentication pages and APIs."""

import logging

from flask import Blueprint, redirect, render_template, request, session, url_for
from flask_login import current_user, login_required, login_user, logout_user
from werkzeug.exceptions import BadRequest

from services import auth_service
from utils.decorators import db_required
from utils.helpers import api_response, json_body, log_event, public_user
from utils.validators import ValidationError, validate_email, validate_password

logger = logging.getLogger("scholarmatch")
auth_bp = Blueprint("auth", __name__)


@auth_bp.route("/login")
def login_page():
    if current_user.is_authenticated:
        return redirect(url_for("student.dashboard_page"))
    return render_template("login.html")


@auth_bp.route("/register")
def register_page():
    if current_user.is_authenticated:
        return redirect(url_for("student.dashboard_page"))
    return render_template("register.html")


@auth_bp.route("/verify-email")
def verify_email_page():
    return render_template("verify_email.html", token=request.args.get("token", ""))


@auth_bp.route("/api/auth/register", methods=["POST"])
@db_required
def register():
    try:
        payload = json_body()
        user = auth_service.register_student(payload)
        return api_response("Account created. Check your email to verify your address.", data=public_user(user), status=201)
    except ValidationError as exc:
        return api_response("Registration failed", errors=str(exc), status=400)
    except Exception:
        logger.exception("Registration error")
        return api_response("Registration failed", errors="Could not create account", status=500)


@auth_bp.route("/api/auth/login", methods=["POST"])
@db_required
def login():
    from models.user_model import LoginUser

    try:
        payload = json_body()
        email = validate_email(payload.get("email"), "email")
        password = payload.get("password")
        if not isinstance(password, str) or not password:
            raise ValidationError("Password is required")
        user = auth_service.authenticate(email, password, ip_address=request.remote_addr or "unknown")
        if not user:
            return api_response("Invalid email or password", status=401)
        login_user(LoginUser(user), remember=bool(payload.get("remember")), duration=None)
        session.permanent = True
        return api_response("Login successful", data=public_user(user))
    except auth_service.RateLimitError as exc:
        log_event("rate_limited_login", "Login rate limit reached", severity="warning")
        response = api_response("Too many failed login attempts. Please try again later.", status=429)
        response[0].headers["Retry-After"] = str(exc.retry_after)
        return response
    except ValidationError as exc:
        return api_response("Login failed", errors=str(exc), status=400)
    except Exception:
        logger.exception("Login error")
        return api_response("Login failed", errors="Could not complete login", status=500)


@auth_bp.route("/api/auth/logout", methods=["POST"])
@login_required
def logout():
    log_event("logout", "User signed out", actor_id=current_user.id)
    logout_user()
    session.clear()
    return api_response("Logged out successfully")


@auth_bp.route("/api/auth/me")
def me():
    if not current_user.is_authenticated:
        return api_response("Not authenticated", status=401)
    return api_response(
        "Authenticated",
        data={
            "id": current_user.id,
            "full_name": current_user.full_name,
            "email": current_user.email,
            "role": current_user.role,
            "email_verified": current_user.email_verified,
        },
    )


@auth_bp.route("/api/auth/change-password", methods=["POST"])
@login_required
@db_required
def change_password():
    try:
        payload = json_body()
        auth_service.change_password(
            current_user.id, payload.get("current_password", ""), payload.get("new_password", "")
        )
        return api_response("Password changed successfully")
    except ValidationError as exc:
        return api_response("Password change failed", errors=str(exc), status=400)
    except BadRequest as exc:
        return api_response("Password change failed", errors=str(exc), status=400)
    except Exception:
        logger.exception("Password change error")
        return api_response("Password change failed", status=500)


@auth_bp.route("/api/auth/verify-email", methods=["POST"])
@db_required
def verify_email():
    from models.user_model import verify_email_token

    token = json_body().get("token", "")
    user = verify_email_token(str(token))
    if not user:
        return api_response("Invalid or expired verification link", status=400)
    return api_response("Email verified successfully")


@auth_bp.route("/api/auth/resend-verification", methods=["POST"])
@login_required
@db_required
def resend_verification():
    sent = auth_service.resend_verification(current_user.id)
    if not sent:
        return api_response("Email is already verified or mail is not configured")
    return api_response("Verification email sent")
