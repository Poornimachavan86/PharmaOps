
from functools import wraps

from flask import Blueprint, jsonify, request, session
from werkzeug.security import check_password_hash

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
