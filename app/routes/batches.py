from datetime import date

from flask import Blueprint, jsonify, request

from app.extensions import db
from app.models import Batch, Medicine
from app.security import admin_required, login_required


batches_bp = Blueprint(
    "batches",
    __name__,
    url_prefix="/api/batches",
)


def parse_iso_date(value):
    if not isinstance(value, str):
        return None

    try:
        return date.fromisoformat(value.strip())
    except ValueError:
        return None


def batch_to_dict(batch):
    return {
        "id": batch.id,
        "medicine_id": batch.medicine_id,
        "medicine": batch.medicine.name if batch.medicine else None,
        "batch_number": batch.batch_number,
        "quantity": batch.quantity,
        "expiry_date": batch.expiry_date.isoformat(),
    }


@batches_bp.route("", methods=["POST"])
@admin_required
def add_batch():
    data = request.get_json(silent=True) or {}

    medicine_id = data.get("medicine_id")
    batch_number = data.get("batch_number")
    quantity = data.get("quantity")
    expiry_date = parse_iso_date(data.get("expiry_date"))

    if type(medicine_id) is not int:
        return jsonify({"error": "Medicine ID must be an integer."}), 400

    medicine = db.session.get(Medicine, medicine_id)
    if not medicine or not medicine.is_active:
        return jsonify({"error": "Medicine not found."}), 404

    if not isinstance(batch_number, str) or not batch_number.strip():
        return jsonify({"error": "Batch number is required."}), 400

    if type(quantity) is not int or quantity < 0:
        return jsonify({"error": "Quantity must be a non-negative integer."}), 400

    if expiry_date is None:
        return jsonify({"error": "Expiry date must use YYYY-MM-DD format."}), 400

    existing = Batch.query.filter(
        db.func.lower(Batch.batch_number) == batch_number.strip().lower()
    ).first()
    if existing:
        return jsonify({"error": "A batch with this batch number already exists."}), 409

    batch = Batch(
        medicine_id=medicine_id,
        batch_number=batch_number.strip(),
        quantity=quantity,
        expiry_date=expiry_date,
    )

    try:
        db.session.add(batch)
        db.session.commit()
        return jsonify({
            "message": "Batch added successfully.",
            "batch": batch_to_dict(batch),
        }), 201
    except Exception:
        db.session.rollback()
        return jsonify({"error": "Unable to add batch."}), 500


@batches_bp.route("", methods=["GET"])
def get_batches():
    batches = Batch.query.order_by(Batch.expiry_date.asc()).all()
    return jsonify({
        "count": len(batches),
        "batches": [batch_to_dict(batch) for batch in batches],
    }), 200


@batches_bp.route("/<int:batch_id>", methods=["GET"])
def get_batch(batch_id):
    batch = db.session.get(Batch, batch_id)
    if not batch:
        return jsonify({"error": "Batch not found."}), 404

    return jsonify({"batch": batch_to_dict(batch)}), 200


@batches_bp.route("/medicine/<int:medicine_id>", methods=["GET"])
def get_medicine_batches(medicine_id):
    medicine = db.session.get(Medicine, medicine_id)
    if not medicine or not medicine.is_active:
        return jsonify({"error": "Medicine not found."}), 404

    batches = Batch.query.filter_by(medicine_id=medicine_id).order_by(
        Batch.expiry_date.asc()
    ).all()

    return jsonify({
        "medicine_id": medicine_id,
        "medicine": medicine.name,
        "count": len(batches),
        "batches": [batch_to_dict(batch) for batch in batches],
    }), 200


@batches_bp.route("/<int:batch_id>", methods=["PUT"])
@admin_required
def update_batch(batch_id):
    batch = db.session.get(Batch, batch_id)
    if not batch:
        return jsonify({"error": "Batch not found."}), 404

    data = request.get_json(silent=True) or {}

    if "medicine_id" in data:
        medicine_id = data["medicine_id"]
        if type(medicine_id) is not int:
            return jsonify({"error": "Medicine ID must be an integer."}), 400

        medicine = db.session.get(Medicine, medicine_id)
        if not medicine or not medicine.is_active:
            return jsonify({"error": "Medicine not found."}), 404
        batch.medicine_id = medicine_id

    if "batch_number" in data:
        batch_number = data["batch_number"]
        if not isinstance(batch_number, str) or not batch_number.strip():
            return jsonify({"error": "Batch number cannot be empty."}), 400

        normalized = batch_number.strip()
        existing = Batch.query.filter(
            db.func.lower(Batch.batch_number) == normalized.lower(),
            Batch.id != batch_id,
        ).first()
        if existing:
            return jsonify({"error": "A batch with this batch number already exists."}), 409
        batch.batch_number = normalized

    if "quantity" in data:
        quantity = data["quantity"]
        if type(quantity) is not int or quantity < 0:
            return jsonify({"error": "Quantity must be a non-negative integer."}), 400
        batch.quantity = quantity

    if "expiry_date" in data:
        expiry_date = parse_iso_date(data["expiry_date"])
        if expiry_date is None:
            return jsonify({"error": "Expiry date must use YYYY-MM-DD format."}), 400
        batch.expiry_date = expiry_date

    try:
        db.session.commit()
        return jsonify({
            "message": "Batch updated successfully.",
            "batch": batch_to_dict(batch),
        }), 200
    except Exception:
        db.session.rollback()
        return jsonify({"error": "Unable to update batch."}), 500
