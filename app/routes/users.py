from flask import Blueprint, g, jsonify, render_template, request
from werkzeug.security import generate_password_hash
from app.extensions import db
from app.models import User
from app.security import admin_required

users_bp = Blueprint("users", __name__)
ROLES = ("Admin", "Manager", "Staff", "Customer")


def show(u):
    return {"id": u.id, "username": u.username, "role": u.role, "is_active": u.is_active}


@users_bp.get("/users")
@admin_required
def page():
    return render_template("users.html")


@users_bp.get("/api/users")
@admin_required
def list_users():
    return jsonify(users=[show(u) for u in User.query.order_by(User.id)])


@users_bp.post("/api/users")
@admin_required
def create_user():
    d = request.get_json(silent=True) or {}
    name, email, pw, role = (str(d.get(k) or "").strip() for k in ("username", "email", "password", "role"))
    if not name or "@" not in email or len(pw) < 12 or role not in ROLES:
        return jsonify(error="Enter a username, email, role and a password of 12+ characters."), 400
    if User.query.filter(db.or_(User.username == name, User.email == email)).first():
        return jsonify(error="That username or email already exists."), 409
    u = User(username=name, email=email, role=role, password_hash=generate_password_hash(pw))
    db.session.add(u)
    db.session.commit()
    return jsonify(user=show(u)), 201


@users_bp.post("/api/users/<int:user_id>/toggle")
@admin_required
def toggle(user_id):
    u = db.session.get(User, user_id)
    if not u:
        return jsonify(error="User not found."), 404
    if u.id == g.current_user.id:
        return jsonify(error="You cannot disable your own account."), 400
    u.is_active = not u.is_active
    db.session.commit()
    return jsonify(user=show(u))
