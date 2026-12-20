
from flask import Blueprint, request, jsonify

from app.extensions import db
from app.models import Supplier, Medicine
from app.security import admin_required, login_required


suppliers_bp = Blueprint(
    "suppliers",
    __name__,
    url_prefix="/api/suppliers"
)


def supplier_to_dict(supplier):

    return {
        "id": supplier.id,
        "name": supplier.name,
        "email": supplier.email,
        "phone": supplier.phone,
        "address": supplier.address,
        "medicine_count": len([
            m for m in supplier.medicines
            if m.is_active
        ])
    }


# CREATE SUPPLIER
@suppliers_bp.route("", methods=["POST"])
@admin_required
def add_supplier():

    data = request.get_json(silent=True) or {}

    name = data.get("name")

    if not isinstance(name, str) or not name.strip():
        return jsonify({
            "error": "Supplier name is required."
        }), 400

    supplier = Supplier(
        name=name.strip(),
        email=data.get("email"),
        phone=data.get("phone"),
        address=data.get("address")
    )

    try:

        db.session.add(supplier)
        db.session.commit()

        return jsonify({
            "message": "Supplier added successfully.",
            "supplier": supplier_to_dict(supplier)
        }), 201

    except Exception:

        db.session.rollback()

        return jsonify({
            "error": "Unable to add supplier."
        }), 500


# GET ALL SUPPLIERS
@suppliers_bp.route("", methods=["GET"])
def get_suppliers():

    suppliers = Supplier.query.order_by(
        Supplier.id.desc()
    ).all()

    return jsonify({
        "count": len(suppliers),
        "suppliers": [
            supplier_to_dict(s)
            for s in suppliers
        ]
    }), 200


# GET ONE SUPPLIER
@suppliers_bp.route("/<int:supplier_id>", methods=["GET"])
def get_supplier(supplier_id):

    supplier = db.session.get(
        Supplier,
        supplier_id
    )

    if not supplier:
        return jsonify({
            "error": "Supplier not found."
        }), 404

    return jsonify({
        "supplier": supplier_to_dict(supplier)
    }), 200


# UPDATE SUPPLIER
@suppliers_bp.route("/<int:supplier_id>", methods=["PUT"])
@admin_required
def update_supplier(supplier_id):

    supplier = db.session.get(
        Supplier,
        supplier_id
    )

    if not supplier:
        return jsonify({
            "error": "Supplier not found."
        }), 404

    data = request.get_json(silent=True) or {}

    allowed_fields = [
        "name",
        "email",
        "phone",
        "address"
    ]

    for field in allowed_fields:

        if field in data:

            value = data[field]

            if field == "name":

                if not isinstance(value, str) or not value.strip():
                    return jsonify({
                        "error": "Supplier name cannot be empty."
                    }), 400

                value = value.strip()

            elif value is not None and not isinstance(value, str):

                return jsonify({
                    "error": f"{field} must be text."
                }), 400

            setattr(supplier, field, value)

    try:

        db.session.commit()

        return jsonify({
            "message": "Supplier updated successfully.",
            "supplier": supplier_to_dict(supplier)
        }), 200

    except Exception:

        db.session.rollback()

        return jsonify({
            "error": "Unable to update supplier."
        }), 500


# VIEW SUPPLIER'S MEDICINES
@suppliers_bp.route("/<int:supplier_id>/medicines", methods=["GET"])
def get_supplier_medicines(supplier_id):

    supplier = db.session.get(
        Supplier,
        supplier_id
    )

    if not supplier:
        return jsonify({
            "error": "Supplier not found."
        }), 404

    medicines = Medicine.query.filter_by(
        supplier_id=supplier_id,
        is_active=True
    ).all()

    return jsonify({
        "supplier": supplier.name,
        "count": len(medicines),
        "medicines": [
            {
                "id": m.id,
                "name": m.name,
                "category": m.category
            }
            for m in medicines
        ]
    }), 200
