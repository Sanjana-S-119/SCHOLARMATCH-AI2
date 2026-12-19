"""Scholarship discovery pages/APIs, eligibility checker and bookmarks."""

import logging

from flask import Blueprint, render_template, request
from flask_login import current_user, login_required
from pymongo.errors import PyMongoError

from models import education_model, saved_scholarship_model, scholarship_model, student_model
from services import scholarship_service
from services.eligibility_service import evaluate
from utils.decorators import api_admin_required, api_login_required, db_required
from utils.helpers import api_response, json_body, log_event
from utils.validators import ValidationError, validate_object_id

logger = logging.getLogger("scholarmatch")
scholarship_bp = Blueprint("scholarships", __name__)


@scholarship_bp.route("/scholarships")
def scholarships_page():
    return render_template("scholarships.html")


@scholarship_bp.route("/scholarships/<scholarship_id>")
def scholarship_details_page(scholarship_id):
    return render_template("scholarship_details.html", scholarship_id=scholarship_id)


@scholarship_bp.route("/saved-scholarships")
@login_required
def saved_page():
    return render_template("saved_scholarships.html")


@scholarship_bp.route("/api/scholarships")
@db_required
def list_scholarships_api():
    try:
        return api_response("Scholarships retrieved", data=scholarship_service.listing(request.args))
    except (ValueError, ValidationError) as exc:
        return api_response("Invalid filter", errors=str(exc), status=400)
    except PyMongoError:
        logger.exception("Scholarship search failed")
        return api_response("Scholarship search failed", status=500)


@scholarship_bp.route("/api/scholarships/<scholarship_id>")
@db_required
def scholarship_details_api(scholarship_id):
    try:
        scholarship_id = validate_object_id(scholarship_id, "scholarship id")
        doc = scholarship_service.detail(
            scholarship_id, current_user.id if current_user.is_authenticated else None
        )
        if not doc:
            return api_response("Scholarship not found", status=404)
        return api_response("Scholarship retrieved", data=doc)
    except ValidationError as exc:
        return api_response("Invalid scholarship ID", errors=str(exc), status=400)


@scholarship_bp.route("/api/scholarships", methods=["POST"])
@api_admin_required
@db_required
def create_scholarship_api():
    try:
        doc = scholarship_model.create_scholarship(json_body(), actor_id=current_user.id)
        log_event(
            "scholarship_created",
            f"Scholarship created: {doc['scholarship_name']}",
            actor_id=current_user.id,
            metadata={"scholarship_id": str(doc["_id"])},
        )
        return api_response("Scholarship created", data=doc, status=201)
    except ValidationError as exc:
        return api_response("Scholarship could not be created", errors=str(exc), status=400)
    except PyMongoError:
        logger.exception("Scholarship creation failed")
        return api_response("Scholarship could not be created", status=500)


@scholarship_bp.route("/api/scholarships/<scholarship_id>", methods=["PUT"])
@api_admin_required
@db_required
def update_scholarship_api(scholarship_id):
    try:
        doc = scholarship_model.update_scholarship(scholarship_id, json_body(), actor_id=current_user.id)
        if not doc:
            return api_response("Scholarship not found", status=404)
        log_event(
            "scholarship_updated",
            f"Scholarship updated: {doc['scholarship_name']}",
            actor_id=current_user.id,
            metadata={"scholarship_id": scholarship_id},
        )
        return api_response("Scholarship updated", data=doc)
    except ValidationError as exc:
        return api_response("Scholarship could not be updated", errors=str(exc), status=400)


@scholarship_bp.route("/api/scholarships/<scholarship_id>", methods=["DELETE"])
@api_admin_required
@db_required
def delete_scholarship_api(scholarship_id):
    try:
        if not scholarship_model.delete_scholarship(scholarship_id):
            return api_response("Scholarship not found", status=404)
        log_event(
            "scholarship_deleted",
            "Scholarship deleted",
            actor_id=current_user.id,
            metadata={"scholarship_id": scholarship_id},
            severity="warning",
        )
        return api_response("Scholarship deleted")
    except ValidationError as exc:
        return api_response("Invalid scholarship ID", errors=str(exc), status=400)


@scholarship_bp.route("/api/scholarships/<scholarship_id>/check", methods=["POST"])
@api_login_required
@db_required
def check_eligibility_api(scholarship_id):
    """Run the eligibility checker without overwriting saved recommendations."""
    doc = scholarship_model.get_by_id(scholarship_id)
    if not doc:
        return api_response("Scholarship not found", status=404)
    result = evaluate(
        student_model.get_by_user_id(current_user.id),
        education_model.get_by_user_id(current_user.id),
        doc,
    )
    return api_response("Eligibility checked", data={"method": "rule_based", **result})


@scholarship_bp.route("/api/saved-scholarships")
@api_login_required
@db_required
def list_saved():
    items = saved_scholarship_model.list_for_user(current_user.id)
    from extensions import mongo

    enriched = []
    for item in items:
        scholarship = mongo.db.scholarships.find_one({"_id": item["scholarship_id"]})
        if scholarship:
            item["scholarship"] = scholarship_model.decorate(scholarship)
        enriched.append(item)
    return api_response("Saved scholarships retrieved", data=enriched)


@scholarship_bp.route("/api/saved-scholarships", methods=["POST"])
@api_login_required
@db_required
def add_saved():
    try:
        scholarship_id = validate_object_id(json_body().get("scholarship_id"), "scholarship_id")
    except ValidationError as exc:
        return api_response("Could not save scholarship", errors=str(exc), status=400)
    if not scholarship_model.get_by_id(scholarship_id):
        return api_response("Scholarship not found", status=404)
    saved = saved_scholarship_model.add(current_user.id, scholarship_id)
    if not saved:
        return api_response("Scholarship is already saved", data=None)
    return api_response("Scholarship saved", data=saved, status=201)


@scholarship_bp.route("/api/saved-scholarships/<saved_id>", methods=["DELETE"])
@api_login_required
@db_required
def remove_saved(saved_id):
    try:
        if not saved_scholarship_model.remove_by_id(saved_id, current_user.id):
            return api_response("Saved scholarship not found", status=404)
        return api_response("Bookmark removed")
    except Exception:
        return api_response("Invalid saved scholarship ID", status=400)
