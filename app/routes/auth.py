
import time
from functools import wraps

from flask import Blueprint, current_app, jsonify, request, session
from werkzeug.security import check_password_hash, generate_password_hash

from app.extensions import db
from app.models import User


auth_bp = Blueprint(
    "auth",
    __name__,
    url_prefix="/api/auth"
)


def get_current_user():
    user_id = session.get("user_id")

    if not user_id:
        return None

    user = db.session.get(User, user_id)

    if not user or not user.is_active:
        session.clear()
        return None

    return user


def login_required(view):
    @wraps(view)
    def wrapped(*args, **kwargs):

        user = get_current_user()

        if not user:
            return jsonify({
                "error": "Authentication required. Please log in."
            }), 401

        return view(*args, **kwargs)

    return wrapped


@auth_bp.route("/csrf", methods=["GET"])
def csrf():
    token = session.get("_csrf_token")
    if not token:
        import secrets
        token = secrets.token_urlsafe(32)
        session["_csrf_token"] = token
    return jsonify({"csrf_token": token}), 200


@auth_bp.route("/register", methods=["POST"])
def register():
    data = request.get_json(silent=True) or {}
    username = str(data.get("username") or "").strip()
    email = str(data.get("email") or "").strip().lower()
    password = data.get("password")
    if not username or "@" not in email or not isinstance(password, str) or len(password) < 12:
        return jsonify({"error": "Enter a username, valid email and a 12+ character password."}), 400
    if User.query.filter(db.or_(User.username == username, User.email == email)).first():
        return jsonify({"error": "That username or email already exists."}), 409
    user = User(username=username, email=email, role="Customer",
                password_hash=generate_password_hash(password))
    db.session.add(user)
    db.session.commit()
    return jsonify({"message": "Customer account created.", "user": {
        "id": user.id, "username": user.username, "email": user.email, "role": user.role
    }}), 201


@auth_bp.route("/profile", methods=["GET", "PUT"])
@login_required
def profile():
    user = get_current_user()
    if request.method == "GET":
        return jsonify({"user": {
            "id": user.id, "username": user.username, "email": user.email,
            "role": user.role, "department": user.department,
            "location": user.location, "phone": user.phone, "address": user.address,
        }}), 200
    data = request.get_json(silent=True) or {}
    for field in ("department", "location", "phone", "address"):
        if field in data:
            value = data[field]
            if value is not None and not isinstance(value, str):
                return jsonify({"error": f"{field} must be text."}), 400
            setattr(user, field, value.strip() if isinstance(value, str) else None)
    db.session.commit()
    return jsonify({"message": "Profile updated."}), 200


def role_required(*allowed_roles):
    def decorator(view):

        @wraps(view)
        def wrapped(*args, **kwargs):

            user = get_current_user()

            if not user:
                return jsonify({
                    "error": "Authentication required."
                }), 401

            if user.role not in allowed_roles:
                return jsonify({
                    "error": "You do not have permission."
                }), 403

            return view(*args, **kwargs)

        return wrapped

    return decorator


@auth_bp.route("/login", methods=["POST"])
def login():

    data = request.get_json(silent=True) or {}

    username = data.get("username")
    password = data.get("password")

    if not isinstance(username, str) or not username.strip():
        return jsonify({
            "error": "Username is required."
        }), 400

    if not isinstance(password, str) or not password:
        return jsonify({
            "error": "Password is required."
        }), 400

    failures = current_app.extensions.setdefault("login_failures", {})
    key = (request.remote_addr, username.strip().lower())
    now = time.time()
    recent = [t for t in failures.get(key, []) if now - t < 300]
    if len(recent) >= 5:
        return jsonify({"error": "Too many attempts. Try again in 5 minutes."}), 429
    failures[key] = recent + [now]

    user = User.query.filter_by(
        username=username.strip()
    ).first()

    if not user or not user.is_active:
        return jsonify({
            "error": "Invalid username or password."
        }), 401

    if not check_password_hash(user.password_hash, password):
        return jsonify({
            "error": "Invalid username or password."
        }), 401

    failures.pop(key, None)
    session.clear()
    session["user_id"] = user.id
    session.permanent = True

    return jsonify({
        "message": "Login successful.",
        "user": {
            "id": user.id,
            "username": user.username,
            "email": user.email,
            "role": user.role
        }
    }), 200


@auth_bp.route("/me", methods=["GET"])
@login_required
def current_user():

    user = get_current_user()

    return jsonify({
        "user": {
            "id": user.id,
            "username": user.username,
            "email": user.email,
            "role": user.role
        }
    }), 200


@auth_bp.route("/logout", methods=["POST"])
def logout():

    session.clear()

    return jsonify({
        "message": "Logged out successfully."
    }), 200
