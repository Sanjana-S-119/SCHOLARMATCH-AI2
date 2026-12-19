"""Recommendation pages and APIs."""

import logging

from flask import Blueprint, render_template, request
from flask_login import current_user, login_required

from models import recommendation_model, saved_scholarship_model
from services import recommendation_service
from services.recommendation_service import decorate_recommendation
from utils.decorators import api_login_required, db_required
from utils.helpers import api_response, log_event

logger = logging.getLogger("scholarmatch")
recommendation_bp = Blueprint("recommendations", __name__)


@recommendation_bp.route("/recommendations")
@login_required
def recommendations_page():
    return render_template("recommendations.html")


@recommendation_bp.route("/api/recommendations/generate", methods=["POST"])
@api_login_required
@db_required
def generate_recommendations():
    try:
        summary = recommendation_service.generate_for_user(current_user.id)
        log_event(
            "recommendations_generated",
            f"Recommendations generated ({summary['generated']}) using {summary['method']}",
            actor_id=current_user.id,
        )
        return api_response("Recommendations generated", data=summary)
    except Exception:
        logger.exception("Recommendation generation failed")
        return api_response("Recommendations could not be generated", status=500)


@recommendation_bp.route("/api/recommendations")
@api_login_required
@db_required
def list_recommendations():
    status = request.args.get("status", "")
    try:
        docs = recommendation_model.list_for_user(current_user.id, status=status)
        enriched = []
        for doc in docs:
            item = decorate_recommendation(doc)
            scholarship = item.get("scholarship")
            if scholarship:
                item["is_saved"] = saved_scholarship_model.is_saved(
                    current_user.id, scholarship["id"]
                )
            enriched.append(item)
        return api_response(
            "Recommendations retrieved",
            data={
                "items": enriched,
                "total": recommendation_model.count_for_user(current_user.id, status),
            },
        )
    except Exception:
        logger.exception("Could not load recommendations")
        return api_response("Could not load recommendations", status=500)
