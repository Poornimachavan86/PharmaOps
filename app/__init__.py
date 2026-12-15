
import os
from datetime import timedelta

from flask import Flask, render_template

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
    app.config["PERMANENT_SESSION_LIFETIME"] = timedelta(minutes=30)

    os.makedirs(app.instance_path, exist_ok=True)

    db.init_app(app)

    from app import models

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

    # Frontend homepage
    @app.route("/")
    def home():
        return render_template("index.html")
    with app.app_context():
        db.create_all()

    return app
