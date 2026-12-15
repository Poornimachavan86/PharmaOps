
import os


class Config:

    SECRET_KEY = os.environ.get(
        "SECRET_KEY",
        "pharmaops-development-secret-key"
    )

    SQLALCHEMY_DATABASE_URI = os.environ.get(
        "DATABASE_URL",
        "sqlite:///pharmaops.db"
    )

    SQLALCHEMY_TRACK_MODIFICATIONS = False

    JSON_SORT_KEYS = False
