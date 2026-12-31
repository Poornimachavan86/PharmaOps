from flask import Blueprint, current_app, jsonify, request
from sqlalchemy import select, update
from sqlalchemy.exc import SQLAlchemyError

from app.extensions import db
from app.models import Batch, StockMovement
from app.routes.auth import get_current_user, login_required, role_required


stock_movements_bp = Blueprint(
    "stock_movements",
    __name__,
    url_prefix="/api/stock-movements",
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
        "created_at": (
            movement.created_at.isoformat()
            if movement.created_at
            else None
        ),
    }


def validate_movement(data):
    batch_id = data.get("batch_id")
    quantity = data.get("quantity")
    notes = data.get("notes")

    if type(batch_id) is not int:
        return None, "Batch ID must be an integer.", 400

    if type(quantity) is not int or quantity <= 0:
        return None, "Quantity must be a positive integer.", 400

    if notes is not None and not isinstance(notes, str):
        return None, "Notes must be text.", 400

    if notes is not None and len(notes) > 250:
        return None, "Notes cannot exceed 250 characters.", 400

    batch = db.session.get(Batch, batch_id)
    if not batch:
        return None, "Batch not found.", 404

    user = get_current_user()
    if not user:
        return None, "Authentication required.", 401

    return (batch, user, quantity, notes), None, None


def read_movement_data():
    data = request.get_json(silent=True)
    if not isinstance(data, dict):
        return None, jsonify({"error": "A JSON object is required."}), 400

    result, error, status = validate_movement(data)
    if error:
        return None, jsonify({"error": error}), status

    return result, None, None


def persist_movement(batch, user, quantity, movement_type, notes):
    movement = StockMovement(
        batch_id=batch.id,
        user_id=user.id,
        movement_type=movement_type,
        quantity=quantity,
        notes=notes,
    )
    db.session.add(movement)
    db.session.flush()
    db.session.commit()
    return movement


@stock_movements_bp.route("/add", methods=["POST"])
@role_required("Admin", "Manager", "Staff")
def add_stock():
    values, error_response, status = read_movement_data()
    if error_response:
        return error_response, status

    batch, user, quantity, notes = values

    try:
        result = db.session.execute(
            update(Batch)
            .where(Batch.id == batch.id)
            .values(quantity=Batch.quantity + quantity)
        )
        if result.rowcount != 1:
            db.session.rollback()
            return jsonify({"error": "Batch not found."}), 404

        db.session.refresh(batch)
        movement = persist_movement(
            batch, user, quantity, "IN", notes
        )
        return jsonify({
            "message": "Stock added successfully.",
            "current_quantity": batch.quantity,
            "movement": movement_to_dict(movement),
        }), 201
    except SQLAlchemyError:
        db.session.rollback()
        current_app.logger.exception("Unable to add stock.")
        return jsonify({"error": "Unable to add stock."}), 500


@stock_movements_bp.route("/reduce", methods=["POST"])
@role_required("Admin", "Manager", "Staff")
def reduce_stock():
    values, error_response, status = read_movement_data()
    if error_response:
        return error_response, status

    batch, user, quantity, notes = values

    try:
        result = db.session.execute(
            update(Batch)
            .where(
                Batch.id == batch.id,
                Batch.quantity >= quantity,
            )
            .values(quantity=Batch.quantity - quantity)
        )
        if result.rowcount != 1:
            db.session.rollback()
            available_quantity = db.session.execute(
                select(Batch.quantity).where(Batch.id == batch.id)
            ).scalar_one_or_none()

            if available_quantity is None:
                return jsonify({"error": "Batch not found."}), 404

            return jsonify({
                "error": "Insufficient stock.",
                "available_quantity": available_quantity,
            }), 400

        db.session.refresh(batch)
        movement = persist_movement(
            batch, user, quantity, "OUT", notes
        )
        return jsonify({
            "message": "Stock reduced successfully.",
            "current_quantity": batch.quantity,
            "movement": movement_to_dict(movement),
        }), 200
    except SQLAlchemyError:
        db.session.rollback()
        current_app.logger.exception("Unable to reduce stock.")
        return jsonify({"error": "Unable to reduce stock."}), 500


@stock_movements_bp.route("", methods=["GET"])
@login_required
def get_movements():
    movements = StockMovement.query.order_by(
        StockMovement.created_at.desc(),
        StockMovement.id.desc(),
    ).all()

    return jsonify({
        "count": len(movements),
        "movements": [
            movement_to_dict(movement)
            for movement in movements
        ],
    }), 200


@stock_movements_bp.route("/batch/<int:batch_id>", methods=["GET"])
@login_required
def get_batch_movements(batch_id):
    batch = db.session.get(Batch, batch_id)
    if not batch:
        return jsonify({"error": "Batch not found."}), 404

    movements = StockMovement.query.filter_by(
        batch_id=batch_id
    ).order_by(
        StockMovement.created_at.desc(),
        StockMovement.id.desc(),
    ).all()

    return jsonify({
        "batch_id": batch_id,
        "batch_number": batch.batch_number,
        "current_quantity": batch.quantity,
        "count": len(movements),
        "movements": [
            movement_to_dict(movement)
            for movement in movements
        ],
    }), 200
