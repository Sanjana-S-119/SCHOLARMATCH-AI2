"""Serialization, responses, audit logging and small shared helpers."""

import logging
import smtplib
from datetime import datetime, timezone
from email.message import EmailMessage
from secrets import token_urlsafe

from bson import ObjectId
from flask import current_app, jsonify, request

logger = logging.getLogger("scholarmatch")


def utcnow():
    return datetime.now(timezone.utc).replace(tzinfo=None)


def serialize(value):
    """Recursively convert MongoDB values into JSON-safe values."""
    if isinstance(value, ObjectId):
        return str(value)
    if isinstance(value, datetime):
        return value.isoformat() + "Z"
    if isinstance(value, dict):
        return {key: serialize(item) for key, item in value.items() if key != "password_hash"}
    if isinstance(value, (list, tuple, set)):
        return [serialize(item) for item in value]
    return value


def api_response(message="OK", data=None, errors=None, status=200, **extra):
    payload = {"success": 200 <= status < 300, "message": message}
    if data is not None:
        payload["data"] = serialize(data)
    if errors:
        payload["errors"] = errors if isinstance(errors, (list, dict)) else [str(errors)]
    payload.update(serialize(extra))
    return jsonify(payload), status


def json_body():
    body = request.get_json(silent=True)
    return body if isinstance(body, dict) else {}


def client_ip():
    try:
        forwarded = request.headers.get("X-Forwarded-For", "")
        if forwarded:
            return forwarded.split(",")[0].strip()
        return request.remote_addr or "unknown"
    except RuntimeError:
        # Audit helpers can be called from CLI commands outside a request.
        return "cli"


def log_event(event_type, description, actor_id=None, metadata=None, severity="info"):
    """Write an administrative/security event to the audit collection."""
    try:
        from extensions import mongo

        mongo.db.audit_log.insert_one(
            {
                "event_type": event_type,
                "description": description,
                "actor_id": ObjectId(actor_id) if actor_id and ObjectId.is_valid(str(actor_id)) else None,
                "metadata": serialize(metadata or {}),
                "severity": severity,
                "ip_address": client_ip(),
                "created_at": utcnow(),
            }
        )
    except Exception:  # pragma: no cover - audit failure must not break the request
        logger.exception("Failed to write audit event %s", event_type)


def application_reference():
    return "SM-" + datetime.utcnow().strftime("%Y") + "-" + token_urlsafe(8).upper().replace("-", "0")


def send_verification_email(email, token):
    """Send a verification email when SMTP is configured. Returns True if sent."""
    app = current_app._get_current_object()
    server = app.config.get("MAIL_SERVER")
    if not server:
        logger.info("Mail server not configured; verification email for %s was not sent", email)
        return False
    link = f"{request.host_url.rstrip('/')}/verify-email?token={token}"
    message = EmailMessage()
    message["Subject"] = "Verify your ScholarMatch AI account"
    message["From"] = app.config.get("MAIL_DEFAULT_SENDER") or app.config.get("MAIL_USERNAME") or "noreply@scholarmatch.ai"
    message["To"] = email
    message.set_content(
        "Welcome to ScholarMatch AI.\n\n"
        f"Verify your email address by visiting this link:\n{link}\n\n"
        "This link expires in 24 hours. If you did not register, ignore this message."
    )
    try:
        with smtplib.SMTP(server, app.config.get("MAIL_PORT", 587), timeout=10) as smtp:
            if app.config.get("MAIL_USE_TLS", True):
                smtp.starttls()
            if app.config.get("MAIL_USERNAME") and app.config.get("MAIL_PASSWORD"):
                smtp.login(app.config["MAIL_USERNAME"], app.config["MAIL_PASSWORD"])
            smtp.send_message(message)
        return True
    except Exception:
        logger.exception("Could not send verification email to %s", email)
        return False


def pagination_values(args, default_limit=12, max_limit=60):
    try:
        page = max(1, int(args.get("page", 1)))
    except (TypeError, ValueError):
        page = 1
    try:
        limit = max(1, min(max_limit, int(args.get("limit", default_limit))))
    except (TypeError, ValueError):
        limit = default_limit
    return page, limit


def public_user(user):
    return {
        "id": str(user.get("_id")),
        "full_name": user.get("full_name", ""),
        "email": user.get("email", ""),
        "role": user.get("role", "student"),
        "is_active": bool(user.get("is_active", True)),
        "email_verified": bool(user.get("email_verified", False)),
        "created_at": user.get("created_at"),
    }
