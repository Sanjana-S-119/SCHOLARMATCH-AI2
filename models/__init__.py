"""MongoDB collection access layer and index initialization.

The application uses exactly seven domain collections plus one supporting
``audit_log`` collection required for security and administrative audit trails.
"""

from . import (  # noqa: F401
    application_model,
    education_model,
    recommendation_model,
    saved_scholarship_model,
    scholarship_model,
    student_model,
    user_model,
)

DOMAIN_COLLECTIONS = (
    "users",
    "students",
    "education",
    "scholarships",
    "applications",
    "saved_scholarships",
    "recommendations",
)

SUPPORTING_COLLECTIONS = ("audit_log",)


def initialize_indexes(db):
    """Create all required indexes. Raises on failure so errors are never hidden."""
    db.users.create_index("email", unique=True, name="unique_user_email")
    db.users.create_index("created_at", name="users_created_at")

    db.students.create_index("user_id", unique=True, name="unique_student_user")
    db.students.create_index([("state", 1), ("community_category", 1)], name="student_demographics")

    db.education.create_index("user_id", unique=True, name="unique_education_user")
    db.education.create_index("education_level", name="education_level_lookup")

    # One compound text index is allowed per collection.
    db.scholarships.create_index(
        [("scholarship_name", "text"), ("provider_name", "text"), ("description", "text")],
        name="scholarship_search_text",
        weights={"scholarship_name": 8, "provider_name": 5, "description": 1},
    )
    db.scholarships.create_index(
        [("is_active", 1), ("verification_status", 1), ("application_deadline", 1)],
        name="scholarship_active_verified_deadline",
    )
    db.scholarships.create_index("scholarship_category", name="scholarship_category_lookup")
    db.scholarships.create_index("education_levels", name="scholarship_education_levels")
    db.scholarships.create_index("eligible_states", name="scholarship_states")
    db.scholarships.create_index("eligible_categories", name="scholarship_categories")
    db.scholarships.create_index("created_at", name="scholarship_created_at")

    db.applications.create_index(
        [("user_id", 1), ("scholarship_id", 1)], unique=True, name="unique_user_scholarship_application"
    )
    db.applications.create_index("user_id", name="application_user_lookup")
    db.applications.create_index("scholarship_id", name="application_scholarship_lookup")
    db.applications.create_index([("user_id", 1), ("application_date", -1)], name="application_history")

    db.saved_scholarships.create_index(
        [("user_id", 1), ("scholarship_id", 1)], unique=True, name="unique_saved_scholarship"
    )
    db.saved_scholarships.create_index("user_id", name="saved_user_lookup")

    db.recommendations.create_index(
        [("user_id", 1), ("scholarship_id", 1)], unique=True, name="unique_recommendation"
    )
    db.recommendations.create_index(
        [("user_id", 1), ("matching_score", -1)], name="recommendation_ranking"
    )
    db.recommendations.create_index("generated_at", name="recommendation_generated_at")

    db.audit_log.create_index([("created_at", 1)], name="audit_created_at", expireAfterSeconds=90 * 24 * 3600)
    db.audit_log.create_index([("event_type", 1), ("created_at", -1)], name="audit_event_lookup")

    return sorted(set(DOMAIN_COLLECTIONS + SUPPORTING_COLLECTIONS))
