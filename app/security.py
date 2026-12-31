"""Login checks and role checks for PharmaOps."""
from functools import wraps

from flask import g, jsonify, session

from app.extensions import db      # change if your db lives elsewhere
from app.models import User        # change if your User lives elsewhere


def get_current_user():
    """Return the logged-in User, or None."""
    user_id = session.get("user_id")
    if user_id is None:
        return None
    user = db.session.get(User, user_id)
    if user is None or getattr(user, "is_active", True) is False:
        session.clear()
        return None
    return user


def _role_of(user):
    return (user.role or "").strip().lower()


def login_required(view):
    """Allow any logged-in user (Admin or Staff)."""
    @wraps(view)
    def wrapper(*args, **kwargs):
        user = get_current_user()
        if user is None:
            return jsonify({"error": "Authentication required. Please log in."}), 401
        g.current_user = user
        return view(*args, **kwargs)
    return wrapper


def roles_required(*roles):
    """Allow only the listed roles, for example roles_required('admin')."""
    allowed = {r.lower() for r in roles}

    def decorator(view):
        @wraps(view)
        def wrapper(*args, **kwargs):
            user = get_current_user()
            if user is None:
                return jsonify({"error": "Authentication required. Please log in."}), 401
            if _role_of(user) not in allowed:
                return jsonify({"error": "You do not have permission to perform this action."}), 403
            g.current_user = user
            return view(*args, **kwargs)
        return wrapper
    return decorator


admin_required = roles_required("admin")
manager_required = roles_required("admin", "manager")