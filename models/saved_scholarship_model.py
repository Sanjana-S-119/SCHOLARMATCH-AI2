"""Saved scholarships (bookmarks) collection with a compound unique index."""

from bson import ObjectId
from pymongo.errors import DuplicateKeyError

from extensions import mongo
from utils.helpers import utcnow


def add(user_id, scholarship_id):
    document = {
        "user_id": ObjectId(str(user_id)),
        "scholarship_id": ObjectId(str(scholarship_id)),
        "saved_at": utcnow(),
    }
    try:
        result = mongo.db.saved_scholarships.insert_one(document)
    except DuplicateKeyError:
        return None
    document["_id"] = result.inserted_id
    return document


def list_for_user(user_id, skip=0, limit=50):
    return list(
        mongo.db.saved_scholarships.find({"user_id": ObjectId(str(user_id))})
        .sort("saved_at", -1)
        .skip(skip)
        .limit(limit)
    )


def count_for_user(user_id):
    return mongo.db.saved_scholarships.count_documents({"user_id": ObjectId(str(user_id))})


def is_saved(user_id, scholarship_id):
    return (
        mongo.db.saved_scholarships.count_documents(
            {"user_id": ObjectId(str(user_id)), "scholarship_id": ObjectId(str(scholarship_id))}
        )
        > 0
    )


def remove_by_id(saved_id, user_id):
    result = mongo.db.saved_scholarships.delete_one(
        {"_id": ObjectId(str(saved_id)), "user_id": ObjectId(str(user_id))}
    )
    return result.deleted_count > 0


def remove_by_scholarship(user_id, scholarship_id):
    result = mongo.db.saved_scholarships.delete_one(
        {"user_id": ObjectId(str(user_id)), "scholarship_id": ObjectId(str(scholarship_id))}
    )
    return result.deleted_count > 0
