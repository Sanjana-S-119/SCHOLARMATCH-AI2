"""Student profile, education and live dashboard data."""

import logging

from flask import Blueprint, render_template, request
from flask_login import current_user, login_required

from models import application_model, education_model, recommendation_model, saved_scholarship_model, student_model
from models.education_model import LEVELS
from models.user_model import find_by_id, update_user
from models.scholarship_model import decorate as decorate_scholarship
from services import scholarship_service
from services.recommendation_service import decorate_recommendation
from utils.decorators import api_login_required, db_required
from utils.helpers import api_response, json_body, utcnow
from utils.validators import (
    ValidationError,
    optional_string,
    parse_bool,
    parse_date,
    parse_number,
    validate_person_name,
    validate_phone,
)

logger = logging.getLogger("scholarmatch")
student_bp = Blueprint("student", __name__)

GENDERS = ("", "Male", "Female", "Transgender", "Other")
CATEGORIES = ("", "General", "OBC", "SC", "ST", "EWS", "Minority", "Other")


@student_bp.route("/dashboard")
@login_required
def dashboard_page():
    return render_template("dashboard.html")


@student_bp.route("/profile")
@login_required
def profile_page():
    return render_template("profile.html")


@student_bp.route("/education")
@login_required
def education_page():
    return render_template("education.html")


@student_bp.route("/api/student/profile")
@api_login_required
@db_required
def get_profile():
    student = student_model.get_by_user_id(current_user.id)
    account = find_by_id(current_user.id) or {}
    return api_response(
        "Profile retrieved",
        data={
            "student": student or {},
            "user": {"full_name": account.get("full_name", ""), "email": account.get("email", "")},
        },
    )


@student_bp.route("/api/student/profile", methods=["PUT"])
@api_login_required
@db_required
def put_profile():
    try:
        payload = json_body()
        values = {}
        if "full_name" in payload:
            update_user(current_user.id, {"full_name": validate_person_name(payload["full_name"])})
        if "date_of_birth" in payload:
            values["date_of_birth"] = parse_date(payload["date_of_birth"], "date_of_birth")
        if "gender" in payload:
            gender = str(payload["gender"] or "")
            if gender not in GENDERS:
                raise ValidationError("Invalid gender")
            values["gender"] = gender
        if "phone_number" in payload:
            values["phone_number"] = validate_phone(payload["phone_number"])
        for field in ("state", "district"):
            if field in payload:
                values[field] = optional_string(payload[field], field, 100)
        if "community_category" in payload:
            category = str(payload["community_category"] or "")
            if category not in CATEGORIES:
                raise ValidationError("Invalid community category")
            values["community_category"] = category
        if "annual_family_income" in payload:
            values["annual_family_income"] = parse_number(
                payload["annual_family_income"], "annual_family_income", 0, 100_000_000
            )
        if "first_graduate_status" in payload:
            value = payload["first_graduate_status"]
            values["first_graduate_status"] = None if value in (None, "") else parse_bool(value, "first_graduate_status")
        if "disability_status" in payload:
            value = payload["disability_status"]
            values["disability_status"] = None if value in (None, "") else parse_bool(value, "disability_status")
        student = student_model.update_student(current_user.id, values)
        return api_response("Profile saved", data=student)
    except ValidationError as exc:
        return api_response("Profile could not be saved", errors=str(exc), status=400)
    except Exception:
        logger.exception("Profile update error")
        return api_response("Profile could not be saved", status=500)


@student_bp.route("/api/student/education")
@api_login_required
@db_required
def get_education():
    return api_response("Education details retrieved", data=education_model.get_by_user_id(current_user.id) or {})


@student_bp.route("/api/student/education", methods=["PUT"])
@api_login_required
@db_required
def put_education():
    try:
        payload = json_body()
        values = {}
        if "education_level" in payload:
            level = str(payload["education_level"] or "")
            if level not in LEVELS:
                raise ValidationError("Invalid education level")
            values["education_level"] = level
        for field in ("course_name", "institution_name", "university", "previous_qualification"):
            if field in payload:
                values[field] = optional_string(payload[field], field, 150)
        if "academic_year" in payload:
            values["academic_year"] = optional_string(payload["academic_year"], "academic_year", 30)
        if "current_year" in payload:
            values["current_year"] = parse_number(payload["current_year"], "current_year", 1, 10, integer=True)
        if "percentage" in payload:
            values["percentage"] = parse_number(payload["percentage"], "percentage", 0, 100)
        if "cgpa" in payload:
            values["cgpa"] = parse_number(payload["cgpa"], "cgpa", 0, 10)
        education = education_model.update_education(current_user.id, values)
        return api_response("Education details saved", data=education)
    except ValidationError as exc:
        return api_response("Education details could not be saved", errors=str(exc), status=400)
    except Exception:
        logger.exception("Education update error")
        return api_response("Education details could not be saved", status=500)


@student_bp.route("/api/student/dashboard")
@api_login_required
@db_required
def dashboard_data():
    from extensions import mongo

    user_id = current_user.id
    student = student_model.get_by_user_id(user_id)
    education = education_model.get_by_user_id(user_id)
    recs = recommendation_model.list_for_user(user_id, skip=0, limit=4)
    rec_total = recommendation_model.count_for_user(user_id)
    now = utcnow()
    recent_docs = mongo.db.scholarships.find(
        {
            "is_active": True,
            "verification_status": "verified",
            "$or": [{"application_deadline": {"$gte": now}}, {"application_deadline": None}],
        }
    ).sort("created_at", -1).limit(4)

    return api_response(
        "Dashboard data retrieved",
        data={
            "user": {"full_name": current_user.full_name, "role": current_user.role},
            "profile": student_model.profile_completion(student, education),
            "student": student or {},
            "education": education or {},
            "counts": {
                "eligible_scholarships": scholarship_service.count_open_and_verified(),
                "saved": saved_scholarship_model.count_for_user(user_id),
                "applications": application_model.count_for_user(user_id),
                "recommendations": recommendation_model.count_for_user(user_id),
                "matching_recommendations": recommendation_model.count_for_user(user_id, "eligible"),
            },
            "application_statuses": application_model.status_summary(user_id),
            "recommendations": [decorate_recommendation(doc) for doc in recs],
            "recommendation_total": rec_total,
            "recent_scholarships": [decorate_scholarship(doc) for doc in recent_docs],
        },
    )
