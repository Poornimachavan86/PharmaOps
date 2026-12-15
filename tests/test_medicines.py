
from werkzeug.security import generate_password_hash

from app.extensions import db
from app.models import User


def test_get_medicines(client):
    response = client.get("/api/medicines")

    assert response.status_code == 200
    assert response.json["count"] == 0


def test_add_medicine(client):
    response = client.post(
        "/api/medicines",
        json={
            "name": "Test Paracetamol",
            "generic_name": "Acetaminophen",
            "category": "Pain Relief",
            "manufacturer": "Test Pharma",
            "reorder_level": 20
        }
    )

    assert response.status_code == 401


def test_admin_can_add_medicine(app, client):
    with app.app_context():
        admin = User(
            username="medicine-admin",
            email="medicine-admin@example.test",
            password_hash=generate_password_hash("test-password"),
            role="Admin",
        )
        db.session.add(admin)
        db.session.commit()

    login = client.post(
        "/api/auth/login",
        json={"username": "medicine-admin", "password": "test-password"},
    )
    assert login.status_code == 200

    response = client.post(
        "/api/medicines",
        json={
            "name": "Authorized Medicine",
            "generic_name": "Test Generic",
            "category": "Test",
            "manufacturer": "Test Pharma",
            "reorder_level": 15,
        },
    )

    assert response.status_code == 201
    assert response.json["medicine"]["name"] == "Authorized Medicine"
