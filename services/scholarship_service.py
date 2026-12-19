"""Scholarship query and dashboard aggregation helpers."""

from extensions import mongo
from models import application_model, recommendation_model, saved_scholarship_model, scholarship_model
from utils.helpers import pagination_values


def listing(args, include_inactive=False):
    page, limit = pagination_values(args)
    filters = {
        "q": args.get("q", ""),
        "level": args.get("level", ""),
        "category": args.get("category", ""),
        "state": args.get("state", ""),
        "income": args.get("income", ""),
        "percentage": args.get("percentage", ""),
        "status": args.get("status", ""),
        "verified_only": args.get("verified") in ("1", "true", "yes"),
    }
    docs, total = scholarship_model.list_scholarships(
        filters, page, limit, args.get("sort", "newest"), include_inactive
    )
    return {
        "items": docs,
        "page": page,
        "limit": limit,
        "pages": max(1, (total + limit - 1) // limit),
        "total": total,
    }


def detail(scholarship_id, user_id=None):
    doc = scholarship_model.decorate(scholarship_model.get_by_id(scholarship_id))
    if not doc:
        return None
    if user_id:
        doc["is_saved"] = saved_scholarship_model.is_saved(user_id, scholarship_id)
        doc["application"] = application_model.get_for_user_and_scholarship(user_id, scholarship_id)
        doc["recommendation"] = recommendation_model.get_for_user_and_scholarship(user_id, scholarship_id)
    return doc


def count_open_and_verified():
    from utils.helpers import utcnow

    return mongo.db.scholarships.count_documents(
        {
            "is_active": True,
            "verification_status": "verified",
            "$or": [{"application_deadline": {"$gte": utcnow()}}, {"application_deadline": None}],
        }
    )


def admin_stats():
    return {
        "total_scholarships": mongo.db.scholarships.count_documents({}),
        "active_scholarships": mongo.db.scholarships.count_documents({"is_active": True}),
        "verified_scholarships": mongo.db.scholarships.count_documents({"verification_status": "verified"}),
        "open_scholarships": count_open_and_verified(),
        "total_users": mongo.db.users.count_documents({}),
        "student_accounts": mongo.db.users.count_documents({"role": "student"}),
        "total_applications": mongo.db.applications.count_documents({}),
        "total_recommendations": mongo.db.recommendations.count_documents({}),
        "recent_scholarships": [
            scholarship_model.decorate(doc)
            for doc in mongo.db.scholarships.find().sort("created_at", -1).limit(5)
        ],
        "recent_users": list(mongo.db.users.find({}, {"password_hash": 0}).sort("created_at", -1).limit(5)),
    }
