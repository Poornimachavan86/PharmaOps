
from datetime import date

from flask import Blueprint, jsonify, request
from sqlalchemy import select

from app.extensions import db
from app.models import StockMovement, Batch, User


stock_movements_bp = Blueprint(
    "stock_movements",
    __name__,
    url_prefix="/api/stock-movements"
)


def movement_to_dict(movement):
    return {
        "id": movement.id,
        "batch_id": movement.batch_id,
        "batch_number": movement.batch.batch_number,
        "medicine": movement.batch.medicine.name,
        "movement_type": movement.movement_type,
        "quantity": movement.quantity,
        "notes": movement.notes,
        "user_id": movement.user_id,
        "username": movement.user.username,
        "created_at": movement.created_at.isoformat()
        if movement.created_at else None
    }


def validate_movement(data):
    batch_id = data.get("batch_id")
    quantity = data.get("quantity")
    user_id = data.get("user_id")

    if type(batch_id) is not int:
        return None, "Batch ID must be an integer."

    if type(quantity) is not int or quantity <= 0:
        return None, "Quantity must be a positive integer."

    if type(user_id) is not int:
        return None, "User ID must be an integer."

    batch = db.session.get(Batch, batch_id)

    if not batch:
        return None, "Batch not found."

    user = db.session.get(User, user_id)

    if not user or not user.is_active:
        return None, "Active user not found."

    return (batch, user, quantity), None


def record_movement(batch, user, quantity, movement_type, notes):
    movement = StockMovement(
        batch_id=batch.id,
        user_id=user.id,
        movement_type=movement_type,
        quantity=quantity,
        notes=notes
    )

    db.session.add(movement)
    db.session.commit()

    return movement


@stock_movements_bp.route("/add", methods=["POST"])
def add_stock():
    data = request.get_json(silent=True) or {}

    result, error = validate_movement(data)

    if error:
        return jsonify({"error": error}), 400

    batch, user, quantity = result

    try:
        batch.quantity += quantity

        movement = record_movement(
            batch,
            user,
            quantity,
            "IN",
            data.get("notes")
        )

        return jsonify({
            "message": "Stock added successfully.",
            "current_quantity": batch.quantity,
            "movement": movement_to_dict(movement)
        }), 201

    except Exception:
        db.session.rollback()
        return jsonify({"error": "Unable to add stock."}), 500


@stock_movements_bp.route("/reduce", methods=["POST"])
def reduce_stock():
    data = request.get_json(silent=True) or {}

    result, error = validate_movement(data)

    if error:
        return jsonify({"error": error}), 400

    batch, user, quantity = result

    if batch.quantity < quantity:
        return jsonify({
            "error": "Insufficient stock.",
            "available_quantity": batch.quantity
        }), 400

    try:
        batch.quantity -= quantity

        movement = record_movement(
            batch,
            user,
            quantity,
            "OUT",
            data.get("notes")
        )

        return jsonify({
            "message": "Stock reduced successfully.",
            "current_quantity": batch.quantity,
            "movement": movement_to_dict(movement)
        }), 200

    except Exception:
        db.session.rollback()
        return jsonify({"error": "Unable to reduce stock."}), 500


@stock_movements_bp.route("", methods=["GET"])
def get_movements():
    movements = StockMovement.query.order_by(
        StockMovement.created_at.desc()
    ).all()

    return jsonify({
        "count": len(movements),
        "movements": [
            movement_to_dict(movement)
            for movement in movements
        ]
    }), 200


@stock_movements_bp.route("/batch/<int:batch_id>", methods=["GET"])
def get_batch_movements(batch_id):
    batch = db.session.get(Batch, batch_id)

    if not batch:
        return jsonify({"error": "Batch not found."}), 404

    movements = StockMovement.query.filter_by(
        batch_id=batch_id
    ).order_by(
        StockMovement.created_at.desc()
    ).all()

    return jsonify({
        "batch_id": batch_id,
        "batch_number": batch.batch_number,
        "current_quantity": batch.quantity,
        "count": len(movements),
        "movements": [
            movement_to_dict(movement)
            for movement in movements
        ]
    }), 200
