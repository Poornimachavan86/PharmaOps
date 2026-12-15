from werkzeug.security import generate_password_hash

from app.extensions import db
from app.models import User


def test_login_current_user_and_logout(app, client):
    with app.app_context():
        user = User(
            username="admin",
            email="admin@example.test",
            password_hash=generate_password_hash("test-password"),
            role="Admin",
        )
        db.session.add(user)
        db.session.commit()

    login_response = client.post(
        "/api/auth/login",
        json={"username": "admin", "password": "test-password"},
    )

    assert login_response.status_code == 200
    assert login_response.get_json()["user"]["role"] == "Admin"

    current_user_response = client.get("/api/auth/me")
    assert current_user_response.status_code == 200
    assert current_user_response.get_json()["user"]["username"] == "admin"

    logout_response = client.post("/api/auth/logout")
    assert logout_response.status_code == 200
    assert client.get("/api/auth/me").status_code == 401


def test_current_user_requires_login(client):
    response = client.get("/api/auth/me")

    assert response.status_code == 401
