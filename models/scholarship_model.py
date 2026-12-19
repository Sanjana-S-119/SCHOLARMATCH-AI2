"""Scholarships collection: verified opportunities with real eligibility filters."""

import re
from datetime import datetime

from bson import ObjectId
from pymongo.errors import DuplicateKeyError

from extensions import mongo
from utils.helpers import utcnow
from utils.validators import (
    ValidationError,
    optional_string,
    parse_bool,
    parse_date,
    parse_list,
    parse_number,
    required_string,
    validate_url,
)

SCHOLARSHIP_FIELDS = (
    "scholarship_name",
    "provider_name",
    "description",
    "scholarship_category",
    "education_levels",
    "eligible_courses",
    "eligible_states",
    "eligible_categories",
    "eligible_genders",
    "minimum_percentage",
    "maximum_family_income",
    "award_amount",
    "application_start_date",
    "application_deadline",
    "required_documents",
    "official_application_url",
    "official_source_url",
    "eligibility_conditions",
    "verification_status",
    "is_active",
    "verified_at",
    "verified_by",
)

LEVELS = ("Class 10", "Class 12", "Diploma", "Undergraduate", "Postgraduate", "Doctorate", "Other")
CATEGORIES = ("General", "OBC", "SC", "ST", "EWS", "Minority", "Other")
GENDERS = ("Any", "Male", "Female", "Transgender")
VERIFICATION_STATUSES = ("verified", "pending", "unverified")


def validate_scholarship(values, existing=None):
    """Validate and normalize scholarship fields. Never invents missing data."""
    merged = dict(existing or {})
    merged.update(values)

    validated = {}
    validated["scholarship_name"] = required_string(merged.get("scholarship_name"), "scholarship_name", 200)
    validated["provider_name"] = required_string(merged.get("provider_name"), "provider_name", 200)
    validated["description"] = required_string(merged.get("description"), "description", 5000)
    validated["scholarship_category"] = required_string(merged.get("scholarship_category"), "scholarship_category", 100)
    validated["education_levels"] = parse_list(merged.get("education_levels"), "education_levels", allowed=LEVELS)
    validated["eligible_courses"] = parse_list(merged.get("eligible_courses"), "eligible_courses")
    validated["eligible_states"] = parse_list(merged.get("eligible_states"), "eligible_states")
    validated["eligible_categories"] = parse_list(merged.get("eligible_categories"), "eligible_categories", allowed=CATEGORIES)
    validated["eligible_genders"] = parse_list(merged.get("eligible_genders"), "eligible_genders", allowed=GENDERS)
    validated["minimum_percentage"] = parse_number(merged.get("minimum_percentage"), "minimum_percentage", 0, 100)
    validated["maximum_family_income"] = parse_number(
        merged.get("maximum_family_income"), "maximum_family_income", 0, 100_000_000
    )
    validated["award_amount"] = optional_string(merged.get("award_amount"), "award_amount", 120)
    validated["application_start_date"] = parse_date(merged.get("application_start_date"), "application_start_date")
    validated["application_deadline"] = parse_date(merged.get("application_deadline"), "application_deadline")
    if validated["application_start_date"] and validated["application_deadline"]:
        if validated["application_deadline"] < validated["application_start_date"]:
            raise ValidationError("Application deadline cannot be before the start date")
    validated["required_documents"] = parse_list(merged.get("required_documents"), "required_documents")
    validated["official_application_url"] = validate_url(merged.get("official_application_url"), "official_application_url")
    validated["official_source_url"] = validate_url(merged.get("official_source_url"), "official_source_url")
    validated["is_active"] = parse_bool(merged.get("is_active"), "is_active", False)
    if validated["is_active"] and not validated["official_source_url"]:
        raise ValidationError("An official source URL is required before publishing a scholarship")
    verified = optional_string(merged.get("verification_status"), "verification_status", 30) or "pending"
    if verified not in VERIFICATION_STATUSES:
        raise ValidationError("Invalid verification status")
    validated["verification_status"] = verified
    conditions = merged.get("eligibility_conditions") or []
    if not isinstance(conditions, list) or len(conditions) > 20:
        raise ValidationError("eligibility_conditions must be a list with at most 20 entries")
    clean_conditions = []
    for condition in conditions:
        if isinstance(condition, str):
            condition = {"description": condition}
        if not isinstance(condition, dict):
            raise ValidationError("Each eligibility condition must be an object or string")
        description = optional_string(condition.get("description"), "condition description", 500)
        if not description:
            raise ValidationError("Each eligibility condition needs a description")
        clean_conditions.append(
            {
                "description": description,
                "field": optional_string(condition.get("field"), "condition field", 60),
                "operator": optional_string(condition.get("operator"), "condition operator", 20),
                "value": condition.get("value"),
            }
        )
    validated["eligibility_conditions"] = clean_conditions
    if verified == "verified":
        validated["verified_at"] = merged.get("verified_at") or utcnow()
        validated["verified_by"] = merged.get("verified_by") or ""
    return validated


def create_scholarship(values, actor_id=None):
    document = validate_scholarship(values)
    document["created_at"] = utcnow()
    document["updated_at"] = utcnow()
    if actor_id:
        document["created_by"] = ObjectId(str(actor_id))
    try:
        result = mongo.db.scholarships.insert_one(document)
    except DuplicateKeyError:
        raise ValidationError("Could not create scholarship")
    document["_id"] = result.inserted_id
    return document


def get_by_id(scholarship_id):
    if not ObjectId.is_valid(str(scholarship_id)):
        return None
    return mongo.db.scholarships.find_one({"_id": ObjectId(str(scholarship_id))})


def update_scholarship(scholarship_id, values, actor_id=None):
    existing = get_by_id(scholarship_id)
    if not existing:
        return None
    changes = validate_scholarship(values, existing)
    changes["updated_at"] = utcnow()
    if actor_id:
        changes["updated_by"] = ObjectId(str(actor_id))
    mongo.db.scholarships.update_one({"_id": existing["_id"]}, {"$set": changes})
    return get_by_id(scholarship_id)


def delete_scholarship(scholarship_id):
    oid = ObjectId(str(scholarship_id))
    result = mongo.db.scholarships.delete_one({"_id": oid})
    if result.deleted_count:
        mongo.db.applications.delete_many({"scholarship_id": oid})
        mongo.db.saved_scholarships.delete_many({"scholarship_id": oid})
        mongo.db.recommendations.delete_many({"scholarship_id": oid})
    return result.deleted_count > 0


def build_query(filters):
    """Translate every UI filter into an actual MongoDB query."""
    query = {}
    alternatives = []

    search = re.escape((filters.get("q") or "").strip())
    if search:
        alternatives.append(
            [
                {"scholarship_name": {"$regex": search, "$options": "i"}},
                {"provider_name": {"$regex": search, "$options": "i"}},
                {"description": {"$regex": search, "$options": "i"}},
            ]
        )
    if filters.get("level"):
        query["education_levels"] = filters["level"]
    if filters.get("category"):
        query["scholarship_category"] = {"$regex": f"^{re.escape(filters['category'])}$", "$options": "i"}
    if filters.get("state"):
        alternatives.append(
            [{"eligible_states": {"$in": [filters["state"], "All India", "All States"]}}, {"eligible_states": []}]
        )
    income = filters.get("income")
    if income not in (None, ""):
        alternatives.append(
            [{"maximum_family_income": {"$gte": float(income)}}, {"maximum_family_income": None}]
        )
    percentage = filters.get("percentage")
    if percentage not in (None, ""):
        alternatives.append(
            [{"minimum_percentage": {"$lte": float(percentage)}}, {"minimum_percentage": None}]
        )

    status = filters.get("status")
    now = utcnow()
    if status == "active":
        query["is_active"] = True
    elif status == "inactive":
        query["is_active"] = False
    elif status == "verified":
        query.update({"is_active": True, "verification_status": "verified"})
    elif status == "expired":
        query["application_deadline"] = {"$lt": now}
    elif status == "open":
        query.update({"is_active": True, "verification_status": "verified", "application_deadline": {"$gte": now}})
        alternatives.append(
            [{"application_start_date": {"$lte": now}}, {"application_start_date": None}]
        )

    if alternatives:
        query["$and"] = [{"$or": conditions} for conditions in alternatives]
    return query


def decorate(doc):
    if not doc:
        return None
    result = dict(doc)
    now = utcnow()
    deadline = result.get("application_deadline")
    result["is_open"] = bool(
        result.get("is_active")
        and result.get("verification_status") == "verified"
        and deadline
        and deadline >= now
        and (not result.get("application_start_date") or result["application_start_date"] <= now)
    )
    result["is_expired"] = bool(deadline and deadline < now)
    result["days_remaining"] = (deadline - now).days if deadline else None
    return result


SORTS = {
    "newest": [("created_at", -1)],
    "deadline": [("application_deadline", 1)],
    "name": [("scholarship_name", 1)],
    "provider": [("provider_name", 1)],
    "amount": [("maximum_family_income", -1)],
}


def list_scholarships(filters=None, page=1, limit=12, sort="newest", include_inactive=False):
    filters = filters or {}
    query = build_query(filters)
    if not include_inactive and not filters.get("status"):
        query["is_active"] = True
    if filters.get("verified_only") and not filters.get("status"):
        query["verification_status"] = "verified"
    total = mongo.db.scholarships.count_documents(query)
    cursor = (
        mongo.db.scholarships.find(query)
        .sort(SORTS.get(sort, SORTS["newest"]))
        .skip((page - 1) * limit)
        .limit(limit)
    )
    return [decorate(doc) for doc in cursor], total


def search_scholarships(search="", level="", category="", state="", page=1, limit=12):
    return list_scholarships(
        {"q": search, "level": level, "category": category, "state": state}, page, limit
    )


def set_active(scholarship_id, is_active, actor_id=None):
    changes = {"is_active": bool(is_active), "updated_at": utcnow()}
    if actor_id:
        changes["updated_by"] = ObjectId(str(actor_id))
    result = mongo.db.scholarships.update_one({"_id": ObjectId(str(scholarship_id))}, {"$set": changes})
    return result.modified_count > 0


def mark_verified(scholarship_id, actor_id, notes=""):
    changes = {
        "verification_status": "verified",
        "verified_at": utcnow(),
        "verified_by": ObjectId(str(actor_id)),
        "updated_at": utcnow(),
        "verification_notes": notes,
    }
    result = mongo.db.scholarships.update_one({"_id": ObjectId(str(scholarship_id))}, {"$set": changes})
    return result.modified_count > 0


def count_by_status():
    pipeline = [
        {
            "$group": {
                "_id": {"active": "$is_active", "verification": "$verification_status"},
                "count": {"$sum": 1},
            }
        }
    ]
    return list(mongo.db.scholarships.aggregate(pipeline))
