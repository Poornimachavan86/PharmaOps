
import os
import secrets
from datetime import timedelta

import click
from flask import Flask, abort, redirect, render_template, request, session, url_for
from werkzeug.security import generate_password_hash

from config import Config
from app.extensions import db


def create_app(test_config=None):

    app = Flask(
        __name__,
        instance_relative_config=True
    )

    app.config.from_object(Config)
    if test_config:
        app.config.update(test_config)

    # Development secret key.
    # Replace with an environment variable before deployment.
    if not app.config.get("SECRET_KEY"):
        app.config["SECRET_KEY"] = os.environ.get(
            "SECRET_KEY",
            "pharmaops-development-key-change-before-deployment"
        )

    app.config["SESSION_COOKIE_HTTPONLY"] = True
    app.config["SESSION_COOKIE_SAMESITE"] = "Lax"
    app.config["SESSION_COOKIE_SECURE"] = (
        os.environ.get("ENV", "").lower() == "production"
        or bool(os.environ.get("RENDER"))
    )
    app.config["PERMANENT_SESSION_LIFETIME"] = timedelta(minutes=30)

    os.makedirs(app.instance_path, exist_ok=True)

    db.init_app(app)

    from app import models
    from app.models import User

    from app.routes.health import health_bp
    from app.routes.medicines import medicines_bp
    from app.routes.suppliers import suppliers_bp
    from app.routes.batches import batches_bp
    from app.routes.stock_movements import stock_movements_bp
    from app.routes.alerts import alerts_bp
    from app.routes.auth import auth_bp
    from app.routes.reports import reports_bp

    app.register_blueprint(health_bp)
    app.register_blueprint(medicines_bp)
    app.register_blueprint(suppliers_bp)
    app.register_blueprint(batches_bp)
    app.register_blueprint(stock_movements_bp)
    app.register_blueprint(alerts_bp)
    app.register_blueprint(auth_bp)
    app.register_blueprint(reports_bp)
    from app.routes.analytics import analytics_bp
    from app.routes.users import users_bp
    from app.commands import register
    app.register_blueprint(analytics_bp)
    app.register_blueprint(users_bp)
    from app.routes.shop import shop_bp
    app.register_blueprint(shop_bp)
    register(app)
    from app.forecast import forecast_bp
    app.register_blueprint(forecast_bp)
    if os.environ.get("RENDER"):
        if not os.environ.get("SECRET_KEY"):
            raise RuntimeError("Set SECRET_KEY before deploying.")
        app.config["SESSION_COOKIE_SECURE"] = True
    app.config["MAX_CONTENT_LENGTH"] = 5 * 1024 * 1024
    with app.app_context():
        db.create_all()  # adds only missing tables; existing data is kept
        from sqlalchemy import inspect, text
        inspector = inspect(db.engine)
        if "shop_orders" in inspector.get_table_names():
            columns = {c["name"] for c in inspector.get_columns("shop_orders")}
            if "user_id" not in columns:
                db.session.execute(text("ALTER TABLE shop_orders ADD COLUMN user_id INTEGER"))
            if "gateway_payment_id" not in columns:
                db.session.execute(text("ALTER TABLE shop_orders ADD COLUMN gateway_payment_id VARCHAR(60)"))
            db.session.commit()
        if "users" in inspector.get_table_names():
            columns = {c["name"] for c in inspector.get_columns("users")}
            for name, definition in {
                "department": "VARCHAR(80)",
                "location": "VARCHAR(120)",
                "phone": "VARCHAR(20)",
                "address": "VARCHAR(300)",
            }.items():
                if name not in columns:
                    db.session.execute(text(f"ALTER TABLE users ADD COLUMN {name} {definition}"))
            db.session.commit()

    def csrf_token():
        token = session.get("_csrf_token")
        if not token:
            token = secrets.token_urlsafe(32)
            session["_csrf_token"] = token
        return token

    @app.context_processor
    def inject_csrf():
        return {"csrf_token": csrf_token}

    @app.before_request
    def csrf_protect():
        if app.config.get("TESTING") or request.method not in {"POST", "PUT", "PATCH", "DELETE"}:
            return None
        supplied = (
            request.headers.get("X-CSRF-Token")
            or request.form.get("csrf_token")
            or (request.get_json(silent=True) or {}).get("csrf_token")
        )
        if not supplied or not secrets.compare_digest(str(supplied), str(session.get("_csrf_token", ""))):
            abort(403)
        return None

    @app.after_request
    def secure_headers(response):
        response.headers["X-Content-Type-Options"] = "nosniff"
        response.headers["X-Frame-Options"] = "DENY"
        response.headers["Referrer-Policy"] = "same-origin"
        response.headers["Permissions-Policy"] = "camera=(), microphone=(), geolocation=()"
        return response

    # Frontend homepage
    @app.route("/")
    def home():
        return render_template("home.html")

    @app.get("/metrics")
    def metrics():
        from flask import Response
        return Response("# TYPE pharmaops_up gauge\npharmaops_up 1\n", mimetype="text/plain")

    @app.route("/dashboard")
    def dashboard():
        user = db.session.get(User, session.get("user_id")) if session.get("user_id") else None
        if not user or not user.is_active:
            return redirect(url_for("home") + "?login=1")
        if user.role.lower() == "customer":
            return redirect(url_for("shop.shop"))
        return render_template("index.html")
  

    @app.cli.command("create-admin")
    def create_admin():
        """Create an administrator account interactively."""
        username = click.prompt("Admin username").strip()
        email = click.prompt("Admin email").strip()
        if not username or not email:
            raise click.ClickException("Username and email are required.")

        existing_user = User.query.filter(
            db.or_(User.username == username, User.email == email)
        ).first()
        if existing_user:
            raise click.ClickException(
                "A user with that username or email already exists."
            )

        password = click.prompt(
            "Admin password",
            hide_input=True,
            confirmation_prompt=True,
        )
        if len(password) < 12:
            raise click.ClickException(
                "Admin password must be at least 12 characters."
            )

        db.session.add(User(
            username=username,
            email=email,
            password_hash=generate_password_hash(password),
            role="Admin",
        ))
        db.session.commit()
        click.echo("Administrator account created.")

    return app
