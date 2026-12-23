
import os

from flask import Flask

from config import Config
from app.extensions import db


def create_app():

    app = Flask(
        __name__,
        instance_relative_config=True
    )

    app.config.from_object(Config)

    os.makedirs(
        app.instance_path,
        exist_ok=True
    )

    db.init_app(app)

    from app import models

    from app.routes.health import health_bp
    from app.routes.medicines import medicines_bp
    from app.routes.suppliers import suppliers_bp
    from app.routes.batches import batches_bp
    from app.routes.stock_movements import stock_movements_bp
    from app.routes.alerts import alerts_bp


    app.register_blueprint(health_bp)
    app.register_blueprint(medicines_bp)
    app.register_blueprint(suppliers_bp)
    app.register_blueprint(batches_bp)
    app.register_blueprint(stock_movements_bp)
    app.register_blueprint(alerts_bp)
    

    with app.app_context():
        db.create_all()

    return app
