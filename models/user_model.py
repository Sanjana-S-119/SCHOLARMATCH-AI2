"""User collection: registration, credentials and account management."""

import hashlib
from datetime import timedelta

from bson import ObjectId
from flask_login import UserMixin
from pymongo.errors import DuplicateKeyError
from werkzeug.exceptions import BadRequest

from extensions import bcrypt, mongo
from utils.helpers import log_event, utcnow


class LoginUser(UserMixin):
    """Lightweight object used by Flask-Login, backed by a MongoDB document."""

    def __init__(self, document):
        self.id = str(document["_id"])
        self.full_name = document.get("full_name", "")
        self.email = document.get("email", "")
        self.role = document.get("role", "student")
        self._account_is_active = bool(document.get("is_active", True))
        self.email_verified = bool(document.get("email_verified", False))

    @property
    def is_active(self):
        return self._account_is_active


def _db():
    return mongo.db


def normalize_email(email):
    return (email or "").strip().lower()


def find_by_email(email):
    return _db().users.find_one({"email": normalize_email(email)})


def find_by_id(user_id):
    if not user_id or not ObjectId.is_valid(str(user_id)):
        return None
    return _db().users.find_one({"_id": ObjectId(str(user_id))})


def email_exists(email):
    return find_by_email(email) is not None


def create_user(full_name, email, password, role="student", email_verified=False):
    """Create a user with a bcrypt hash. Raises ValueError on duplicate email."""
    if role not in ("student", "admin"):
        raise ValueError("Invalid role")
    document = {
        "full_name": full_name.strip(),
        "email": normalize_email(email),
        "password_hash": bcrypt.generate_password_hash(password).decode("utf-8"),
        "role": role,
        "is_active": True,
        "email_verified": bool(email_verified),
        "created_at": utcnow(),
        "updated_at": utcnow(),
    }
    try:
        result = _db().users.insert_one(document)
    except DuplicateKeyError:
        raise ValueError("An account with this email already exists")
    document["_id"] = result.inserted_id
    log_event("user_registered", f"Account created for {document['email']}", actor_id=str(result.inserted_id))
    return document


def check_password(user, password):
    if not user or not password:
        return False
    stored = user.get("password_hash")
    if not stored:
        return False
    try:
        return bcrypt.check_password_hash(stored, password)
    except (ValueError, TypeError):
        return False


def update_password(user_id, new_password):
    result = _db().users.update_one(
        {"_id": ObjectId(str(user_id))},
        {"$set": {"password_hash": bcrypt.generate_password_hash(new_password).decode("utf-8"), "updated_at": utcnow()}},
    )
    log_event("password_changed", "Account password changed", actor_id=str(user_id))
    return result.modified_count > 0


def update_user(user_id, changes):
    allowed = {"full_name", "is_active", "email_verified"}
    updates = {key: value for key, value in changes.items() if key in allowed}
    if not updates:
        return find_by_id(user_id)
    updates["updated_at"] = utcnow()
    result = _db().users.update_one({"_id": ObjectId(str(user_id))}, {"$set": updates})
    if result.modified_count:
        log_event("user_updated", f"Account fields changed: {', '.join(sorted(updates))}", actor_id=str(user_id))
    return find_by_id(user_id)


def list_users(search="", role="", skip=0, limit=20):
    query = {}
    if role in ("student", "admin"):
        query["role"] = role
    if search:
        query["$or"] = [
            {"full_name": {"$regex": search, "$options": "i"}},
            {"email": {"$regex": search, "$options": "i"}},
        ]
    cursor = _db().users.find(query, {"password_hash": 0}).sort("created_at", -1).skip(skip).limit(limit)
    return list(cursor)


def count_users(search="", role=""):
    query = {}
    if role in ("student", "admin"):
        query["role"] = role
    if search:
        query["$or"] = [
            {"full_name": {"$regex": search, "$options": "i"}},
            {"email": {"$regex": search, "$options": "i"}},
        ]
    return _db().users.count_documents(query)


def delete_user(user_id):
    """Remove an account and all of its dependent records (admin action)."""
    oid = ObjectId(str(user_id))
    user = find_by_id(oid)
    if not user:
        return False
    if user.get("role") == "admin":
        raise BadRequest("Administrator accounts cannot be deleted through this API")
    for collection in (
        "students",
        "education",
        "applications",
        "saved_scholarships",
        "recommendations",
    ):
        _db()[collection].delete_many({"user_id": oid})
    _db().users.delete_one({"_id": oid})
    log_event("user_deleted", f"Account {user['email']} and dependent records deleted", actor_id=str(user_id))
    return True


def set_verification_token(user_id, token, expires_in_hours=24):
    token_hash = hashlib.sha256(token.encode("utf-8")).hexdigest()
    _db().users.update_one(
        {"_id": ObjectId(str(user_id))},
        {
            "$set": {
                "verification_token_hash": token_hash,
                "verification_expires_at": utcnow() + timedelta(hours=expires_in_hours),
                "updated_at": utcnow(),
            }
        },
    )


def verify_email_token(token):
    token_hash = hashlib.sha256(token.encode("utf-8")).hexdigest()
    user = _db().users.find_one(
        {"verification_token_hash": token_hash, "verification_expires_at": {"$gt": utcnow()}}
    )
    if not user:
        return None
    _db().users.update_one(
        {"_id": user["_id"]},
        {
            "$set": {"email_verified": True, "updated_at": utcnow()},
            "$unset": {"verification_token_hash": "", "verification_expires_at": ""},
        },
    )
    log_event("email_verified", f"Email verified for {user['email']}", actor_id=str(user["_id"]))
    return user
