
from datetime import date, timedelta

from flask import Blueprint, jsonify, request

from app.extensions import db
from app.models import Alert, Medicine, Batch
from app.security import admin_required, login_required


alerts_bp = Blueprint(
    "alerts",
    __name__,
    url_prefix="/api/alerts"
)


def create_alert(medicine_id, alert_type, message):
    existing = Alert.query.filter_by(
        medicine_id=medicine_id,
        alert_type=alert_type,
        message=message,
        status="Active"
    ).first()

    if existing:
        return

    alert = Alert(
        medicine_id=medicine_id,
        alert_type=alert_type,
        message=message,
        status="Active"
    )

    db.session.add(alert)


def refresh_inventory_alerts():
    today = date.today()
    expiry_limit = today + timedelta(days=30)

    medicines = Medicine.query.filter_by(is_active=True).all()

    for medicine in medicines:
        batches = Batch.query.filter_by(
            medicine_id=medicine.id
        ).all()

        available_stock = sum(
            batch.quantity
            for batch in batches
            if batch.expiry_date >= today
        )

        if available_stock == 0:
            create_alert(
                medicine.id,
                "OUT_OF_STOCK",
                f"{medicine.name} is out of stock."
            )

        elif available_stock <= medicine.reorder_level:
            create_alert(
                medicine.id,
                "LOW_STOCK",
                f"{medicine.name} has low stock. "
                f"Available quantity: {available_stock}."
            )

        for batch in batches:
            if batch.quantity <= 0:
                continue

            if batch.expiry_date < today:
                create_alert(
                    medicine.id,
                    "EXPIRED",
                    f"Batch {batch.batch_number} of "
                    f"{medicine.name} has expired."
                )

            elif batch.expiry_date <= expiry_limit:
                create_alert(
                    medicine.id,
                    "EXPIRY_SOON",
                    f"Batch {batch.batch_number} of "
                    f"{medicine.name} expires on "
                    f"{batch.expiry_date.isoformat()}."
                )


@alerts_bp.route("/refresh", methods=["POST"])
@admin_required
def refresh_alerts():
    try:
        refresh_inventory_alerts()
        db.session.commit()

        return jsonify({
            "message": "Inventory alerts refreshed successfully."
        }), 200

    except Exception:
        db.session.rollback()

        return jsonify({
            "error": "Unable to refresh inventory alerts."
        }), 500


@alerts_bp.route("", methods=["GET"])
def get_alerts():
    query = Alert.query

    alert_type = request.args.get("type")
    status = request.args.get("status")

    if alert_type:
        query = query.filter_by(alert_type=alert_type.upper())

    if status:
        query = query.filter_by(status=status.capitalize())

    alerts = query.order_by(
        Alert.created_at.desc()
    ).all()

    return jsonify({
        "count": len(alerts),
        "alerts": [
            {
                "id": alert.id,
                "medicine_id": alert.medicine_id,
                "medicine": alert.medicine.name,
                "alert_type": alert.alert_type,
                "message": alert.message,
                "status": alert.status,
                "created_at": (
                    alert.created_at.isoformat()
                    if alert.created_at else None
                )
            }
            for alert in alerts
        ]
    }), 200


@alerts_bp.route("/summary", methods=["GET"])
def get_alert_summary():
    alerts = Alert.query.all()

    return jsonify({
        "total_alerts": len(alerts),
        "active_alerts": sum(
            1 for alert in alerts if alert.status == "Active"
        ),
        "resolved_alerts": sum(
            1 for alert in alerts if alert.status == "Resolved"
        ),
        "low_stock": sum(
            1 for alert in alerts
            if alert.alert_type == "LOW_STOCK"
            and alert.status == "Active"
        ),
        "out_of_stock": sum(
            1 for alert in alerts
            if alert.alert_type == "OUT_OF_STOCK"
            and alert.status == "Active"
        ),
        "expiry_soon": sum(
            1 for alert in alerts
            if alert.alert_type == "EXPIRY_SOON"
            and alert.status == "Active"
        ),
        "expired": sum(
            1 for alert in alerts
            if alert.alert_type == "EXPIRED"
            and alert.status == "Active"
        )
    }), 200


@alerts_bp.route("/<int:alert_id>/resolve", methods=["PATCH"])
@admin_required
def resolve_alert(alert_id):
    alert = db.session.get(Alert, alert_id)

    if not alert:
        return jsonify({
            "error": "Alert not found."
        }), 404

    alert.status = "Resolved"

    try:
        db.session.commit()

        return jsonify({
            "message": "Alert resolved successfully.",
            "alert_id": alert.id,
            "status": alert.status
        }), 200

    except Exception:
        db.session.rollback()

        return jsonify({
            "error": "Unable to resolve alert."
        }), 500
