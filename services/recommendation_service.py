"""Generate and persist recommendations from real MongoDB profile data."""

import json
import logging
import urllib.request

from bson import ObjectId
from flask import current_app

from models import education_model, recommendation_model, student_model
from services.eligibility_service import evaluate
from utils.helpers import utcnow

logger = logging.getLogger("scholarmatch")


def _ai_explanations(items):
    """Optionally ask an external AI provider to rewrite explanations.

    Returns a dict keyed by scholarship id, or an empty dict on any failure.
    The API key is never logged or sent to the browser.
    """
    app = current_app._get_current_object()
    api_key = app.config.get("AI_API_KEY")
    api_url = app.config.get("AI_API_URL")
    if not api_key or not api_url:
        return {}
    prompt = {
        "model": app.config.get("AI_MODEL") or "default",
        "messages": [
            {
                "role": "system",
                "content": "Return JSON only: an array of objects with scholarship_id, matching_reasons and missing_requirements. Never claim guaranteed eligibility.",
            },
            {"role": "user", "content": json.dumps(items, default=str)[:12000]},
        ],
        "temperature": 0.2,
    }
    try:
        request = urllib.request.Request(
            api_url,
            data=json.dumps(prompt).encode("utf-8"),
            headers={"Content-Type": "application/json", "Authorization": f"Bearer {api_key}"},
            method="POST",
        )
        with urllib.request.urlopen(request, timeout=10) as response:
            payload = json.loads(response.read().decode("utf-8"))
        content = payload["choices"][0]["message"]["content"]
        parsed = json.loads(content)
        return {
            str(row["scholarship_id"]): row
            for row in parsed
            if isinstance(row, dict) and row.get("scholarship_id")
        }
    except Exception:
        logger.exception("External AI explanation request failed; using rule-based explanations only")
        return {}


def generate_for_user(user_id):
    """Evaluate all active, verified, non-expired scholarships for one student."""
    from extensions import mongo

    student = student_model.get_by_user_id(user_id)
    education = education_model.get_by_user_id(user_id)
    now = utcnow()
    scholarships = list(
        mongo.db.scholarships.find(
            {
                "is_active": True,
                "verification_status": "verified",
                "$or": [{"application_deadline": {"$gte": now}}, {"application_deadline": None}],
            }
        )
    )

    results = []
    for scholarship in scholarships:
        result = evaluate(student, education, scholarship)
        results.append(
            {
                "scholarship_id": str(scholarship["_id"]),
                "scholarship_name": scholarship.get("scholarship_name", ""),
                **{key: result[key] for key in ("matching_score", "eligibility_status", "matching_reasons", "missing_requirements")},
            }
        )

    ai_results = _ai_explanations(results)
    ids = []
    summary = {"generated": 0, "eligible": 0, "partial": 0, "ineligible": 0, "ai_enhanced": 0}
    for scholarship, result in zip(scholarships, results):
        sid = str(scholarship["_id"])
        ids.append(scholarship["_id"])
        method = "rule_based"
        enhancement = ai_results.get(sid)
        if enhancement:
            reasons = enhancement.get("matching_reasons")
            missing = enhancement.get("missing_requirements")
            if isinstance(reasons, list) and reasons and isinstance(missing, list) and missing:
                result["matching_reasons"] = [str(item)[:500] for item in reasons][:8]
                result["missing_requirements"] = [str(item)[:500] for item in missing][:8]
                method = "rule_based+ai"
                summary["ai_enhanced"] += 1
        recommendation_model.save(user_id, scholarship["_id"], result, method=method)
        summary[result["eligibility_status"]] += 1
        summary["generated"] += 1

    recommendation_model.remove_stale(user_id, ids)
    summary["method"] = "rule_based+ai" if summary["ai_enhanced"] else "rule_based"
    summary["ai_configured"] = bool(current_app.config.get("AI_API_KEY") and current_app.config.get("AI_API_URL"))
    return summary


def decorate_recommendation(doc):
    from extensions import mongo

    result = dict(doc)
    scholarship = mongo.db.scholarships.find_one({"_id": doc.get("scholarship_id")})
    if scholarship:
        result["scholarship"] = {
            "id": str(scholarship["_id"]),
            "scholarship_name": scholarship.get("scholarship_name", ""),
            "provider_name": scholarship.get("provider_name", ""),
            "award_amount": scholarship.get("award_amount", ""),
            "application_deadline": scholarship.get("application_deadline"),
            "official_source_url": scholarship.get("official_source_url", ""),
            "is_active": scholarship.get("is_active", False),
        }
    return result
