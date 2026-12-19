"""Applications collection: internal tracking records, never external submissions."""

from bson import ObjectId
from pymongo.errors import DuplicateKeyError

from extensions import mongo
from utils.helpers import application_reference, utcnow
from utils.validators import ValidationError

APPLICATION_STATUSES = (
    "Interested",
    "Preparing Documents",
    "Ready to Apply",
    "Applied",
    "Under Review",
    "Approved",
    "Rejected",
)


def get_by_id(application_id):
    if not ObjectId.is_valid(str(application_id)):
        return None
    return mongo.db.applications.find_one({"_id": ObjectId(str(application_id))})


def get_for_user_and_scholarship(user_id, scholarship_id):
    return mongo.db.applications.find_one(
        {"user_id": ObjectId(str(user_id)), "scholarship_id": ObjectId(str(scholarship_id))}
    )


def create_application(user_id, scholarship_id, notes="", status="Interested"):
    if status not in APPLICATION_STATUSES:
        raise ValidationError("Invalid application status")
    now = utcnow()
    document = {
        "user_id": ObjectId(str(user_id)),
        "scholarship_id": ObjectId(str(scholarship_id)),
        "application_reference": application_reference(),
        "application_date": now,
        "application_status": status,
        "notes": notes,
        "status_history": [{"status": status, "changed_at": now, "note": ""}],
        "created_at": now,
        "updated_at": now,
    }
    try:
        result = mongo.db.applications.insert_one(document)
    except DuplicateKeyError:
        raise ValueError("You are already tracking this scholarship")
    document["_id"] = result.inserted_id
    return document


def list_for_user(user_id, status="", skip=0, limit=50):
    query = {"user_id": ObjectId(str(user_id))}
    if status in APPLICATION_STATUSES:
        query["application_status"] = status
    return list(
        mongo.db.applications.find(query).sort("application_date", -1).skip(skip).limit(limit)
    )


def count_for_user(user_id, status=""):
    query = {"user_id": ObjectId(str(user_id))}
    if status in APPLICATION_STATUSES:
        query["application_status"] = status
    return mongo.db.applications.count_documents(query)


def status_summary(user_id):
    pipeline = [
        {"$match": {"user_id": ObjectId(str(user_id))}},
        {"$group": {"_id": "$application_status", "count": {"$sum": 1}}},
    ]
    return {row["_id"]: row["count"] for row in mongo.db.applications.aggregate(pipeline)}


def update_application(application_id, user_id, changes, actor_role=None):
    doc = get_by_id(application_id)
    if not doc:
        return None
    if actor_role != "admin" and str(doc["user_id"]) != str(user_id):
        raise PermissionError("You do not own this application record")
    updates = {}
    if "application_status" in changes:
        if changes["application_status"] not in APPLICATION_STATUSES:
            raise ValueError("Invalid application status")
        updates["application_status"] = changes["application_status"]
    if "notes" in changes:
        if not isinstance(changes["notes"], str) or len(changes["notes"]) > 4000:
            raise ValueError("Notes must be text under 4000 characters")
        updates["notes"] = changes["notes"].strip()
    if not updates:
        return doc
    updates["updated_at"] = utcnow()
    if "application_status" in updates and updates["application_status"] != doc.get("application_status"):
        mongo.db.applications.update_one(
            {"_id": doc["_id"]},
            {
                "$push": {
                    "status_history": {
                        "status": updates["application_status"],
                        "changed_at": utcnow(),
                        "note": updates.get("notes", ""),
                    }
                }
            },
        )
    mongo.db.applications.update_one({"_id": doc["_id"]}, {"$set": updates})
    return get_by_id(doc["_id"])


def delete_application(application_id, user_id, actor_role=None):
    doc = get_by_id(application_id)
    if not doc:
        return False
    if actor_role != "admin" and str(doc["user_id"]) != str(user_id):
        raise PermissionError("You do not own this application record")
    return mongo.db.applications.delete_one({"_id": doc["_id"]}).deleted_count > 0


def list_all(search="", status="", skip=0, limit=20):
    query = {}
    if status in APPLICATION_STATUSES:
        query["application_status"] = status
    if search:
        users = list(
            mongo.db.users.find(
                {"$or": [{"email": {"$regex": search, "$options": "i"}}, {"full_name": {"$regex": search, "$options": "i"}}]},
                {"_id": 1},
            )
        )
        user_ids = [user["_id"] for user in users]
        query["user_id"] = {"$in": user_ids}
    return list(mongo.db.applications.find(query).sort("application_date", -1).skip(skip).limit(limit))


def count_all(search="", status=""):
    query = {}
    if status in APPLICATION_STATUSES:
        query["application_status"] = status
    if search:
        users = list(
            mongo.db.users.find(
                {"$or": [{"email": {"$regex": search, "$options": "i"}}, {"full_name": {"$regex": search, "$options": "i"}}]},
                {"_id": 1},
            )
        )
        query["user_id"] = {"$in": [user["_id"] for user in users]}
    return mongo.db.applications.count_documents(query)
