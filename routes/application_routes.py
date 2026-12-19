"""Application tracking APIs (internal tracking, never external submission)."""

import logging

from flask import Blueprint, render_template, request
from flask_login import current_user, login_required

from models import application_model, scholarship_model
from utils.decorators import api_admin_required, api_login_required, db_required
from utils.helpers import api_response, json_body, log_event
from utils.validators import ValidationError, optional_string, validate_object_id

logger = logging.getLogger("scholarmatch")
application_bp = Blueprint("applications", __name__)


def _decorate(doc):
    result = dict(doc)
    scholarship = scholarship_model.get_by_id(doc.get("scholarship_id"))
    if scholarship:
        result["scholarship"] = {
            "id": str(scholarship["_id"]),
            "scholarship_name": scholarship.get("scholarship_name", ""),
            "provider_name": scholarship.get("provider_name", ""),
            "application_deadline": scholarship.get("application_deadline"),
            "official_application_url": scholarship.get("official_application_url", ""),
            "is_active": scholarship.get("is_active", False),
        }
    return result


@application_bp.route("/applications")
@login_required
def applications_page():
    return render_template("applications.html")


@application_bp.route("/api/applications")
@api_login_required
@db_required
def list_applications():
    status = request.args.get("status", "")
    docs = application_model.list_for_user(current_user.id, status=status)
    return api_response(
        "Applications retrieved",
        data={
            "items": [_decorate(doc) for doc in docs],
            "total": application_model.count_for_user(current_user.id, status),
            "statuses": list(application_model.APPLICATION_STATUSES),
            "summary": application_model.status_summary(current_user.id),
        },
    )


@application_bp.route("/api/applications", methods=["POST"])
@api_login_required
@db_required
def create_application():
    try:
        scholarship_id = validate_object_id(json_body().get("scholarship_id"), "scholarship_id")
        notes = optional_string(json_body().get("notes", ""), "notes", 4000)
        status = json_body().get("application_status", "Interested")
        if not scholarship_model.get_by_id(scholarship_id):
            return api_response("Scholarship not found", status=404)
        doc = application_model.create_application(current_user.id, scholarship_id, notes, status)
        log_event(
            "application_tracking_created",
            "Application tracking record created",
            actor_id=current_user.id,
            metadata={"scholarship_id": str(scholarship_id)},
        )
        return api_response("Application tracking started", data=_decorate(doc), status=201)
    except ValidationError as exc:
        return api_response("Could not create tracking record", errors=str(exc), status=400)
    except ValueError as exc:
        return api_response("Could not create tracking record", errors=str(exc), status=409)


@application_bp.route("/api/applications/<application_id>", methods=["PUT"])
@api_login_required
@db_required
def update_application(application_id):
    try:
        doc = application_model.update_application(application_id, current_user.id, json_body())
        if not doc:
            return api_response("Application record not found", status=404)
        return api_response("Application updated", data=_decorate(doc))
    except PermissionError as exc:
        return api_response(str(exc), status=403)
    except (ValueError, ValidationError) as exc:
        return api_response("Could not update application", errors=str(exc), status=400)


@application_bp.route("/api/applications/<application_id>", methods=["DELETE"])
@api_login_required
@db_required
def delete_application(application_id):
    try:
        if not application_model.delete_application(application_id, current_user.id):
            return api_response("Application record not found", status=404)
        return api_response("Tracking record removed")
    except PermissionError as exc:
        return api_response(str(exc), status=403)


@application_bp.route("/api/admin/applications")
@api_admin_required
@db_required
def admin_list_applications():
    docs = application_model.list_all(request.args.get("search", ""), request.args.get("status", ""))
    return api_response(
        "Applications retrieved",
        data={
            "items": [_decorate(doc) for doc in docs],
            "total": application_model.count_all(request.args.get("search", ""), request.args.get("status", "")),
        },
    )


@application_bp.route("/api/admin/applications/<application_id>", methods=["PUT"])
@api_admin_required
@db_required
def admin_update_application(application_id):
    try:
        doc = application_model.update_application(
            application_id, current_user.id, json_body(), actor_role="admin"
        )
        if not doc:
            return api_response("Application record not found", status=404)
        log_event("application_admin_updated", "Application updated by administrator", actor_id=current_user.id)
        return api_response("Application updated", data=_decorate(doc))
    except (ValueError, ValidationError) as exc:
        return api_response("Could not update application", errors=str(exc), status=400)
