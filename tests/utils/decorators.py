"""Authorization and database availability decorators for JSON APIs."""

from functools import wraps

from flask import current_app, jsonify
from flask_login import current_user


def api_login_required(fn):
    @wraps(fn)
    def wrapper(*args, **kwargs):
        if not current_user.is_authenticated:
            return jsonify({"success": False, "message": "Authentication required"}), 401
        if not current_user.is_active:
            return jsonify({"success": False, "message": "Account is inactive"}), 403
        return fn(*args, **kwargs)

    return wrapper


def api_admin_required(fn):
    @wraps(fn)
    def wrapper(*args, **kwargs):
        if not current_user.is_authenticated:
            return jsonify({"success": False, "message": "Authentication required"}), 401
        if getattr(current_user, "role", None) != "admin" or not current_user.is_active:
            return jsonify({"success": False, "message": "Administrator access required"}), 403
        return fn(*args, **kwargs)

    return wrapper


def db_required(fn):
    @wraps(fn)
    def wrapper(*args, **kwargs):
        if not current_app.config.get("DATABASE_AVAILABLE"):
            return jsonify(
                {
                    "success": False,
                    "message": "Database is unavailable. Check MONGODB_URI and MongoDB connectivity.",
                }
            ), 503
        return fn(*args, **kwargs)

    return wrapper
