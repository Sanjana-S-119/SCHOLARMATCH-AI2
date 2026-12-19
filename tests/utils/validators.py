"""Input validation helpers. All user supplied values are validated here."""

import re
from datetime import datetime
from urllib.parse import urlparse

EMAIL_RE = re.compile(r"^[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}$")
PHONE_RE = re.compile(r"^[0-9]{10,15}$")


class ValidationError(ValueError):
    """Raised when user input fails validation."""


def validate_email(value, field="email"):
    if not isinstance(value, str):
        raise ValidationError(f"{field} must be a string")
    email = value.strip().lower()
    if not EMAIL_RE.match(email) or len(email) > 254:
        raise ValidationError("Enter a valid email address")
    return email


def validate_password(value, field="password"):
    if not isinstance(value, str) or len(value) < 8:
        raise ValidationError("Password must be at least 8 characters long")
    if not re.search(r"[a-z]", value):
        raise ValidationError("Password must include a lowercase letter")
    if not re.search(r"[A-Z]", value):
        raise ValidationError("Password must include an uppercase letter")
    if not re.search(r"[0-9]", value):
        raise ValidationError("Password must include a number")
    if not re.search(r"[^A-Za-z0-9]", value):
        raise ValidationError("Password must include a special character")
    if len(value) > 128:
        raise ValidationError("Password is too long")
    return value


def required_string(value, field, max_length=200):
    if not isinstance(value, str) or not value.strip():
        raise ValidationError(f"{field} is required")
    value = value.strip()
    if len(value) > max_length:
        raise ValidationError(f"{field} must be at most {max_length} characters")
    return value


def optional_string(value, field, max_length=2000):
    if value is None or value == "":
        return ""
    if not isinstance(value, str):
        raise ValidationError(f"{field} must be a string")
    value = value.strip()
    if len(value) > max_length:
        raise ValidationError(f"{field} must be at most {max_length} characters")
    return value


def validate_person_name(value, field="full_name"):
    name = required_string(value, field, 120)
    if len(name) < 2 or not re.search(r"[A-Za-z]", name):
        raise ValidationError(f"{field} must be a valid name")
    return name


def validate_phone(value, field="phone_number"):
    value = optional_string(value, field, 20)
    if not value:
        return ""
    cleaned = re.sub(r"[\s-]", "", value)
    if not PHONE_RE.match(cleaned) and not re.match(r"^\+?[0-9]{10,15}$", cleaned):
        raise ValidationError("Enter a valid phone number")
    return cleaned


def validate_url(value, field="url", required=False):
    value = optional_string(value, field, 1000)
    if not value:
        if required:
            raise ValidationError(f"{field} is required")
        return ""
    parsed = urlparse(value)
    if parsed.scheme not in ("http", "https") or not parsed.netloc:
        raise ValidationError(f"{field} must be a valid http(s) URL")
    return value


def validate_object_id(value, field="id"):
    from bson import ObjectId

    if not isinstance(value, str) or not ObjectId.is_valid(value):
        raise ValidationError(f"Invalid {field}")
    return ObjectId(value)


def parse_number(value, field, minimum=0, maximum=None, allow_none=True, integer=False):
    if value is None or value == "":
        if allow_none:
            return None
        raise ValidationError(f"{field} is required")
    try:
        number = float(value)
    except (TypeError, ValueError):
        raise ValidationError(f"{field} must be a number")
    if number < minimum:
        raise ValidationError(f"{field} must be at least {minimum}")
    if maximum is not None and number > maximum:
        raise ValidationError(f"{field} must be at most {maximum}")
    return int(number) if integer else round(number, 2)


def parse_date(value, field, allow_none=True):
    if value is None or value == "":
        if allow_none:
            return None
        raise ValidationError(f"{field} is required")
    if isinstance(value, datetime):
        return value
    if not isinstance(value, str):
        raise ValidationError(f"{field} must be a date in YYYY-MM-DD format")
    try:
        return datetime.strptime(value[:10], "%Y-%m-%d")
    except ValueError:
        raise ValidationError(f"{field} must be a date in YYYY-MM-DD format")


def parse_list(value, field, allowed=None, max_items=50):
    if value is None or value == "":
        return []
    if isinstance(value, str):
        items = [item.strip() for item in value.split(",") if item.strip()]
    elif isinstance(value, (list, tuple)):
        items = [str(item).strip() for item in value if str(item).strip()]
    else:
        raise ValidationError(f"{field} must be a list")
    if len(items) > max_items:
        raise ValidationError(f"{field} has too many values")
    if allowed:
        unknown = [item for item in items if item not in allowed]
        if unknown:
            raise ValidationError(f"Unsupported value in {field}: {unknown[0]}")
    return list(dict.fromkeys(items))


def parse_bool(value, field, default=False):
    if value is None or value == "":
        return default
    if isinstance(value, bool):
        return value
    if isinstance(value, (int, float)):
        return bool(value)
    if isinstance(value, str):
        lowered = value.strip().lower()
        if lowered in {"true", "1", "yes", "on"}:
            return True
        if lowered in {"false", "0", "no", "off"}:
            return False
    raise ValidationError(f"{field} must be true or false")
