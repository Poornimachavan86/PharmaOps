from datetime import date

import pytest
from werkzeug.security import generate_password_hash

from app import create_app
from app.extensions import db
from app.models import Batch, Medicine, StockMovement, User


@pytest.fixture
def app():
    app = create_app({
        "TESTING": True,
        "SECRET_KEY": "test-secret",
        "SQLALCHEMY_DATABASE_URI": "sqlite://",
    })
    yield app

    with app.app_context():
        db.session.remove()
        db.drop_all()
        db.engine.dispose()


@pytest.fixture
def logged_in_client(app):
    with app.app_context():
        user = User(
            username="stock-test-user",
            email="stock-test@example.test",
            password_hash=generate_password_hash("test-password"),
            role="Staff",
        )
        medicine = Medicine(name="Test medicine")
        db.session.add_all([user, medicine])
        db.session.flush()

        batch = Batch(
            medicine_id=medicine.id,
            batch_number="TEST-STOCK-BATCH",
            quantity=20,
            expiry_date=date(2030, 1, 1),
        )
        db.session.add(batch)
        db.session.commit()
        user_id = user.id
        batch_id = batch.id

    client = app.test_client()
    response = client.post(
        "/api/auth/login",
        json={"username": "stock-test-user", "password": "test-password"},
    )
    assert response.status_code == 200
    return client, user_id, batch_id


def test_stock_changes_record_history_and_prevent_negative_stock(
    app, logged_in_client
):
    client, user_id, batch_id = logged_in_client

    added = client.post(
        "/api/stock-movements/add",
        json={
            "batch_id": batch_id,
            "quantity": 10,
            "notes": "Restock",
            "user_id": user_id + 1000,
        },
    )
    assert added.status_code == 201
    assert added.get_json()["current_quantity"] == 30

    reduced = client.post(
        "/api/stock-movements/reduce",
        json={"batch_id": batch_id, "quantity": 8},
    )
    assert reduced.status_code == 200
    assert reduced.get_json()["current_quantity"] == 22

    insufficient = client.post(
        "/api/stock-movements/reduce",
        json={"batch_id": batch_id, "quantity": 23},
    )
    assert insufficient.status_code == 400
    assert insufficient.get_json()["available_quantity"] == 22

    history = client.get(f"/api/stock-movements/batch/{batch_id}")
    assert history.status_code == 200
    payload = history.get_json()
    assert payload["current_quantity"] == 22
    assert payload["count"] == 2
    assert {
        item["movement_type"] for item in payload["movements"]
    } == {"IN", "OUT"}
    assert all(item["user_id"] == user_id for item in payload["movements"])

    with app.app_context():
        batch = db.session.get(Batch, batch_id)
        assert batch.quantity == 22
        assert StockMovement.query.filter_by(batch_id=batch_id).count() == 2


def test_stock_routes_require_login(app):
    client = app.test_client()

    response = client.post(
        "/api/stock-movements/add",
        json={"batch_id": 1, "quantity": 1},
    )

    assert response.status_code == 401


@pytest.mark.parametrize(
    "payload",
    [
        {"batch_id": 1, "quantity": 0},
        {"batch_id": 1, "quantity": -1},
        {"batch_id": 1, "quantity": True},
        {"batch_id": "1", "quantity": 1},
        {"batch_id": 1, "quantity": 1, "notes": 123},
        {"batch_id": 1, "quantity": 1, "notes": "x" * 251},
    ],
)
def test_invalid_stock_request_is_rejected(logged_in_client, payload):
    client, _, _ = logged_in_client

    response = client.post("/api/stock-movements/add", json=payload)

    assert response.status_code == 400
