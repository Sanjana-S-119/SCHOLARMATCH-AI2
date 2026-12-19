"""ScholarMatch AI Flask application factory and WSGI entry point."""

import logging
import os
import sys

from flask import Flask, jsonify, render_template, request

from config import get_config
from extensions import bcrypt, csrf, login_manager, mongo
from models import initialize_indexes
from models.user_model import LoginUser
from routes.admin_routes import admin_bp
from routes.application_routes import application_bp
from routes.auth_routes import auth_bp
from routes.recommendation_routes import recommendation_bp
from routes.scholarship_routes import scholarship_bp
from routes.student_routes import student_bp
from utils.helpers import api_response

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s %(levelname)s %(name)s: %(message)s",
    handlers=[logging.StreamHandler(sys.stdout)],
)
logger = logging.getLogger("scholarmatch")


def initialize_database(app):
    """Verify a real MongoDB connection and create indexes. Never fakes success."""
    uri = app.config.get("MONGODB_URI")
    if not uri:
        app.config["DATABASE_AVAILABLE"] = False
        logger.critical("MONGODB_URI is not configured. Database-backed features are disabled.")
        return False
    try:
        mongo.init_app(app, uri=uri)
        mongo.cx.admin.command("ping")  # real round-trip verification
        initialize_indexes(mongo.db)
        app.config["DATABASE_AVAILABLE"] = True
        logger.info("MongoDB connection verified. Database '%s' is ready.", app.config.get("MONGODB_DB"))
        return True
    except Exception:
        app.config["DATABASE_AVAILABLE"] = False
        logger.exception("MongoDB connection or index initialization failed")
        return False


def create_app(config_name=None):
    config_class = get_config(config_name)
    app = Flask(__name__, instance_relative_config=True, static_folder="static", template_folder="templates")
    app.config.from_object(config_class)

    if app.config.get("FLASK_CONFIG") == "production" or config_class.__name__ == "ProductionConfig":
        if not os.environ.get("SECRET_KEY"):
            raise RuntimeError("SECRET_KEY must be set in production")

    os.makedirs(app.instance_path, exist_ok=True)
    bcrypt.init_app(app)
    csrf.init_app(app)
    login_manager.init_app(app)

    @login_manager.user_loader
    def load_user(user_id):
        if not app.config.get("DATABASE_AVAILABLE"):
            return None
        from models.user_model import find_by_id

        user = find_by_id(user_id)
        return LoginUser(user) if user and user.get("is_active") else None

    @login_manager.unauthorized_handler
    def unauthorized():
        if request.path.startswith("/api/"):
            return jsonify({"success": False, "message": "Authentication required"}), 401
        from flask import redirect, url_for

        return redirect(url_for("auth.login_page"))

    initialize_database(app)

    for blueprint in (auth_bp, student_bp, scholarship_bp, application_bp, recommendation_bp, admin_bp):
        app.register_blueprint(blueprint)

    @app.context_processor
    def inject_template_globals():
        from datetime import datetime

        return {"now_year": datetime.utcnow().year, "active": ""}

    @app.route("/")
    def home():
        return render_template("index.html")

    @app.route("/health")
    def health():
        available = bool(app.config.get("DATABASE_AVAILABLE"))
        status = "ok" if available else "database_unavailable"
        return api_response(
            "Service is running" if available else "Database connection unavailable",
            data={"status": status, "database": "connected" if available else "disconnected"},
            status=200 if available else 503,
        )

    @app.route("/api/csrf-token")
    def csrf_token_endpoint():
        from flask_wtf.csrf import generate_csrf

        return api_response("CSRF token issued", data={"csrf_token": generate_csrf()})

    @app.errorhandler(404)
    def not_found(_error):
        if request.path.startswith("/api/"):
            return api_response("Resource not found", status=404)
        return render_template("404.html"), 404

    @app.errorhandler(403)
    def forbidden(_error):
        if request.path.startswith("/api/"):
            return api_response("Permission denied", status=403)
        return render_template("500.html", message="You do not have permission to view this page."), 403

    @app.errorhandler(500)
    def internal_error(error):
        logger.exception("Unhandled application error: %s", error)
        if request.path.startswith("/api/"):
            return api_response("An internal error occurred", status=500)
        return render_template("500.html"), 500

    @app.after_request
    def security_headers(response):
        response.headers["X-Content-Type-Options"] = "nosniff"
        response.headers["X-Frame-Options"] = "SAMEORIGIN"
        response.headers["Referrer-Policy"] = "strict-origin-when-cross-origin"
        if request.path.startswith("/api/"):
            response.headers["Cache-Control"] = "no-store"
        return response

    @app.cli.command("init-db")
    def init_db_command():
        ok = initialize_database(app)
        logger.info("Index initialization %s", "completed" if ok else "failed")
        if not ok:
            raise SystemExit(1)

    return app


app = create_app()

if __name__ == "__main__":
    app.run(host="0.0.0.0", port=int(os.environ.get("PORT", 5000)), debug=app.config.get("DEBUG", False))
