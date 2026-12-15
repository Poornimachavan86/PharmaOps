from werkzeug.security import generate_password_hash

from app.extensions import db
from app.models import User


def test_reports_require_login(client):
    response = client.get("/api/reports/inventory")

    assert response.status_code == 401


def test_authenticated_user_can_read_reports(app, client):
    with app.app_context():
        user = User(
            username="report-staff",
            email="report-staff@example.test",
            password_hash=generate_password_hash("test-password"),
            role="Staff",
        )
        db.session.add(user)
        db.session.commit()

    login = client.post(
        "/api/auth/login",
        json={"username": "report-staff", "password": "test-password"},
    )
    assert login.status_code == 200

    inventory = client.get("/api/reports/inventory")
    expiry = client.get("/api/reports/expiry?days=30")
    movements = client.get("/api/reports/movements")

    assert inventory.status_code == 200
    assert inventory.get_json()["totals"]["active_medicines"] == 0
    assert expiry.status_code == 200
    assert expiry.get_json()["window_days"] == 30
    assert movements.status_code == 200
    assert movements.get_json()["count"] == 0
