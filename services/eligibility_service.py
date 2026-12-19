"""Transparent, rule-based scholarship eligibility engine.

No result is a guarantee: scores are capped at 95 and every result includes
requirements that must still be verified on the official source.
"""

WEIGHTS = {
    "education": 20,
    "percentage": 15,
    "income": 15,
    "category": 12,
    "state": 10,
    "course": 10,
    "gender": 5,
}
ADVISORY = "Confirm current eligibility rules, dates and documents on the official source before applying."


def _has(value):
    return value is not None and value != "" and value != []


def evaluate(student, education, scholarship):
    """Compare one student with one scholarship and return an explainable result."""
    student = student or {}
    education = education or {}
    reasons = []
    blocking_missing = []
    document_notes = []
    hard_failures = []

    earned = 0
    available = 0
    applied = 0

    def criterion(name, restriction, value, match_text, fail_text, missing_text, comparator=None):
        nonlocal earned, available, applied
        if not _has(restriction):
            return
        available += WEIGHTS[name]
        applied += 1
        if not _has(value):
            blocking_missing.append(missing_text)
            return
        matched = comparator(value, restriction) if comparator else (str(value).strip().lower() in [str(item).strip().lower() for item in restriction])
        if matched:
            earned += WEIGHTS[name]
            reasons.append(match_text)
        else:
            hard_failures.append(fail_text)

    level = education.get("education_level")
    criterion(
        "education",
        scholarship.get("education_levels"),
        level,
        f"Education level ({level}) is listed as eligible.",
        f"Education level ({level or 'not provided'}) is not listed as eligible.",
        "Education level is missing from your profile.",
    )

    minimum = scholarship.get("minimum_percentage")
    percentage = education.get("percentage")
    if _has(minimum) and float(minimum) > 0:
        available += WEIGHTS["percentage"]
        applied += 1
        if not _has(percentage):
            blocking_missing.append("Academic percentage is missing from your profile.")
        elif float(percentage) >= float(minimum):
            earned += WEIGHTS["percentage"]
            reasons.append(f"Academic percentage ({percentage}%) meets the minimum ({minimum}%).")
        else:
            hard_failures.append(f"Academic percentage ({percentage}%) is below the minimum ({minimum}%).")

    max_income = scholarship.get("maximum_family_income")
    income = student.get("annual_family_income")
    if _has(max_income) and float(max_income) > 0:
        available += WEIGHTS["income"]
        applied += 1
        if not _has(income):
            blocking_missing.append("Annual family income is missing from your profile.")
        elif float(income) <= float(max_income):
            earned += WEIGHTS["income"]
            reasons.append(f"Family income is within the scholarship limit (max {max_income}).")
        else:
            hard_failures.append(f"Family income exceeds the scholarship limit (max {max_income}).")

    criterion(
        "category",
        scholarship.get("eligible_categories"),
        student.get("community_category"),
        f"Community category ({student.get('community_category')}) is eligible.",
        f"Community category ({student.get('community_category') or 'not provided'}) is not listed as eligible.",
        "Community category is missing from your profile.",
        comparator=lambda value, allowed: any(
            str(value).strip().lower() == str(item).strip().lower() or str(item).strip().lower() == "general"
            for item in allowed
        ),
    )

    criterion(
        "state",
        scholarship.get("eligible_states"),
        student.get("state"),
        f"State ({student.get('state')}) is eligible.",
        f"State ({student.get('state') or 'not provided'}) is not listed as eligible.",
        "State is missing from your profile.",
        comparator=lambda value, allowed: any(
            str(value).strip().lower() == str(item).strip().lower()
            or str(item).strip().lower() in {"all india", "all states"}
            for item in allowed
        ),
    )

    criterion(
        "course",
        scholarship.get("eligible_courses"),
        education.get("course_name"),
        f"Course ({education.get('course_name')}) matches an eligible course.",
        f"Course ({education.get('course_name') or 'not provided'}) does not match an eligible course.",
        "Course name is missing from your profile.",
        comparator=lambda value, allowed: any(
            str(item).strip().lower() in str(value).strip().lower() for item in allowed
        ),
    )

    genders = scholarship.get("eligible_genders") or []
    genders = [gender for gender in genders if str(gender).strip().lower() != "any"]
    criterion(
        "gender",
        genders,
        student.get("gender"),
        f"Gender ({student.get('gender')}) is eligible where the scholarship requires it.",
        "Gender does not meet this scholarship's verified criterion.",
        "Gender is missing, which this scholarship explicitly requires.",
    )

    # Configured conditions add transparency and can disqualify, but do not
    # inflate the numeric score because their semantics are administrator-defined.
    for condition in scholarship.get("eligibility_conditions") or []:
        description = condition.get("description", "Additional condition")
        field = condition.get("field")
        operator = condition.get("operator")
        expected = condition.get("value")
        if not field or not operator:
            blocking_missing.append(f"Manually verify: {description}")
            continue
        actual = student.get(field, education.get(field))
        if not _has(actual):
            blocking_missing.append(f"Information needed for '{description}'")
            continue
        if not _evaluate_condition(actual, operator, expected):
            hard_failures.append(f"Does not satisfy: {description}")
        else:
            reasons.append(f"Meets condition: {description}")

    for document in scholarship.get("required_documents") or []:
        document_notes.append(f"Prepare document: {document}")

    score = round(earned / available * 100) if available else 55
    score = max(0, min(95, score))

    if hard_failures:
        status = "ineligible"
    elif blocking_missing:
        status = "partial"
    else:
        status = "eligible"

    return {
        "matching_score": score,
        "eligibility_status": status,
        "matching_reasons": reasons or ["No structured criterion could be evaluated from the available profile."],
        "missing_requirements": list(dict.fromkeys(blocking_missing + document_notes + [ADVISORY])),
        "ineligibility_reasons": hard_failures,
        "criteria_evaluated": applied,
    }


def _evaluate_condition(actual, operator, expected):
    operator = str(operator).strip().lower()
    try:
        if operator in {"eq", "==", "is"}:
            return str(actual).strip().lower() == str(expected).strip().lower()
        if operator in {"ne", "!="}:
            return str(actual).strip().lower() != str(expected).strip().lower()
        if operator in {"in"}:
            allowed = expected if isinstance(expected, list) else [expected]
            return str(actual).strip().lower() in [str(item).strip().lower() for item in allowed]
        if operator in {"gte", ">="}:
            return float(actual) >= float(expected)
        if operator in {"gt", ">"}:
            return float(actual) > float(expected)
        if operator in {"lte", "<="}:
            return float(actual) <= float(expected)
        if operator in {"lt", "<"}:
            return float(actual) < float(expected)
    except (TypeError, ValueError):
        return False
    return False
