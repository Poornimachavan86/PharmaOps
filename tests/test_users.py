from app import create_app
from app.commands import load_synthetic
from app.extensions import db
from app.models import User


def test_reset_admin_roles_and_data():
    app = create_app({"TESTING": True, "SQLALCHEMY_DATABASE_URI": "sqlite:///:memory:"})
    with app.app_context():
        db.create_all()
        pw = "Synthetic-Pass-123"
        result = app.test_cli_runner().invoke(args=["reset-admin", "--username", "admin", "--password", pw])
        assert result.exit_code == 0, result.output
        c = app.test_client()
        assert c.get("/api/users").status_code == 401
        assert c.post("/api/auth/login", json={"username": "admin", "password": pw}).status_code == 200
        body = {"username": "kavya.rao", "email": "kavya@example.com", "password": pw, "role": "Manager"}
        assert c.post("/api/users", json=body).status_code == 201
        assert c.post("/api/users", json=body).status_code == 409
        assert c.post("/api/users/1/toggle").status_code == 400
        assert load_synthetic(User.query.first()) and not load_synthetic(User.query.first())
        assert sum(c.get("/api/analytics/timeseries").get_json()["outgoing"]) > 0
        assert c.get("/users").status_code == c.get("/analytics").status_code == 200
        c.post("/api/auth/login", json={"username": "kavya.rao", "password": pw})
        assert c.get("/api/users").status_code == 403
