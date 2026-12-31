
from flask import Blueprint, g, request, jsonify
from sqlalchemy import or_

from app.extensions import db
from app.models import Medicine, Supplier
from app.security import admin_required, manager_required, roles_required


medicines_bp = Blueprint(
    "medicines",
    __name__,
    url_prefix="/api/medicines"
)


def medicine_to_dict(medicine):

    total_stock = sum(
        batch.quantity
        for batch in medicine.batches
    )

    return {
        "id": medicine.id,
        "name": medicine.name,
        "generic_name": medicine.generic_name,
        "category": medicine.category,
        "manufacturer": medicine.manufacturer,
        "supplier_id": medicine.supplier_id,
        "supplier": (
            medicine.supplier.name
            if medicine.supplier else None
        ),
        "reorder_level": medicine.reorder_level,
        "total_stock": total_stock,
        "is_active": medicine.is_active
    }


# CREATE MEDICINE
@medicines_bp.route("", methods=["POST"])
@manager_required
def add_medicine():

    data = request.get_json(silent=True) or {}

    name = data.get("name")

    if not isinstance(name, str) or not name.strip():
        return jsonify({
            "error": "Medicine name is required."
        }), 400

    reorder_level = data.get("reorder_level", 10)

    if type(reorder_level) is not int or reorder_level < 0:
        return jsonify({
            "error": "Reorder level must be a non-negative integer."
        }), 400

    supplier_id = data.get("supplier_id")

    if supplier_id is not None:

        if type(supplier_id) is not int:
            return jsonify({
                "error": "Invalid supplier ID."
            }), 400

        supplier = db.session.get(Supplier, supplier_id)

        if not supplier:
            return jsonify({
                "error": "Supplier not found."
            }), 404

    medicine = Medicine(
        name=name.strip(),
        generic_name=data.get("generic_name"),
        category=data.get("category"),
        manufacturer=data.get("manufacturer"),
        supplier_id=supplier_id,
        reorder_level=reorder_level
    )

    try:

        db.session.add(medicine)
        db.session.commit()

        return jsonify({
            "message": "Medicine added successfully.",
            "medicine": medicine_to_dict(medicine)
        }), 201

    except Exception:

        db.session.rollback()

        return jsonify({
            "error": "Unable to add medicine."
        }), 500


# READ ALL MEDICINES
@medicines_bp.route("", methods=["GET"])
def get_medicines():

    medicines = Medicine.query.filter_by(
        is_active=True
    ).order_by(
        Medicine.id.desc()
    ).all()

    return jsonify({
        "count": len(medicines),
        "medicines": [
            medicine_to_dict(m)
            for m in medicines
        ]
    }), 200


# SEARCH MEDICINES
@medicines_bp.route("/search", methods=["GET"])
def search_medicines():

    keyword = request.args.get(
        "q", ""
    ).strip()

    if not keyword:
        return jsonify({
            "error": "Provide a search keyword using ?q="
        }), 400

    medicines = Medicine.query.filter(
        Medicine.is_active.is_(True),
        or_(
            Medicine.name.ilike(f"%{keyword}%"),
            Medicine.generic_name.ilike(f"%{keyword}%"),
            Medicine.category.ilike(f"%{keyword}%")
        )
    ).all()

    return jsonify({
        "count": len(medicines),
        "medicines": [
            medicine_to_dict(m)
            for m in medicines
        ]
    }), 200


# READ ONE MEDICINE
@medicines_bp.route("/<int:medicine_id>", methods=["GET"])
def get_medicine(medicine_id):

    medicine = Medicine.query.filter_by(
        id=medicine_id,
        is_active=True
    ).first()

    if not medicine:
        return jsonify({
            "error": "Medicine not found."
        }), 404

    return jsonify({
        "medicine": medicine_to_dict(medicine)
    }), 200


# UPDATE MEDICINE
@medicines_bp.route("/<int:medicine_id>", methods=["PUT"])
@roles_required("Admin", "Manager", "Staff")
def update_medicine(medicine_id):

    medicine = Medicine.query.filter_by(
        id=medicine_id,
        is_active=True
    ).first()

    if not medicine:
        return jsonify({
            "error": "Medicine not found."
        }), 404

    data = request.get_json(silent=True) or {}
    role = g.current_user.role.lower()
    if role == "staff" and any(k in data for k in ("name", "supplier_id", "reorder_level")):
        return jsonify({"error": "Staff may only update medicine descriptions and classifications."}), 403

    allowed_fields = [
        "name",
        "generic_name",
        "category",
        "manufacturer"
    ] if role != "staff" else ["generic_name", "category", "manufacturer"]

    for field in allowed_fields:

        if field in data:

            value = data[field]

            if field == "name":

                if not isinstance(value, str) or not value.strip():
                    return jsonify({
                        "error": "Medicine name cannot be empty."
                    }), 400

                value = value.strip()

            elif value is not None and not isinstance(value, str):

                return jsonify({
                    "error": f"{field} must be text."
                }), 400

            setattr(medicine, field, value)

    if "reorder_level" in data:

        value = data["reorder_level"]

        if type(value) is not int or value < 0:
            return jsonify({
                "error": "Reorder level must be a non-negative integer."
            }), 400

        medicine.reorder_level = value

    if "supplier_id" in data:

        supplier_id = data["supplier_id"]

        if supplier_id is not None:

            if type(supplier_id) is not int:
                return jsonify({
                    "error": "Invalid supplier ID."
                }), 400

            supplier = db.session.get(Supplier, supplier_id)

            if not supplier:
                return jsonify({
                    "error": "Supplier not found."
                }), 404

        medicine.supplier_id = supplier_id

    try:

        db.session.commit()

        return jsonify({
            "message": "Medicine updated successfully.",
            "medicine": medicine_to_dict(medicine)
        }), 200

    except Exception:

        db.session.rollback()

        return jsonify({
            "error": "Unable to update medicine."
        }), 500


# DEACTIVATE MEDICINE
@medicines_bp.route("/<int:medicine_id>", methods=["DELETE"])
@admin_required
def delete_medicine(medicine_id):

    medicine = Medicine.query.filter_by(
        id=medicine_id,
        is_active=True
    ).first()

    if not medicine:
        return jsonify({
            "error": "Medicine not found."
        }), 404

    # Preserve historical stock and batch records.
    medicine.is_active = False

    try:

        db.session.commit()

        return jsonify({
            "message": "Medicine deactivated successfully."
        }), 200

    except Exception:

        db.session.rollback()

        return jsonify({
            "error": "Unable to deactivate medicine."
        }), 500
