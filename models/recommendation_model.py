"""Recommendations collection: persisted, transparent eligibility results."""

from bson import ObjectId

from extensions import mongo
from utils.helpers import utcnow


def save(user_id, scholarship_id, result, method="rule_based"):
    document = {
        "user_id": ObjectId(str(user_id)),
        "scholarship_id": ObjectId(str(scholarship_id)),
        "matching_score": result["matching_score"],
        "eligibility_status": result["eligibility_status"],
        "matching_reasons": result["matching_reasons"],
        "missing_requirements": result["missing_requirements"],
        "recommendation_method": method,
        "generated_at": utcnow(),
    }
    mongo.db.recommendations.update_one(
        {"user_id": document["user_id"], "scholarship_id": document["scholarship_id"]},
        {"$set": document, "$setOnInsert": {"created_at": utcnow()}},
        upsert=True,
    )
    return mongo.db.recommendations.find_one(
        {"user_id": document["user_id"], "scholarship_id": document["scholarship_id"]}
    )


def list_for_user(user_id, status="", skip=0, limit=50):
    query = {"user_id": ObjectId(str(user_id))}
    if status:
        query["eligibility_status"] = status
    return list(
        mongo.db.recommendations.find(query)
        .sort("matching_score", -1)
        .skip(skip)
        .limit(limit)
    )


def count_for_user(user_id, status=""):
    query = {"user_id": ObjectId(str(user_id))}
    if status:
        query["eligibility_status"] = status
    return mongo.db.recommendations.count_documents(query)


def get_for_user_and_scholarship(user_id, scholarship_id):
    return mongo.db.recommendations.find_one(
        {"user_id": ObjectId(str(user_id)), "scholarship_id": ObjectId(str(scholarship_id))}
    )


def delete_for_user(user_id):
    mongo.db.recommendations.delete_many({"user_id": ObjectId(str(user_id))})


def remove_stale(user_id, scholarship_ids):
    query = {"user_id": ObjectId(str(user_id))}
    if scholarship_ids:
        query["scholarship_id"] = {"$nin": scholarship_ids}
    mongo.db.recommendations.delete_many(query)
