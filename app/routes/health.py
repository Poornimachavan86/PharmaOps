
from flask import Blueprint, jsonify

from app.extensions import db


health_bp = Blueprint(
    "health",
    __name__
)


@health_bp.route("/health", methods=["GET"])
def health_check():

    try:

        db.session.execute(
            db.text("SELECT 1")
        )

        return jsonify({
            "status": "healthy",
            "application": "PharmaOps",
            "database": "connected"
        }), 200

    except Exception:

        db.session.rollback()

        return jsonify({
            "status": "unhealthy",
            "application": "PharmaOps",
            "database": "disconnected"
        }), 503
