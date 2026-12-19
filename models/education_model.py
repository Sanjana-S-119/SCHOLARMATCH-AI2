"""Education collection: academic qualifications of each student."""

from bson import ObjectId

from extensions import mongo
from utils.helpers import utcnow

EDUCATION_FIELDS = (
    "education_level",
    "course_name",
    "institution_name",
    "university",
    "current_year",
    "previous_qualification",
    "percentage",
    "cgpa",
    "academic_year",
)

LEVELS = ("Class 10", "Class 12", "Diploma", "Undergraduate", "Postgraduate", "Doctorate", "Other")


def get_by_user_id(user_id):
    return mongo.db.education.find_one({"user_id": ObjectId(str(user_id))})


def ensure_education(user_id):
    oid = ObjectId(str(user_id))
    if mongo.db.education.find_one({"user_id": oid}):
        return get_by_user_id(oid)
    document = {field: None for field in EDUCATION_FIELDS}
    document.update(
        {
            "user_id": oid,
            "education_level": "",
            "course_name": "",
            "institution_name": "",
            "university": "",
            "previous_qualification": "",
            "academic_year": "",
            "created_at": utcnow(),
            "updated_at": utcnow(),
        }
    )
    result = mongo.db.education.insert_one(document)
    return mongo.db.education.find_one({"_id": result.inserted_id})


def update_education(user_id, values):
    oid = ObjectId(str(user_id))
    changes = {key: value for key, value in values.items() if key in EDUCATION_FIELDS}
    changes["updated_at"] = utcnow()
    mongo.db.education.update_one({"user_id": oid}, {"$set": changes}, upsert=True)
    return get_by_user_id(oid)
