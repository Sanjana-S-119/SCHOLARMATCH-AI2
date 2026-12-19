"""Students collection: demographic and family background information."""

from bson import ObjectId

from extensions import mongo
from utils.helpers import utcnow

STUDENT_FIELDS = (
    "date_of_birth",
    "gender",
    "phone_number",
    "state",
    "district",
    "community_category",
    "annual_family_income",
    "first_graduate_status",
    "disability_status",
)


def get_by_user_id(user_id):
    return mongo.db.students.find_one({"user_id": ObjectId(str(user_id))})


def ensure_student(user_id):
    """Create a single empty profile document for a new student, if absent."""
    oid = ObjectId(str(user_id))
    if mongo.db.students.find_one({"user_id": oid}):
        return get_by_user_id(user_id)
    document = {field: None for field in STUDENT_FIELDS}
    document.update(
        {
            "user_id": oid,
            "gender": "",
            "phone_number": "",
            "state": "",
            "district": "",
            "community_category": "",
            "created_at": utcnow(),
            "updated_at": utcnow(),
        }
    )
    result = mongo.db.students.insert_one(document)
    return mongo.db.students.find_one({"_id": result.inserted_id})


def update_student(user_id, values):
    oid = ObjectId(str(user_id))
    changes = {key: value for key, value in values.items() if key in STUDENT_FIELDS}
    changes["updated_at"] = utcnow()
    mongo.db.students.update_one({"user_id": oid}, {"$set": changes}, upsert=True)
    return get_by_user_id(oid)


def profile_completion(student, education):
    """Return completion percentage and the list of still-missing fields."""
    checks = []
    for doc, fields in (
        (student, ("date_of_birth", "gender", "phone_number", "state", "district", "community_category", "annual_family_income", "first_graduate_status")),
        (education, ("education_level", "course_name", "institution_name", "current_year", "percentage", "academic_year")),
    ):
        for field in fields:
            value = (doc or {}).get(field)
            checks.append((field, value is not None and value != ""))
    completed = sum(1 for _, done in checks if done)
    return {
        "percentage": round(completed / len(checks) * 100),
        "completed_fields": completed,
        "total_fields": len(checks),
        "missing_fields": [field for field, done in checks if not done],
    }
