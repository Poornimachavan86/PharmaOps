from datetime import date, timedelta

from flask import Blueprint, jsonify, request

from app.extensions import db
from app.models import Batch, Medicine, StockMovement, Supplier
from app.security import login_required


reports_bp = Blueprint("reports", __name__, url_prefix="/api/reports")


@reports_bp.route("/inventory", methods=["GET"])
@login_required
def inventory_report():
    medicines = Medicine.query.filter_by(is_active=True).all()
    batches = Batch.query.all()
    today = date.today()

    rows = []
    total_stock = 0
    low_stock_count = 0
    expired_count = 0

    for medicine in medicines:
        medicine_batches = [batch for batch in batches if batch.medicine_id == medicine.id]
        valid_batches = [batch for batch in medicine_batches if batch.expiry_date >= today]
        available = sum(batch.quantity for batch in valid_batches)
        total_stock += available
        if available <= medicine.reorder_level:
            low_stock_count += 1
        if any(batch.expiry_date < today for batch in medicine_batches):
            expired_count += 1
        rows.append({
            "medicine_id": medicine.id,
            "medicine": medicine.name,
            "reorder_level": medicine.reorder_level,
            "available_stock": available,
            "batch_count": len(medicine_batches),
            "status": "LOW_STOCK" if available <= medicine.reorder_level else "OK",
        })

    return jsonify({
        "generated_on": today.isoformat(),
        "totals": {
            "active_medicines": len(medicines),
            "suppliers": Supplier.query.count(),
            "batches": len(batches),
            "available_stock": total_stock,
            "low_stock_medicines": low_stock_count,
            "medicines_with_expired_batches": expired_count,
        },
        "medicines": rows,
    }), 200


@reports_bp.route("/expiry", methods=["GET"])
@login_required
def expiry_report():
    today = date.today()
    days = request.args.get("days", default=30, type=int)
    days = max(1, min(days or 30, 365))
    limit = today + timedelta(days=days)

    batches = Batch.query.filter(
        Batch.quantity > 0,
        Batch.expiry_date <= limit,
    ).order_by(Batch.expiry_date.asc()).all()

    return jsonify({
        "generated_on": today.isoformat(),
        "window_days": days,
        "count": len(batches),
        "batches": [
            {
                "batch_id": batch.id,
                "batch_number": batch.batch_number,
                "medicine_id": batch.medicine_id,
                "medicine": batch.medicine.name if batch.medicine else None,
                "quantity": batch.quantity,
                "expiry_date": batch.expiry_date.isoformat(),
                "status": "EXPIRED" if batch.expiry_date < today else "EXPIRING_SOON",
            }
            for batch in batches
        ],
    }), 200


@reports_bp.route("/movements", methods=["GET"])
@login_required
def movements_report():
    movements = StockMovement.query.order_by(
        StockMovement.created_at.desc(),
        StockMovement.id.desc(),
    ).all()

    incoming = sum(m.quantity for m in movements if m.movement_type == "IN")
    outgoing = sum(m.quantity for m in movements if m.movement_type == "OUT")

    return jsonify({
        "count": len(movements),
        "incoming_quantity": incoming,
        "outgoing_quantity": outgoing,
        "net_quantity": incoming - outgoing,
        "movements": [
            {
                "id": movement.id,
                "batch_id": movement.batch_id,
                "batch_number": movement.batch.batch_number,
                "medicine": movement.batch.medicine.name,
                "movement_type": movement.movement_type,
                "quantity": movement.quantity,
                "username": movement.user.username,
                "created_at": movement.created_at.isoformat() if movement.created_at else None,
            }
            for movement in movements
        ],
    }), 200
