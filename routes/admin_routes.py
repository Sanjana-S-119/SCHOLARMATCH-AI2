"""Protected administrator pages and APIs."""

import logging
from functools import wraps

from flask import Blueprint, abort, redirect, render_template, request, url_for
from flask_login import current_user
from werkzeug.exceptions import BadRequest

from models import scholarship_model, user_model
from services import scholarship_service
from utils.decorators import api_admin_required, db_required
from utils.helpers import api_response, json_body, log_event, pagination_values, public_user
from utils.validators import ValidationError, optional_string, parse_bool, validate_object_id

logger = logging.getLogger("scholarmatch")
admin_bp = Blueprint("admin", __name__)


def admin_page_required(fn):
    @wraps(fn)
    def wrapper(*args, **kwargs):
        if not current_user.is_authenticated:
            return redirect(url_for("auth.login_page"))
        if current_user.role != "admin":
            abort(403)
        return fn(*args, **kwargs)

    return wrapper


@admin_bp.route("/admin")
@admin_page_required
def admin_dashboard_page():
    return render_template("admin_dashboard.html")


@admin_bp.route("/admin/scholarships")
@admin_page_required
def admin_scholarships_page():
    return render_template("admin_scholarships.html")


@admin_bp.route("/admin/scholarships/add")
@admin_page_required
def admin_add_scholarship_page():
    return render_template("admin_add_scholarship.html")


@admin_bp.route("/admin/scholarships/<scholarship_id>/edit")
@admin_page_required
def admin_edit_scholarship_page(scholarship_id):
    return render_template("admin_edit_scholarship.html", scholarship_id=scholarship_id)


@admin_bp.route("/admin/students")
@admin_page_required
def admin_students_page():
    return render_template("admin_students.html")


@admin_bp.route("/admin/applications")
@admin_page_required
def admin_applications_page():
    return render_template("admin_applications.html")


@admin_bp.route("/api/admin/dashboard")
@api_admin_required
@db_required
def admin_dashboard_api():
    return api_response("Administrator dashboard data", data=scholarship_service.admin_stats())


@admin_bp.route("/api/admin/students")
@api_admin_required
@db_required
def admin_students_api():
    page, limit = pagination_values(request.args)
    search = request.args.get("q", "")
    students = user_model.list_users(search, "student", (page - 1) * limit, limit)
    total = user_model.count_users(search, "student")
    return api_response(
        "Students retrieved",
        data={
            "items": [public_user(student) for student in students],
            "page": page,
            "limit": limit,
            "pages": max(1, (total + limit - 1) // limit),
            "total": total,
        },
    )


@admin_bp.route("/api/admin/students/<user_id>", methods=["PATCH"])
@api_admin_required
@db_required
def admin_update_student(user_id):
    try:
        user_id = validate_object_id(user_id, "student id")
        payload = json_body()
        changes = {}
        if "is_active" in payload:
            changes["is_active"] = parse_bool(payload["is_active"], "is_active")
        if "full_name" in payload:
            from utils.validators import validate_person_name

            changes["full_name"] = validate_person_name(payload["full_name"])
        user = user_model.update_user(user_id, changes)
        if not user:
            return api_response("Student not found", status=404)
        log_event("student_account_updated", "Student account updated by administrator", actor_id=current_user.id)
        return api_response("Student account updated", data=public_user(user))
    except (ValidationError, ValueError) as exc:
        return api_response("Could not update student", errors=str(exc), status=400)


@admin_bp.route("/api/admin/students/<user_id>", methods=["DELETE"])
@api_admin_required
@db_required
def admin_delete_student(user_id):
    try:
        user_id = validate_object_id(user_id, "student id")
        if not user_model.delete_user(user_id):
            return api_response("Student not found", status=404)
        return api_response("Student account deleted")
    except (BadRequest, ValidationError) as exc:
        return api_response(str(exc), status=400)


@admin_bp.route("/api/admin/scholarships")
@api_admin_required
@db_required
def admin_scholarships_api():
    data = scholarship_service.listing(request.args, include_inactive=True)
    return api_response("Scholarships retrieved", data=data)


@admin_bp.route("/api/admin/scholarships/<scholarship_id>/status", methods=["PATCH"])
@api_admin_required
@db_required
def admin_scholarship_status(scholarship_id):
    try:
        scholarship_id = validate_object_id(scholarship_id, "scholarship id")
        is_active = parse_bool(json_body().get("is_active"), "is_active")
        if not scholarship_model.set_active(scholarship_id, is_active, actor_id=current_user.id):
            return api_response("Scholarship not found", status=404)
        log_event(
            "scholarship_status_changed",
            f"Scholarship {'activated' if is_active else 'deactivated'}",
            actor_id=current_user.id,
            metadata={"scholarship_id": scholarship_id},
        )
        return api_response("Scholarship status updated")
    except (ValidationError, ValueError) as exc:
        return api_response("Could not update status", errors=str(exc), status=400)


@admin_bp.route("/api/admin/scholarships/<scholarship_id>/verify", methods=["POST"])
@api_admin_required
@db_required
def admin_scholarship_verify(scholarship_id):
    try:
        scholarship_id = validate_object_id(scholarship_id, "scholarship id")
    except ValidationError as exc:
        return api_response("Could not verify scholarship", errors=str(exc), status=400)
    notes = optional_string(json_body().get("notes", ""), "notes", 500)
    if not scholarship_model.mark_verified(scholarship_id, current_user.id, notes):
        return api_response("Scholarship not found", status=404)
    log_event(
        "scholarship_verified",
        "Scholarship verified by administrator",
        actor_id=current_user.id,
        metadata={"scholarship_id": scholarship_id, "notes": notes},
    )
    return api_response("Scholarship marked as verified")
